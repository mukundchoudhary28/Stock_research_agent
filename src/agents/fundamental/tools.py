"""
Fundamental analysis data aggregator.

Calls the Screener.in scraper and runs each formatting module to produce
the structured dict that is passed to the LLM analysis node.
"""

from .utils.screener import scrape_screener
from .utils.formatting.business_quality import build_business_quality
from .utils.formatting.growth import build_growth
from .utils.formatting.profitability import build_profitability
from .utils.formatting.financial_health import build_financial_health
from .utils.formatting.valuation import build_valuation


def analyze_company(company_name: str, ticker: str) -> dict:
    """
    Scrape Screener.in for *ticker* and compute all fundamental metric categories.

    Returns a dict with keys: ticker, company, business_quality, growth,
    profitability, financial_health, valuation.
    """
    raw_data = scrape_screener(ticker)

    return {
        "ticker":           ticker,
        "company":          company_name,
        "business_quality": build_business_quality(raw_data),
        "growth":           build_growth(raw_data),
        "profitability":    build_profitability(raw_data),
        "financial_health": build_financial_health(raw_data),
        "valuation":        build_valuation(raw_data),
    }
