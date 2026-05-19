import asyncio
from datetime import datetime
from langgraph.graph import StateGraph, END
from langchain_openai import ChatOpenAI
from langchain_core.messages import SystemMessage, HumanMessage
from tavily import AsyncTavilyClient

from .state import NewsState
from .schema import SearchStrategy, NewsAnalysis


LLM    = ChatOpenAI(model="gpt-4o-mini", temperature=0)
tavily = AsyncTavilyClient()

CURRENT_DATE = datetime.now().strftime("%B %d, %Y")

INCLUDE_DOMAINS = [
    "economictimes.indiatimes.com", "livemint.com", "moneycontrol.com",
    "business-standard.com", "financialexpress.com", "reuters.com",
    "bloomberg.com", "cnbctv18.com", "ndtvprofit.com",
    "thehindubusinessline.com", "rbi.org.in", "sebi.gov.in",
]

EXCLUDE_DOMAINS = [
    "instagram.com", "reddit.com", "youtube.com",
    "twitter.com", "x.com", "facebook.com", "quora.com",
]

# ── Helpers ───────────────────────────────────────────────────────────────────

def _safe_profile(state: dict) -> dict:
    profile = state.get("company_profile", {})
    if hasattr(profile, "model_dump"):
        return profile.model_dump()
    return profile if isinstance(profile, dict) else {}


def _format_segments(segments: list) -> str:
    if not segments:
        return "Not specified"
    lines = []
    for s in segments:
        pct = s.get("revenue_contribution_pct")
        pct_str = f" ({pct}% of revenue)" if pct else ""
        lines.append(f"- {s.get('name', '')}{pct_str}: {s.get('description', '')}")
    return "\n".join(lines)


def _format_list(items: list) -> str:
    return "\n".join(f"- {i}" for i in items) if items else "Not specified"


def _build_news_context(raw_news: list, company: str) -> str:
    """Structure labeled fetch results into a context block for the LLM."""
    sections = []
    total    = 0

    for fetch in raw_news:
        if not fetch.get("results"):
            continue

        label     = fetch["label"]
        importance = fetch.get("importance", "")
        direction  = fetch.get("impact_direction", "").upper()

        if label == "company":
            header = f"COMPANY NEWS — {fetch['query']}"
        elif label.startswith("driver:"):
            driver_name = label.replace("driver:", "")
            rationale   = fetch.get("rationale", "")
            header = (
                f"MARKET DRIVER [{direction} | Importance {importance}/5] — {driver_name}\n"
                f"Why it matters: {rationale}"
            )
        elif label.startswith("catalyst:"):
            catalyst_name = label.replace("catalyst:", "")
            header = f"CATALYST [{direction} | Importance {importance}/5] — {catalyst_name}"
        else:
            header = fetch["query"]

        articles = []
        for r in fetch["results"]:
            total += 1
            date_str = f" [{r.get('published_date', '')}]" if r.get("published_date") else ""
            articles.append(
                f"  SOURCE: {r.get('url', '')}{date_str}\n"
                f"  TITLE: {r.get('title', '')}\n"
                f"  {r.get('content', '').strip()[:600]}"
            )

        sections.append(
            f"{'─' * 60}\n{header}\n{'─' * 60}\n" + "\n\n".join(articles)
        )

    return (
        f"NEWS CONTEXT FOR: {company} | As of: {CURRENT_DATE} | Articles: {total}\n\n"
        + "\n\n".join(sections)
    ) if sections else "No news articles found."


# ── Node 1 — Strategy ─────────────────────────────────────────────────────────

STRATEGY_PROMPT = """\
You are a senior institutional equity research strategist. The current year is 2026.

Your task: identify the MOST IMPORTANT news drivers and catalysts for this company.
These queries will be run against Tavily — every query costs a credit. Be ruthless.

━━━ BUDGET: exactly 8–10 total queries ━━━
  - 3 company-specific queries  (exactly 3)
  - 3–4 drivers                 (importance 4 or 5 only)
  - 2–3 catalysts               (importance 4 or 5 only)

━━━ COMPANY PROFILE ━━━
Company:   {company} ({ticker})
Sector:    {sector} | Industry: {industry}

Business Summary:
{business_summary}

Segments:
{segments}

Competitive Moat: {moat}
Geographic Presence: {geography}

Recent Initiatives:
{initiatives}

Key Risks:
{risks}

━━━ RULES ━━━

impact_direction: does a RISE in this driver HELP (positive) or HURT (negative)?
  Rising LME prices HELP a metals producer → positive
  Rising coal costs HURT a smelter → negative

rationale: one sentence referencing a specific segment, asset, or geography.
  BAD:  "Commodity prices affect margins."
  GOOD: "LME aluminium directly sets realisations for the India smelting segment (~25% of revenue)."

search_query: must return news articles from last 90 days, not company profile pages.
  BAD:  "{company} supply chain disruptions"
  GOOD: "LME aluminium price outlook 2026"
  GOOD: "{company} Q4 FY2025 results"

company_specific_queries: 3 queries covering different angles — earnings, capex, operations.

catalysts: named events in next 1–2 quarters that can move the stock on the day.
  BAD:  "Upcoming earnings report"
  GOOD: "Novelis IPO listing update 2026"

━━━ SECTOR CALIBRATION ━━━
METALS:     LME prices, China export volumes, coal/power costs, USD/INR (if global revenues)
BANK:       Repo rate, NPA formation, credit growth, deposit costs
IT:         USD/INR, US IT budgets, AI deal displacement, visa rates
FMCG:       Rural wages, key input commodity, distribution reach
PHARMA:     USFDA outcomes, US generic pricing, API costs
AUTO:       EV adoption, steel/aluminium input costs, retail financing rates
"""


def generate_search_strategy(state: NewsState) -> dict:
    profile = _safe_profile(state)
    ticker  = state.get("ticker", "")
    company = state.get("company_name", ticker)

    if not profile:
        return {**state, "search_strategy": None, "error": "No company profile in state"}

    geography = profile.get("geographic_presence", "")
    if isinstance(geography, list):
        geography = ", ".join(geography)

    prompt = STRATEGY_PROMPT.format(
        company          = company,
        ticker           = ticker,
        sector           = profile.get("sector", "Unknown"),
        industry         = profile.get("industry", "Unknown"),
        business_summary = profile.get("business_summary", "Not available"),
        segments         = _format_segments(profile.get("business_segments", [])),
        moat             = profile.get("competitive_moat", "Not available"),
        geography        = geography or "Not specified",
        initiatives      = _format_list(profile.get("recent_strategic_initiatives", [])),
        risks            = _format_list(profile.get("key_risk_factors", [])[:6]),
    )

    try:
        strategy: SearchStrategy = LLM.with_structured_output(SearchStrategy).invoke([
            HumanMessage(content=prompt)
        ])
        total = len(strategy.all_queries())
        print(f"[Strategy] {total} queries planned for {company}")
        return {**state, "search_strategy": strategy.model_dump()}

    except Exception as e:
        print(f"[Strategy] Failed: {e}")
        return {**state, "search_strategy": None, "error": str(e)}


# ── Node 2 — Fetch all news concurrently ─────────────────────────────────────

async def _fetch_one(item: dict) -> dict:
    """Single Tavily search for one strategy query item."""
    try:
        response = await tavily.search(
            query          = item["query"],
            topic          = "news",
            search_depth   = "basic",
            max_results    = 3,
            include_answer = False,
            include_raw_content = False,
            days           = 90,
            include_domains  = INCLUDE_DOMAINS,
            exclude_domains  = EXCLUDE_DOMAINS,
        )
        results = [r for r in response.get("results", []) if r.get("score", 0) >= 0.3]
        return {**item, "results": results, "error": None}
    except Exception as e:
        return {**item, "results": [], "error": str(e)}


async def fetch_news_node(state: NewsState) -> dict:
    strategy_dict = state.get("search_strategy")
    if not strategy_dict:
        return {**state, "raw_news": [], "error": "No search strategy"}

    # Rebuild from dict to use .all_queries()
    strategy = SearchStrategy(**strategy_dict)
    queries  = strategy.all_queries()

    print(f"[Fetch] Running {len(queries)} queries concurrently...")
    raw_news = await asyncio.gather(*[_fetch_one(item) for item in queries])

    found = sum(len(r["results"]) for r in raw_news)
    print(f"[Fetch] Retrieved {found} articles across {len(queries)} searches")

    return {**state, "raw_news": list(raw_news)}


# ── Node 3 — Synthesize news analysis ────────────────────────────────────────

ANALYSIS_SYSTEM_PROMPT = f"""\
You are a senior equity research analyst writing a market sentiment note.
Today is {CURRENT_DATE}.

You will receive aggregated news organized by:
  - Company-specific developments
  - Market drivers (labeled with importance score and direction)
  - Near-term catalysts

Synthesize this into a structured NewsAnalysis.

━━━ SUMMARY (4 paragraphs, mandatory structure) ━━━
  Para 1 — Overall sentiment and the 1–2 dominant themes driving it.
  Para 2 — Key positive developments. Name specific figures, dates, and sources.
  Para 3 — Key risks and negative signals. Name specific facts from the news.
  Para 4 — Forward look: named upcoming events and what could shift sentiment either way.

━━━ SENTIMENT SCORING ━━━
  Weight by importance label: Importance 5 → weight 3, Importance 4 → weight 2.
  positive = +1, negative = −1, neutral/mixed = 0.
  sentiment_score = weighted_sum / max_possible. Range −1.0 to +1.0.
  overall_sentiment: bullish (>0.3) | cautiously_bullish (0.1–0.3) | neutral (−0.1–0.1)
                   | cautiously_bearish (−0.3–−0.1) | bearish (<−0.3)

━━━ FIELD RULES ━━━

key_headlines (5–8 items):
  - Every item must cite its source URL and publication date.
  - impact_rationale must name a specific segment, asset, or geography — not generic commentary.
  - Select headlines that affect the TOP revenue segments first.

macro_factors (minimum 3 items):
  - Extract from articles labeled MARKET DRIVER and CATALYST.
  - Each must be a specific theme with a directional signal — not a category label.
  - BAD:  "Commodity price volatility"
  - GOOD: "LME aluminium entering 2026 with tight supply and EV-driven demand — supportive for realisations"
  - GOOD: "Copper market expected to be in deficit in 2026 at ~$10,500/MT — positive for copper segment"

sector_trends (minimum 3 items):
  - Industry-level shifts visible in the news — capex cycles, regulatory direction, demand migration.
  - Must be specific to this company's sector, not generic economy commentary.
  - BAD:  "Increased capital expenditure in the sector"
  - GOOD: "Indian aluminium producers accelerating domestic capacity to reduce flat-rolled import dependence"
  - GOOD: "Global smelters facing power cost pressure as coal and gas prices remain elevated"

upcoming_catalysts (2–4 items):
  - ONLY discrete named events with a plausible timeframe — earnings dates, IPO filings,
    capacity commissioning, policy decisions, regulatory outcomes.
  - Each must be capable of moving the stock on the day it happens.
  - REJECT these patterns — do not include them:
      × "Monitoring X"        ← not an event
      × "Watching Y trends"   ← not an event
      × "Any changes in Z"    ← not an event
  - GOOD: "Novelis IPO filing or listing announcement"
  - GOOD: "Hindalco Q1 FY2026 results — first quarter to reflect Odisha smelter ramp-up"
  - GOOD: "RBI rate decision — directional signal for Hindalco's ₹7,500–8,000 crore FY26 capex financing"

emerging_risks (0–3 items):
  - ONLY risks that are NEW — not already present in the Known Risks section below.
  - Test: if this risk appears verbatim or by implication in Known Risks, OMIT it.
  - If nothing new is found in the news, return an empty list — do not recycle known risks.
  - GOOD: US metals tariff changes affecting Novelis's North American operations
  - BAD:  "Environmental regulations may increase costs" — if already a known risk, omit it.

━━━ HARD RULES ━━━
  - Only use facts from the provided news articles. Never hallucinate.
  - If news is sparse on a topic, reflect that honestly — do not pad with generic observations.
  - Every list field with a minimum count must meet that minimum if the news supports it.\
"""


async def analyze_news_node(state: NewsState) -> dict:
    raw_news = state.get("raw_news", [])
    profile  = _safe_profile(state)
    ticker   = state.get("ticker", "")
    company  = state.get("company_name", ticker)

    news_context = _build_news_context(raw_news, company)

    try:
        analysis: NewsAnalysis = await LLM.with_structured_output(NewsAnalysis).ainvoke([
            SystemMessage(content=ANALYSIS_SYSTEM_PROMPT),
            HumanMessage(content=(
                f"Company: {company} ({ticker})\n"
                f"Sector: {profile.get('sector', '')} | Industry: {profile.get('industry', '')}\n"
                f"Key Segments: {_format_segments(profile.get('business_segments', []))}\n"
                f"Known Risks: {_format_list(profile.get('key_risk_factors', [])[:4])}\n\n"
                f"{news_context}"
            )),
        ])
        return {**state, "news_analysis": analysis.model_dump()}

    except Exception as e:
        print(f"[Analysis] Failed: {e}")
        return {**state, "news_analysis": None, "error": f"Analysis failed: {e}"}


# ── Graph ─────────────────────────────────────────────────────────────────────

def create_news_agent():
    graph = StateGraph(NewsState)

    graph.add_node("strategy",     generate_search_strategy)
    graph.add_node("fetch_news",   fetch_news_node)
    graph.add_node("analyze_news", analyze_news_node)

    graph.set_entry_point("strategy")
    graph.add_edge("strategy",     "fetch_news")
    graph.add_edge("fetch_news",   "analyze_news")
    graph.add_edge("analyze_news", END)

    return graph.compile()


news_agent = create_news_agent()