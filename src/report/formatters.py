"""
Shared formatting utilities for the PDF report generator.

Keeps colour constants, the PDF-specific screener preparation helper, and
print_summary in one place so they can be imported without pulling in fpdf2.
"""

from datetime import datetime

# ── Colour palette (RGB) ─────────────────────────────────────────────────────

C_NAVY    = (15,  36,  68)
C_TEAL    = (26, 107, 114)
C_GOLD    = (201, 150,  58)
C_BUY     = (30, 132,  73)
C_SELL    = (192,  57,  43)
C_HOLD    = (214, 137,  16)
C_BODY    = (45,  55,  72)
C_GREY    = (138, 148, 166)
C_LIGHT   = (245, 247, 250)
C_WHITE   = (255, 255, 255)
C_RULE    = (209, 217, 230)
C_ORANGE  = (230, 126,  34)

SIGNAL_COLORS = {"BUY": C_BUY, "SELL": C_SELL, "HOLD": C_HOLD}

SENTIMENT_COLORS = {
    "bullish":            C_BUY,
    "cautiously_bullish": (39, 174, 96),
    "neutral":            C_GREY,
    "cautiously_bearish": C_HOLD,
    "bearish":            C_SELL,
}


# ── PDF-specific screener preparation ─────────────────────────────────────────

def prepare_screener_for_pdf(raw: dict) -> dict:
    """
    Extract curated metric rows from the nested screener structure for
    display in the PDF Key Financial Metrics table.

    Each row is a tuple of (label, value_str, context_str).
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
            return ""
        r2 = entry.get("r2")
        return f"{entry['direction']}" + (f" (R2={r2:.2f})" if r2 is not None else "")

    bq, gr, pr, fh, v = "business_quality", "growth", "profitability", "financial_health", "valuation"

    def pe_ctx():
        peer  = val(v, "peer_median_pe")
        ratio = val(v, "pe_premium")
        if peer is not None and ratio is not None:
            return f"vs {peer}x peers ({'discount' if ratio < 1 else 'premium'})"
        return ""

    def roce_ctx():
        peer = val(v, "peer_median_roce")
        rel  = val(v, "roce_relative")
        if peer is not None and rel is not None:
            return f"{'above' if rel >= 1 else 'below'} peer median {peer}%"
        return ""

    return {
        "rows": [
            ("Current Price",     f"Rs. {val(v, 'current_price') or 'N/A'}",     ""),
            ("Market Cap",        f"{val(bq, 'market_cap') or 'N/A'} Cr",        ""),
            ("P/E (TTM)",         f"{val(v, 'pe') or 'N/A'}x",                   pe_ctx()),
            ("P/B",               f"{val(v, 'pb') or 'N/A'}x",                   f"BV/sh Rs.{val(v, 'Book value') or 'N/A'}"),
            ("ROCE",              f"{val(bq, 'roce') or 'N/A'}%",                roce_ctx()),
            ("Avg ROCE (hist.)",  f"{val(bq, 'avg_roce') or 'N/A'}%",            trend(bq, "roce_trend")),
            ("ROE",               f"{val(bq, 'roe') or 'N/A'}%",                 ""),
            ("Avg OPM",           f"{val(bq, 'avg_opm') or 'N/A'}%",             ""),
            ("Avg NPM",           f"{val(pr, 'avg_npm') or 'N/A'}%",             ""),
            ("CFO / PAT (avg)",   f"{val(pr, 'avg_cfo_pat_ratio') or 'N/A'}x",   ">1 = cash-backed"),
            ("Sales CAGR 3Y",     f"{val(gr, 'sales_cagr_3y') or 'N/A'}%",      trend(gr, "sales_trend")),
            ("Sales CAGR 5Y",     f"{val(gr, 'sales_cagr_5y') or 'N/A'}%",      ""),
            ("Sales CAGR 10Y",    f"{val(gr, 'sales_cagr_10y') or 'N/A'}%",     ""),
            ("Profit CAGR 3Y",    f"{val(gr, 'profit_cagr_3y') or 'N/A'}%",     trend(gr, "profit_trend")),
            ("Profit CAGR 5Y",    f"{val(gr, 'profit_cagr_5y') or 'N/A'}%",     ""),
            ("Profit Volatility", f"{val(gr, 'profit_volatility') or 'N/A'}",    "high = cyclical"),
            ("Debt / Equity",     f"{val(fh, 'latest_de') or 'N/A'}x",          trend(fh, "de_trend")),
            ("Interest Coverage", f"{val(fh, 'latest_icr') or 'N/A'}x",         trend(fh, "icr_trend")),
            ("FCF (latest)",      f"{val(fh, 'latest_fcf') or 'N/A'} Cr",       trend(fh, "fcf_trend")),
            ("Promoter Holding",  f"{val(bq, 'promoter_holding_latest') or 'N/A'}%", trend(bq, "promoter_holding_trend")),
            ("Institutional",     f"{val(bq, 'institutional_holding_latest') or 'N/A'}%", ""),
        ]
    }


# ── CLI summary printer ───────────────────────────────────────────────────────

def print_summary(result: dict) -> None:
    """Print a concise pipeline summary to stdout."""
    thesis  = result.get("thesis") or {}
    signal  = thesis.get("investment_signal") or {}
    news    = result.get("news_analysis") or {}
    errors  = result.get("errors") or []

    print(f"\n{'-'*60}")
    print(f"  SUMMARY")
    print(f"{'-'*60}")
    print(f"  Company   : {result.get('company_name', 'N/A')} ({result.get('ticker', 'N/A')})")
    print(f"  Signal    : {signal.get('signal', 'N/A')}")
    print(f"  Confidence: {signal.get('confidence', 'N/A')}")
    print(f"  Horizon   : {signal.get('time_horizon', 'N/A')}")
    print(f"  Sentiment : {news.get('overall_sentiment', 'N/A')} "
          f"(score: {news.get('sentiment_score', 'N/A')})")
    print(f"  Targets   : Rs.{signal.get('target_price_low', 'N/A')} / "
          f"Rs.{signal.get('target_price_base', 'N/A')} / "
          f"Rs.{signal.get('target_price_high', 'N/A')}")
    if errors:
        print(f"\n  (!) {len(errors)} pipeline error(s):")
        for e in errors:
            print(f"     * {e}")
    print(f"{'-'*60}\n")
