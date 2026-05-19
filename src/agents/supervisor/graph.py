"""
Supervisor — Multi-Agent Orchestrator

Manages the full equity research pipeline:
  validate → resolve_ticker → company_research
                                    ├── fundamental (parallel)
                                    └── news        (parallel)
                                          └── thesis → format_output
"""

import json
from datetime import datetime

from langgraph.graph import StateGraph, END
from langgraph.constants import Send
from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage
from pydantic import BaseModel
from typing import Literal

from .state import SupervisorState
from .tools import resolve_ticker

from src.agents.company_research import create_company_research_agent, CompanyResearchState
from src.agents.fundamental import create_fundamental_agent, FundamentalState
from src.agents.news import create_news_agent, NewsState
from src.agents.thesis import create_thesis_agent, ThesisState

_LLM = ChatOpenAI(model="gpt-4o-mini", temperature=0)

_company_research_agent = create_company_research_agent()
_fundamental_agent      = create_fundamental_agent()
_news_agent             = create_news_agent()
_thesis_agent           = create_thesis_agent()

CURRENT_DATE = datetime.now().strftime("%B %d, %Y")


# ── Data preparation ──────────────────────────────────────────────────────────
# These functions filter each sub-agent output down to what the thesis LLM
# actually needs. Sending the full dumps wastes tokens and dilutes focus.

def _prepare_profile(profile: dict) -> dict:
    """Strip metadata fields; keep only decision-relevant content."""
    if not profile:
        return {}
    return {
        "business_summary":             profile.get("business_summary"),
        "business_segments":            profile.get("business_segments"),
        "subsidiary":                   profile.get("subsidiary"),
        "competitive_moat":             profile.get("competitive_moat"),
        "geographic_presence":          profile.get("geographic_presence"),
        "management_quality":           profile.get("management_quality"),
        "recent_strategic_initiatives": profile.get("recent_strategic_initiatives"),
        "key_risk_factors":             profile.get("key_risk_factors"),
    }


def _prepare_screener(raw: dict) -> dict:
    """
    Extract key metrics from the nested screener structure.

    Structure:
        raw[category][field] = {"value": x, "unit": y, "description": z}
        raw[category][field] = {"direction": ..., "slope": ..., "r2": ...}  (trend)
        raw[category][field] = {"value": [...], ...}                        (series, skipped)
    """
    if not raw:
        return {}

    def val(category, *keys):
        cat = raw.get(category, {})
        for k in keys:
            entry = cat.get(k)
            if entry is None:
                continue
            v = entry.get("value") if isinstance(entry, dict) else entry
            if isinstance(v, list):
                continue
            if v is not None:
                return v
        return None

    def trend(category, key):
        entry = raw.get(category, {}).get(key, {})
        if not isinstance(entry, dict) or "direction" not in entry:
            return None
        r2     = entry.get("r2")
        r2_str = f" (R²={r2:.2f})" if r2 is not None else ""
        return f"{entry['direction']}{r2_str}"

    bq = "business_quality"
    gr = "growth"
    pr = "profitability"
    fh = "financial_health"
    v  = "valuation"

    return {
        "current_price":             val(v,  "current_price"),
        "market_cap_cr":             val(bq, "market_cap"),
        "pe_ttm":                    val(v,  "pe"),
        "peer_median_pe":            val(v,  "peer_median_pe"),
        "pe_vs_peers":               raw.get(v, {}).get("pe_premium"),
        "pb_ratio":                  val(v,  "pb"),
        "book_value_per_share":      val(v,  "Book value"),
        "roce_pct":                  val(bq, "roce"),
        "avg_roce_pct":              val(bq, "avg_roce"),
        "roce_trend":                trend(bq, "roce_trend"),
        "roce_vs_peers":             raw.get(v, {}).get("roce_relative"),
        "peer_median_roce":          val(v,  "peer_median_roce"),
        "roe_pct":                   val(bq, "roe"),
        "avg_opm_pct":               val(bq, "avg_opm"),
        "avg_npm_pct":               val(pr, "avg_npm"),
        "avg_cfo_pat_ratio":         val(pr, "avg_cfo_pat_ratio"),
        "sales_cagr_3y_pct":         val(gr, "sales_cagr_3y"),
        "sales_cagr_5y_pct":         val(gr, "sales_cagr_5y"),
        "sales_cagr_10y_pct":        val(gr, "sales_cagr_10y"),
        "profit_cagr_3y_pct":        val(gr, "profit_cagr_3y"),
        "profit_cagr_5y_pct":        val(gr, "profit_cagr_5y"),
        "sales_trend":               trend(gr, "sales_trend"),
        "profit_trend":              trend(gr, "profit_trend"),
        "profit_volatility":         val(gr, "profit_volatility"),
        "debt_to_equity":            val(fh, "latest_de"),
        "de_trend":                  trend(fh, "de_trend"),
        "interest_coverage":         val(fh, "latest_icr"),
        "icr_trend":                 trend(fh, "icr_trend"),
        "latest_fcf_cr":             val(fh, "latest_fcf"),
        "fcf_trend":                 trend(fh, "fcf_trend"),
        "promoter_holding_pct":      val(bq, "promoter_holding_latest"),
        "promoter_trend":            trend(bq, "promoter_holding_trend"),
        "institutional_holding_pct": val(bq, "institutional_holding_latest"),
    }


def _prepare_news(news: dict) -> dict:
    """Drop redundant identity fields; keep all content fields."""
    if not news:
        return {}
    return {
        "overall_sentiment":  news.get("overall_sentiment"),
        "sentiment_score":    news.get("sentiment_score"),
        "summary":            news.get("summary"),
        "key_headlines":      news.get("key_headlines"),
        "macro_factors":      news.get("macro_factors"),
        "sector_trends":      news.get("sector_trends"),
        "upcoming_catalysts": news.get("upcoming_catalysts"),
        "emerging_risks":     news.get("emerging_risks"),
        "data_freshness":     news.get("data_freshness"),
    }


# ── Formatting helpers ────────────────────────────────────────────────────────

def _fmt_list(items: list, bullet: str = "•") -> str:
    return "\n".join(f"  {bullet} {i}" for i in items) if items else f"  {bullet} None"


def _fmt_segments(segments: list) -> str:
    if not segments:
        return "  • No segment data available."
    lines = []
    for s in segments:
        pct     = s.get("revenue_contribution_pct")
        pct_str = f" ({pct}%)" if pct else ""
        lines.append(f"  • {s.get('name', 'Segment')}{pct_str}: {s.get('description', '')}")
    return "\n".join(lines)


def _fmt_subsidiaries(subs: list) -> str:
    if not subs:
        return "  • None disclosed."
    return "\n".join(
        f"  • {s.get('name', '')} ({s.get('ownership_pct', 'N/A')}% owned): {s.get('description', '')}"
        for s in subs
    )


def _fmt_headlines(headlines: list) -> str:
    if not headlines:
        return "  • No news data available."
    blocks = []
    for h in headlines:
        direction = h.get("impact_direction", "neutral")
        magnitude = h.get("impact_magnitude", "unknown")
        icon = "📈" if direction == "positive" else "📉" if direction == "negative" else "➡️"
        blocks.append(
            f"  {icon} [{h.get('category', 'news').upper()}] {h.get('headline', '')}\n"
            f"     Source: {h.get('source', 'N/A')}  |  Date: {h.get('date', 'N/A')}  |  "
            f"{direction.title()} ({magnitude})\n"
            f"     {h.get('summary', '')}"
        )
    return "\n\n".join(blocks)


def _v(val, suffix: str = "", prefix: str = "") -> str:
    if val is None:
        return "N/A"
    return f"{prefix}{val}{suffix}"


def _build_metrics_table(m: dict) -> str:
    def pe_ctx():
        peer  = m.get("peer_median_pe")
        ratio = m.get("pe_vs_peers")
        if peer and ratio is not None:
            label = "discount" if ratio < 1 else "premium"
            return f"vs {peer}x peers ({label})"
        return f"peer median: {peer}x" if peer else ""

    def roce_ctx():
        peer = m.get("peer_median_roce")
        rel  = m.get("roce_vs_peers")
        if peer and rel is not None:
            return f"{'above' if rel >= 1 else 'below'} peer median {peer}%"
        return ""

    rows = [
        ("Current Price",         _v(m.get("current_price"), " ₹"),          ""),
        ("Market Cap",            _v(m.get("market_cap_cr"), " cr"),         ""),
        ("P/E (TTM)",             _v(m.get("pe_ttm"), "x"),                  pe_ctx()),
        ("P/B",                   _v(m.get("pb_ratio"), "x"),                f"BV/sh ₹{m.get('book_value_per_share', 'N/A')}"),
        ("ROCE",                  _v(m.get("roce_pct"), "%"),                roce_ctx()),
        ("Avg ROCE (historical)", _v(m.get("avg_roce_pct"), "%"),            m.get("roce_trend") or ""),
        ("ROE",                   _v(m.get("roe_pct"), "%"),                 ""),
        ("Avg OPM",               _v(m.get("avg_opm_pct"), "%"),             ""),
        ("Avg NPM",               _v(m.get("avg_npm_pct"), "%"),             ""),
        ("CFO / PAT (avg)",       _v(m.get("avg_cfo_pat_ratio"), "x"),      ">1 = cash-backed earnings"),
        ("Sales CAGR 3Y",         _v(m.get("sales_cagr_3y_pct"), "%"),      m.get("sales_trend") or ""),
        ("Sales CAGR 5Y",         _v(m.get("sales_cagr_5y_pct"), "%"),      ""),
        ("Sales CAGR 10Y",        _v(m.get("sales_cagr_10y_pct"), "%"),     ""),
        ("Profit CAGR 3Y",        _v(m.get("profit_cagr_3y_pct"), "%"),     m.get("profit_trend") or ""),
        ("Profit CAGR 5Y",        _v(m.get("profit_cagr_5y_pct"), "%"),     ""),
        ("Profit Volatility",     _v(m.get("profit_volatility")),           "high = cyclical business"),
        ("Debt / Equity",         _v(m.get("debt_to_equity"), "x"),         m.get("de_trend") or ""),
        ("Interest Coverage",     _v(m.get("interest_coverage"), "x"),      m.get("icr_trend") or ""),
        ("FCF (latest, ₹cr)",    _v(m.get("latest_fcf_cr")),               m.get("fcf_trend") or ""),
        ("Promoter Holding",      _v(m.get("promoter_holding_pct"), "%"),   m.get("promoter_trend") or ""),
        ("Institutional Holding", _v(m.get("institutional_holding_pct"), "%"), ""),
    ]

    header = "| Metric | Value | Context |\n|---|---|---|"
    body   = "\n".join(f"| {r[0]} | {r[1]} | {r[2]} |" for r in rows)
    return f"{header}\n{body}"


# ── Structured output schema ───────────────────────────────────────────────────

class ParsedQuery(BaseModel):
    company_name: str
    intent:       Literal["buy", "sell", "hold", "research"] = "research"
    horizon:      Literal["short", "medium", "long"]         = "medium"


# ── Nodes ─────────────────────────────────────────────────────────────────────

def validate_input_node(state: SupervisorState) -> dict:
    raw = state["raw_query"]
    try:
        parsed: ParsedQuery = _LLM.with_structured_output(ParsedQuery).invoke([
            HumanMessage(content=(
                f'Extract from this query: "{raw}"\n'
                "Return company_name, intent (buy/sell/hold/research), "
                "horizon (short/medium/long). Default: research, medium."
            ))
        ])
        return {
            "company_name": parsed.company_name,
            "intent":       parsed.intent,
            "horizon":      parsed.horizon,
        }
    except Exception as exc:
        return {
            "company_name": raw,
            "intent":       "research",
            "horizon":      "medium",
            "errors":       state.get("errors", []) + [f"Query parsing failed: {exc}"],
        }


def resolve_ticker_node(state: SupervisorState) -> dict:
    company = state.get("company_name")
    if not company:
        return {"errors": state.get("errors", []) + ["No company name provided"]}

    try:
        result = resolve_ticker.invoke({"company_name": company})
        parsed = json.loads(result)
        ticker = parsed.get("ticker", "").upper().split()[0]
        ticker = ticker.replace(".", "").replace(",", "")
        return {"ticker": ticker}
    except Exception as exc:
        fallback = company.upper().replace(" ", "")[:10]
        return {
            "ticker": fallback,
            "errors": state.get("errors", []) + [f"Ticker resolution failed: {exc}"],
        }


async def company_research_node(state: SupervisorState) -> dict:
    ticker  = state["ticker"]
    company = state.get("company_name", ticker)

    result = await _company_research_agent.ainvoke(CompanyResearchState(
        ticker=ticker,
        company_name=company,
        raw_query=state["raw_query"],
        messages=[],
        iteration_count=0,
        web_research_notes=None,
        company_profile=None,
        error=None,
    ))

    updates: dict = {"company_profile": result.get("company_profile")}
    if result.get("error"):
        updates["errors"] = state.get("errors", []) + [result["error"]]
    return updates


def dispatch_parallel(state: SupervisorState):
    if not state.get("company_profile"):
        return [Send("handle_missing_profile", state)]

    ticker  = state["ticker"]
    company = state.get("company_name", ticker)
    profile = state["company_profile"]

    return [
        Send("fundamental", FundamentalState(
            ticker=ticker,
            company_name=company,
            company_profile=profile,
            raw_screener_data=None,
            fundamental_analysis=None,
            error=None,
        )),
        Send("news", NewsState(
            ticker=ticker,
            company_name=company,
            company_profile=profile,
            search_strategy=None,
            raw_news=None,
            news_analysis=None,
            error=None,
        )),
    ]


def handle_missing_profile(state: SupervisorState) -> dict:
    return {"errors": state.get("errors", []) + ["Company profile unavailable — pipeline aborted"]}


def fundamental_node(state: FundamentalState) -> dict:
    result  = _fundamental_agent.invoke(state)
    updates = {
        "fundamental_analysis": result.get("fundamental_analysis"),
        "raw_screener_data":    result.get("raw_screener_data"),
    }
    if result.get("error"):
        updates["errors"] = [result["error"]]
    return updates


async def news_node(state: NewsState) -> dict:
    result  = await _news_agent.ainvoke(state)
    updates = {"news_analysis": result.get("news_analysis")}
    if result.get("error"):
        updates["errors"] = [result["error"]]
    return updates


async def thesis_node(state: SupervisorState) -> dict:
    if not state.get("company_profile"):
        return {"errors": state.get("errors", []) + ["Missing company profile for thesis"]}

    result = await _thesis_agent.ainvoke(ThesisState(
        ticker=state["ticker"],
        company_name=state.get("company_name", state["ticker"]),
        company_profile=_prepare_profile(state.get("company_profile") or {}),
        fundamental_analysis=state.get("fundamental_analysis"),
        screener_metrics=_prepare_screener(state.get("raw_screener_data") or {}),
        news_analysis=_prepare_news(state.get("news_analysis") or {}),
        thesis=None,
        error=None,
    ))

    updates: dict = {"thesis": result.get("thesis")}
    if result.get("error"):
        updates["errors"] = state.get("errors", []) + [result["error"]]
    return updates


def format_output_node(state: SupervisorState) -> dict:
    profile     = state.get("company_profile") or {}
    fundamental = state.get("fundamental_analysis") or ""
    screener    = _prepare_screener(state.get("raw_screener_data") or {})
    news        = state.get("news_analysis") or {}
    thesis      = state.get("thesis") or {}
    ticker      = state.get("ticker", "N/A")

    signal    = thesis.get("investment_signal") or {}
    reasoning = signal.get("reasoning") or {}

    report = f"""
{'='*75}
📊  INVESTMENT RESEARCH REPORT
    {profile.get('company_name', 'Unknown')} ({ticker})
    {profile.get('sector', 'Unknown')} Sector  |  Generated: {CURRENT_DATE}
{'='*75}

{'─'*75}
1. COMPANY PROFILE
{'─'*75}

{profile.get('business_summary', 'N/A')}

Business Segments:
{_fmt_segments(profile.get('business_segments', []))}

Key Subsidiaries:
{_fmt_subsidiaries(profile.get('subsidiary', []))}

Competitive Moat:
{profile.get('competitive_moat', 'N/A')}

Geographic Presence:
{profile.get('geographic_presence', 'N/A')}

Management:
{profile.get('management_quality', 'N/A')}

Recent Strategic Initiatives:
{_fmt_list(profile.get('recent_strategic_initiatives', []))}

Key Risk Factors:
{_fmt_list(profile.get('key_risk_factors', []))}

{'─'*75}
2. FUNDAMENTAL ANALYSIS
{'─'*75}

Key Financial Metrics:
{_build_metrics_table(screener)}

Fundamental Analysis:
{fundamental}

{'─'*75}
3. NEWS FLOW & MARKET CONTEXT
{'─'*75}

Overall Sentiment : {news.get('overall_sentiment', 'N/A').upper()}  |  Score: {news.get('sentiment_score', 'N/A')}

{news.get('summary', 'N/A')}

Key Headlines:
{_fmt_headlines(news.get('key_headlines', []))}

Macro Factors:
{_fmt_list(news.get('macro_factors', []))}

Sector Trends:
{_fmt_list(news.get('sector_trends', []))}

Upcoming Catalysts:
{_fmt_list(news.get('upcoming_catalysts', []))}

Emerging Risks:
{_fmt_list(news.get('emerging_risks', []))}

{'─'*75}
4. INVESTMENT THESIS & SIGNAL
{'─'*75}

🎯  SIGNAL    : {signal.get('signal', 'HOLD')}
    Confidence: {signal.get('confidence', 'N/A')}  |  Horizon: {signal.get('time_horizon', 'medium')}

💰  Price Targets:
    Current : {signal.get('current_price_context', 'N/A')}
    Bear    : ₹{signal.get('target_price_low', 'N/A')}
    Base    : ₹{signal.get('target_price_base', 'N/A')}
    Bull    : ₹{signal.get('target_price_high', 'N/A')}
    Method  : {signal.get('target_price_methodology', 'N/A')}

📝  Executive Summary:
{thesis.get('executive_summary', 'N/A')}

📰  News Impact on Thesis:
{thesis.get('news_flow_impact', 'N/A')}

📈  Bullish Factors:
{_fmt_list(reasoning.get('bullish_factors', []))}

📉  Bearish Factors:
{_fmt_list(reasoning.get('bearish_factors', []))}

⚖️   Decision Logic:
{reasoning.get('decision_logic', 'N/A')}

🔑  Tiebreaker:
{reasoning.get('tiebreaker', 'N/A')}

🔄  What Would Change the Signal:
{_fmt_list(reasoning.get('what_would_change_signal', []))}

🚩  Red Flags:
{_fmt_list(thesis.get('red_flags', []))}

🐂  Bull Case:
{thesis.get('bull_case', 'N/A')}

🐻  Bear Case:
{thesis.get('bear_case', 'N/A')}

🎒  Portfolio Fit:
{thesis.get('portfolio_fit', 'N/A')}

{'─'*75}
5. DATA QUALITY & CAVEATS
{'─'*75}

Report Date   : {CURRENT_DATE}
Data Freshness: {thesis.get('data_freshness', 'Unknown')}
News Freshness: {news.get('data_freshness', 'Unknown')}

Data Quality Flags:
{_fmt_list(thesis.get('data_quality_flags', []), bullet='⚠')}

Pipeline Errors:
{_fmt_list(state.get('errors', []), bullet='⚠') if state.get('errors') else '  • None'}

{'='*75}
"""
    return {**state, "final_report": report}


# ── Graph ─────────────────────────────────────────────────────────────────────

def create_supervisor():
    workflow = StateGraph(SupervisorState)

    workflow.add_node("validate",               validate_input_node)
    workflow.add_node("resolve_ticker",         resolve_ticker_node)
    workflow.add_node("company_research",       company_research_node)
    workflow.add_node("handle_missing_profile", handle_missing_profile)
    workflow.add_node("fundamental",            fundamental_node)
    workflow.add_node("news",                   news_node)
    workflow.add_node("thesis",                 thesis_node)
    workflow.add_node("format_output",          format_output_node)

    workflow.set_entry_point("validate")

    workflow.add_edge("validate",       "resolve_ticker")
    workflow.add_edge("resolve_ticker", "company_research")

    workflow.add_conditional_edges(
        "company_research",
        dispatch_parallel,
        ["fundamental", "news", "handle_missing_profile"],
    )

    workflow.add_edge("fundamental",            "thesis")
    workflow.add_edge("news",                   "thesis")
    workflow.add_edge("handle_missing_profile", END)
    workflow.add_edge("thesis",                 "format_output")
    workflow.add_edge("format_output",          END)

    return workflow.compile()


supervisor = create_supervisor()
