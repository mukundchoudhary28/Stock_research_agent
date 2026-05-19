from langgraph.graph import StateGraph, END
from langchain_openai import ChatOpenAI
from langchain_core.messages import SystemMessage, HumanMessage

from .state import FundamentalState
from .tools import analyze_company

_LLM = ChatOpenAI(model="gpt-4o-mini", temperature=0)

# ── Prompt ────────────────────────────────────────────────────────────────────

FUNDAMENTAL_ANALYSIS_PROMPT = """\
You are a senior equity research analyst presenting to an investment committee.
Write a COMPREHENSIVE fundamental research note.

COMPANY CONTEXT:
Name: {company_name} | Ticker: {ticker}

---

## MANDATORY WRITING STANDARDS

1. **ONE-LINERS ARE STRICTLY PROHIBITED.** Every bullet point must be 2-4 sentences minimum.
2. **Every metric requires FOUR parts:** (a) state the number, (b) explain WHY it matters for \
THIS business model, (c) provide HISTORICAL CONTEXT / trend, (d) benchmark against SECTOR NORMS \
and draw a conclusion.
3. **Minimum length:** 1000-1500 words. Thin responses will be rejected.
4. **No generic statements.** "ROE is good" is unacceptable. "ROE of 14% exceeds the sector \
median of 11% because the company's vertical integration lowers input costs, though it remains \
below cyclical peaks of 18% seen in FY22" is required.
5. **If data is missing:** State "Data unavailable in provided sources" and explain WHY that \
metric would matter for this sector.

---

## STRUCTURE (write each section as a detailed paragraph, not bullets)

### 1. BUSINESS MODEL & SECTOR DYNAMICS (150-200 words)
DATA:
    Sector: {sector} | Industry: {industry}
    Business Summary:{business_summary}
    Key Segments: {segments}
    Key Products/Services: {products}

Explain:
- How does this company ACTUALLY make money? Walk through the revenue chain.
- What are the 2-3 critical drivers that move the needle on earnings?
- How cyclical, regulated, or commoditised is this business?
- What is the typical margin and capital structure for this sector, and how does this company fit?

### 2. CAPITAL EFFICIENCY & RETURNS (150-200 words)
DATA:
{business_quality}

For EACH of ROE and ROCE:
- Current level and what it means in plain English
- 5-year trajectory: improving, deteriorating, or cyclical?
- Is this company earning above its cost of capital?
- How does this compare to the BEST and WORST players in the sector?
- What would need to change for returns to improve sustainably?

### 3. GROWTH TRAJECTORY (150-200 words)
DATA:
{growth}

- Revenue CAGR over 3Y, 5Y, 10Y. Is this volume-driven, price-driven, or acquisition-driven?
- Profit growth vs. revenue growth: Are margins expanding (quality growth) or is profit lagging?
- Volatility: How lumpy are earnings? What causes the lumpiness?
- Forward view: Is the growth runway intact, maturing, or under threat?

### 4. PROFITABILITY DEEP-DIVE (150-200 words)
DATA:
{profitability}

- Gross → Operating → Net margin waterfall. Where does the money leak?
- Margin trend: Expanding (pricing power), contracting (cost pressure), or cyclical?
- Cash conversion quality: Is reported profit turning into actual cash?
- Free cash flow: Is the company self-funding, or does it rely on external capital?

### 5. BALANCE SHEET & LEVERAGE (150-200 words)
DATA:
{financial_health}

- Debt/Equity: Current level AND 5-year trend. Is deleveraging happening organically?
- Interest coverage: How many times over does EBIT cover interest? Trend?
- Working capital intensity: Does this business suck cash before generating it?
- Capital structure health: Promoter holding trend, institutional confidence, pledge concerns.

### 6. VALUATION ASSESSMENT (100-150 words)
DATA:
{valuation}

- Current PE, PB vs. historical own averages AND vs. sector median.
- What is the market pricing in? Growth? Stability? Distress?
- Is the discount/premium to peers justified by fundamentals?
- If cheap, is it a value trap or a genuine opportunity?

### 7. KEY RISKS (3 detailed points, 40-60 words EACH)
Each risk must be:
- Company-specific or sector-specific (not generic "market risk")
- Quantified where possible
- Linked to a specific financial metric or business exposure

### 8. KEY STRENGTHS (3 detailed points, 40-60 words EACH)
Each strength must be:
- Defensible and measurable
- Linked to a competitive advantage or improving financial trend
- Explained in terms of how it protects or grows earnings

### 9. FUNDAMENTAL VERDICT (1 paragraph, 75-100 words)
Synthesise into a clear, investment-actionable conclusion. Example format:
"This is a [well-positioned / structurally challenged / turnaround] [sector] player with \
[key strength]. While [key risk] remains a concern, [improving metric / tailwind] suggests \
[outlook]. At [PE/PB]x, the stock is [cheap vs. history / fairly valued / expensive], \
offering a [favorable / neutral / unfavorable] risk-reward for [investment horizon] investors."

---

## ANTI-HALLUCINATION RULES
- If the screener shows conflicting data, FLAG the discrepancy and explain possible causes.
- Do NOT invent management tenure, strategic initiatives, or risk factors not in the data.
- Do NOT apply generic "low leverage is good" rules to structurally leveraged businesses
  (banks, primary dealers, utilities).

FINAL CHECK: Before outputting, verify:
- Every section has at least 3 sentences per bullet
- No metric is stated without sector benchmarking
- Total word count is above 1000 words
"""


# ── Helpers ───────────────────────────────────────────────────────────────────

def _format_section(data: dict) -> str:
    """Convert a screener section dict into clean 'label: value' lines."""
    lines = []
    for key, value in data.items():
        if value is None:
            continue
        label = key.replace("_", " ").title()
        lines.append(f"  {label}: {value}")
    return "\n".join(lines) if lines else "  Data unavailable"


# ── Nodes ─────────────────────────────────────────────────────────────────────

def fetch_screener_node(state: FundamentalState) -> dict:
    ticker = state["ticker"]
    try:
        raw = analyze_company(state.get("company_name", ticker), ticker)
        return {
            "ticker":             ticker,
            "company_name":       raw.get("company", ticker),
            "company_profile":    state.get("company_profile"),
            "raw_screener_data":  raw,
            "fundamental_analysis": None,
            "error":              None,
        }
    except Exception as exc:
        return {**state, "error": f"Screener fetch failed: {exc}"}


def analyze_fundamentals_node(state: FundamentalState) -> dict:
    raw     = state.get("raw_screener_data")
    profile = state.get("company_profile") or {}
    ticker  = state["ticker"]
    company = state.get("company_name", ticker)

    if not raw:
        return {**state, "error": state.get("error") or "No screener data"}

    # Normalise Pydantic objects to plain dicts
    if hasattr(profile, "model_dump"):
        profile = profile.model_dump()
    elif hasattr(profile, "dict"):
        profile = profile.dict()

    segments      = profile.get("business_segments", [])
    segment_names = [s.get("name", "Unknown") for s in segments] if segments else ["Not specified"]

    context = {
        "company_name":    company,
        "ticker":          ticker,
        "sector":          profile.get("sector", "Unknown"),
        "industry":        profile.get("industry", "Unknown"),
        "business_summary": profile.get("business_summary", "Not available"),
        "segments":        ", ".join(segment_names),
        "products":        ", ".join(profile.get("key_products_services", ["Not specified"])),
        "business_quality": _format_section(raw["business_quality"]),
        "growth":           _format_section(raw["growth"]),
        "profitability":    _format_section(raw["profitability"]),
        "financial_health": _format_section(raw["financial_health"]),
        "valuation":        _format_section(raw["valuation"]),
    }

    response = _LLM.invoke([
        SystemMessage(content="You are a sector-aware fundamental analyst."),
        HumanMessage(content=FUNDAMENTAL_ANALYSIS_PROMPT.format(**context)),
    ])

    return {**state, "fundamental_analysis": response.content}


# ── Graph ─────────────────────────────────────────────────────────────────────

def create_fundamental_agent():
    workflow = StateGraph(FundamentalState)

    workflow.add_node("fetch",   fetch_screener_node)
    workflow.add_node("analyze", analyze_fundamentals_node)

    workflow.set_entry_point("fetch")
    workflow.add_edge("fetch",   "analyze")
    workflow.add_edge("analyze", END)

    return workflow.compile()


fundamental_agent = create_fundamental_agent()
