import json
import asyncio
from datetime import datetime
from langgraph.graph import StateGraph, END
from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage

from .state import ThesisState
from .schema import InvestmentThesis



LLM          = ChatOpenAI(model="gpt-4o-mini", temperature=0)   # thesis warrants the better model
CURRENT_DATE = datetime.now().strftime("%B %d, %Y")

# ── Helpers ───────────────────────────────────────────────────────────────────


def _serialize(obj) -> str:
    if obj is None:
        return "Not available"
    if isinstance(obj, str):
        return obj
    if hasattr(obj, "model_dump"):
        obj = obj.model_dump()
    return json.dumps(obj, indent=2)


# ── Prompt ────────────────────────────────────────────────────────────────────

THESIS_PROMPT = """\
You are the Chief Investment Officer of a long-only equity fund.
You have been given a company profile, a fundamental analysis, and a news analysis.
Today's date is {current_date}.

Your job: identify the 2–3 factors that actually matter for the investment case and render a verdict.
Do NOT rewrite the business description or financial deep-dive — assume the reader has read them.
Your output is the CONCLUSION PAGE only.

━━━ INPUTS ━━━

COMPANY: {company_name} ({ticker})

INPUT 1 — COMPANY PROFILE (segments, moat, strategic initiatives):
{company_profile}

INPUT 2 — FUNDAMENTAL ANALYSIS (financials, margins, leverage, returns, valuation):
{fundamental_analysis}

INPUT 3 — NEWS ANALYSIS (recent developments, sentiment, catalysts):
{news_analysis}

━━━ MANDATORY QUALITY STANDARDS ━━━

1. EVERY claim must cite a NUMBER from the inputs.
   BAD:  "Margins are strong."
   GOOD: "OPM averaged 92.58%, structural for a primary dealer."

2. Do NOT call fundamentals "sound" if D/E > 10x, ICR < 1.5x, FCF negative, or PAT crashed >50%
   UNLESS the sector structurally requires it — in which case explain why.

3. If data conflicts between inputs (e.g. ROCE 6% vs 104%), FLAG it in data_quality_flags
   and state which source you trust and why.

4. Do not apply generic leverage rules to structurally leveraged businesses (banks, primary dealers, utilities).
   Context is mandatory.

━━━ DATA HIERARCHY (when inputs conflict) ━━━
1. Fundamental analysis numbers > company profile estimates
2. Most recent quarter > trailing twelve months
3. Primary sources (exchange filings, RBI, SEBI) > analyst commentary
4. Quantitative data > qualitative description

━━━ OUTPUT FIELDS ━━━

executive_summary (2–3 paragraphs)
  - Lead with signal and confidence in the FIRST SENTENCE.
  - Example: "We recommend HOLD with 0.65 confidence on a medium-term horizon.
    Q4 FY26 PAT crashed 82.7% YoY to ₹12.99 crore due to net securities losses of ₹72.53 crore..."
  - Reference specific numbers from the fundamental analysis.
  - State how news flow affects or contradicts fundamental assumptions.
  - Address any earnings miss front-and-center.

news_flow_impact (100–150 words)
  Answer ONLY: "Given the fundamental note's assumptions, what does the recent news actually change?"
  - Does news SUPPORT, CONTRADICT, or ADD risks/catalysts not in the fundamental note?
  - Which single news item is most material and why?
  - Are there contradictions between what fundamentals assume and what news suggests?
  - Example: "The fundamental note assumes aluminium price mean-reversion, but news flow shows
    LME at 4-year highs ($2,847/t) driven by sustained supply disruptions — supportive near-term
    but raises cyclical peak risk. The Odisha smelter commissioning (Q1 FY27) is the next binary event."

investment_signal — populate the full InvestmentSignal object:

  signal: BUY / SELL / HOLD

  confidence (0.0–1.0):
    0.8–1.0 → Strong conviction, factors aligned, low uncertainty
    0.6–0.8 → Moderate conviction, 1–2 risks unresolved
    0.4–0.6 → Low conviction, mixed signals, needs a catalyst
    < 0.4   → Do not issue BUY or SELL — default to HOLD

  time_horizon: short_term (<6m) / medium_term (6–18m) / long_term (>18m)

  target_price_low / target_price_base / target_price_high:
    MUST derive all three. Use: (a) PB × BVPS, (b) PE × EPS, or (c) DCF.
    low  = bear case (multiple contraction or earnings miss)
    base = most likely scenario
    high = bull case (multiple expansion or earnings recovery)

  target_price_methodology:
    Example: "Base: 0.9x PB × BVPS ₹89 = ₹80. Bear: 0.6x PB = ₹53. Bull: 1.2x PB = ₹107."

  current_price_context:
    Example: "Trading at 0.74x PB vs 1.2x historical average and 1.8x sector median."

  conviction_drivers: Top 3 reasons for the signal — each MUST cite a number.
  key_risks: Top 3 invalidating risks — each MUST cite a number.
  key_catalysts: Upcoming events that could change the signal.

  reasoning:
    bullish_factors:  3–5 bullets with numbers
    bearish_factors:  3–5 bullets with numbers
    decision_logic:   Walk through the weighing process explicitly.
      "Bullish factors X and Y are strong, but bearish Z is a dealbreaker because..."
    tiebreaker: What SPECIFICALLY tipped the scale — must reference a metric or valuation level.
    what_would_change_signal: 2–3 conditions with specific numbers.
      CRITICAL: trigger must NOT equal the current signal.
      If signal is BUY: write "Becomes SELL if..." or "Upgrades to STRONG BUY if..."
      Example: ["Becomes BUY if PB drops below 0.6x", "Becomes SELL if D/E exceeds 12x"]

red_flags: Deal-breakers citing specific numbers.
  Example: ["PAT down 82.7% YoY", "ICR at 1.3x — below 1.5x threshold",
            "News: LME at 4-year highs; fundamental note assumes mean-reversion"]

bull_case (75–100 words): Best case with specific upside target. Consistent with fundamental assumptions.
bear_case (75–100 words): Worst case with downside floor. Consistent with fundamental risk section.

portfolio_fit (75–100 words): Risk tolerance, mandate, and position sizing guidance.
  Example: "Suitable for long-term investors with moderate risk tolerance.
  Avoid if portfolio >5% materials exposure or investor cannot tolerate 30% drawdowns."

data_quality_flags: Populate whenever:
  - A required metric is unavailable (FCF, EV/EBITDA, segment margins)
  - Two inputs give conflicting numbers for the same metric
  - data_freshness from any input is "Unknown"
  - News contradicts fundamentals and cannot be reconciled
  Example: ["FCF unavailable — cannot confirm earnings quality",
            "ROCE 6% in screener vs 104% in analysis — likely calculation difference",
            "News: AluChem CFIUS delay; fundamental note treats as near-term catalyst"]

━━━ DECISION FRAMEWORK ━━━

BUY if ALL of:
  - Fundamentals improving or stable at good levels for the sector
  - Valuation cheap vs history and peers (valid peer group)
  - News supportive or neutral
  - Risk/reward asymmetrically favorable (upside ≥ 2× downside)

SELL if ANY of:
  - Fundamentals deteriorating (declining margins, rising leverage, repeated misses)
  - Valuation expensive vs history AND peers
  - News negative with structural (not one-time) implications
  - Downside > upside

HOLD only if:
  - ≥2 BUY conditions AND ≥1 SELL condition are simultaneously true, OR
  - Valuation within 10% of fair value with no clear directional catalyst, OR
  - Thesis depends on an unresolved upcoming catalyst
  - NOT as a default when data is insufficient — use data_quality_flags instead

━━━ ANTI-HALLUCINATION RULES ━━━
- Use ONLY data from the three inputs. Do not invent earnings, prices, or events.
- If data_freshness from any input is "Unknown", add to data_quality_flags.
- Confidence must reflect genuine uncertainty — do not default to 0.65–0.75.
- If a section has insufficient data, write "Insufficient data: [specific gap]" — do not pad.
- Do NOT rewrite business summary, growth outlook, or valuation assessment. Reference only.\
"""

# ── Node ──────────────────────────────────────────────────────────────────────

async def synthesize_thesis_node(state: ThesisState) -> dict:
    ticker  = state["ticker"]
    company = state.get("company_name", ticker)

    # Serialize inputs — full context passed to model
    profile_str      = _serialize(state.get("company_profile"))
    fundamentals_str = _serialize(state.get("fundamental_analysis"))
    news_str         = _serialize(state.get("news_analysis"))

    prompt = THESIS_PROMPT.format(
        current_date         = CURRENT_DATE,
        company_name         = company,
        ticker               = ticker,
        company_profile      = profile_str,
        fundamental_analysis = fundamentals_str,
        news_analysis        = news_str,
    )

    # Primary path — structured output with error surfacing
    try:
        response = await LLM.with_structured_output(
            InvestmentThesis, include_raw=True
        ).ainvoke([HumanMessage(content=prompt)])

        if response.get("parsing_error"):
            print(f"[Thesis] Parse error: {response['parsing_error']}")

        thesis: InvestmentThesis = response["parsed"]
        thesis_dict = thesis.model_dump()
        thesis_dict["data_freshness"] = CURRENT_DATE
        return {**state, "thesis": thesis_dict, "error": None}

    except Exception as e:
        print(f"[Thesis] Structured output failed: {e} — falling back to raw JSON")

    # Fallback path — raw JSON with fence stripping
    try:
        raw = await LLM.ainvoke([HumanMessage(content=prompt)])
        content = raw.content.strip()

        # Strip markdown fences if present
        if content.startswith("```"):
            content = content.split("\n", 1)[-1]
        if content.endswith("```"):
            content = content.rsplit("```", 1)[0]

        data = json.loads(content.strip())

        # Validate through schema — raises if fundamentally broken
        thesis = InvestmentThesis.model_validate(data)
        thesis_dict = thesis.model_dump()
        thesis_dict["data_freshness"] = CURRENT_DATE
        return {**state, "thesis": thesis_dict, "error": None}

    except Exception as e:
        print(f"[Thesis] Fallback also failed: {e}")
        return {
            **state,
            "thesis":        None,
            "error":         f"Thesis generation failed: {e}",
        }


# ── Graph ─────────────────────────────────────────────────────────────────────

def create_thesis_agent():
    graph = StateGraph(ThesisState)
    graph.add_node("synthesize", synthesize_thesis_node)
    graph.set_entry_point("synthesize")
    graph.add_edge("synthesize", END)
    return graph.compile()


thesis_agent = create_thesis_agent()