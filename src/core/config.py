"""
Shared configuration and constants for the financial research pipeline.
All agents import from here — never hardcode paths or palette values in agent files.
"""
from pathlib import Path
from datetime import datetime

# ── Paths ──────────────────────────────────────────────────────────────────────
ROOT_DIR    = Path(__file__).parent.parent.parent
DATA_DIR    = ROOT_DIR / "data"
ASSETS_DIR  = ROOT_DIR / "assets"
FONT_DIR    = ASSETS_DIR / "fonts"
REPORTS_DIR = ROOT_DIR / "reports"

# ── LLM ───────────────────────────────────────────────────────────────────────
LLM_MODEL       = "gpt-4o-mini"
LLM_TEMPERATURE = 0

# ── Dates ─────────────────────────────────────────────────────────────────────
CURRENT_DATE = datetime.now().strftime("%B %d, %Y")
CURRENT_YEAR = "2026"
CURRENT_FY   = "FY2026"        # Most recent complete Indian fiscal year
RECENT_FYS   = "FY2024 FY2025" # Span both so older filings still surface

# ── PDF colour palette ────────────────────────────────────────────────────────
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

# ── News domain allow/block lists ─────────────────────────────────────────────
NEWS_INCLUDE_DOMAINS = [
    "economictimes.indiatimes.com", "livemint.com", "moneycontrol.com",
    "business-standard.com", "financialexpress.com", "reuters.com",
    "bloomberg.com", "cnbctv18.com", "ndtvprofit.com",
    "thehindubusinessline.com", "rbi.org.in", "sebi.gov.in",
]
NEWS_EXCLUDE_DOMAINS = [
    "instagram.com", "reddit.com", "youtube.com",
    "twitter.com", "x.com", "facebook.com", "quora.com",
]
