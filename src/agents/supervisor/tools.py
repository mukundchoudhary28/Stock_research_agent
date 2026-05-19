"""
NSE ticker resolver.

Looks up a company name in the local NSE equities CSV; falls back to a Tavily
web search if no match is found.
"""

from __future__ import annotations

import csv
import json
from difflib import SequenceMatcher
from pathlib import Path

from langchain_core.tools import tool

# ── NSE data loader ───────────────────────────────────────────────────────────

# Path: src/agents/supervisor/tools.py → 4 parents up = project root
_PROJECT_ROOT = Path(__file__).parent.parent.parent.parent
_NSE_CSV_PATH = _PROJECT_ROOT / "data" / "nse_tickers.csv"

_NSE_DATA: list[dict] | None = None


def _load_nse_data() -> list[dict]:
    global _NSE_DATA
    if _NSE_DATA is not None:
        return _NSE_DATA

    if not _NSE_CSV_PATH.exists():
        raise FileNotFoundError(
            f"NSE tickers CSV not found at {_NSE_CSV_PATH}. "
            "Please place data/nse_tickers.csv in the project root."
        )

    _NSE_DATA = []
    with open(_NSE_CSV_PATH, encoding="utf-8") as f:
        for row in csv.DictReader(f):
            symbol = row["SYMBOL"].strip().upper()
            name   = row["NAME OF COMPANY"].strip()
            _NSE_DATA.append({
                "symbol":     symbol,
                "name":       name,
                "name_lower": name.lower(),
                "series":     row.get("SERIES", "EQ"),
                "isin":       row.get("ISIN NUMBER", ""),
            })

    return _NSE_DATA


# ── Matching ──────────────────────────────────────────────────────────────────

def _fuzzy_match(
    query: str, choices: list[dict], threshold: float = 0.6
) -> tuple[str | None, float, str | None]:
    """
    Find best fuzzy match for *query* against the NSE company list.
    Returns (symbol, score, matched_name).
    """
    query = query.lower().strip()
    best_match: dict | None = None
    best_score = 0.0

    for item in choices:
        name = item["name_lower"]

        if query == name:
            return item["symbol"], 1.0, item["name"]

        # Substring match — prefer closer-length results
        if query in name:
            score = len(query) / len(name)
            if score > best_score:
                best_score = score
                best_match = item

        # Fuzzy match
        ratio = SequenceMatcher(None, query, name).ratio()
        if ratio > best_score:
            best_score = ratio
            best_match = item

    if best_match and best_score >= threshold:
        return best_match["symbol"], best_score, best_match["name"]

    return None, 0.0, None


# ── Tool ──────────────────────────────────────────────────────────────────────

@tool
def resolve_ticker(company_name: str) -> str:
    """
    Resolve a company name to its NSE ticker symbol.

    Searches the local NSE equities list first; falls back to a Tavily web
    search if no match is found.

    Args:
        company_name: e.g. "PNB Gilts", "Reliance Industries", "TCS"

    Returns:
        JSON string with keys: ticker, company_name, match_score, source.
    """
    data   = _load_nse_data()
    symbol, score, matched_name = _fuzzy_match(company_name, data, threshold=0.5)

    if symbol:
        return json.dumps({
            "ticker":       symbol,
            "company_name": matched_name,
            "match_score":  round(score, 2),
            "source":       "nse_local",
        })

    return _resolve_ticker_web(company_name)


def _resolve_ticker_web(company_name: str) -> str:
    """Fallback: web search for unlisted or non-NSE companies."""
    import os
    from tavily import TavilyClient

    tavily   = TavilyClient(api_key=os.environ["TAVILY_API_KEY"])
    response = tavily.search(
        query=f"{company_name} stock ticker symbol NSE BSE India",
        search_depth="basic",
        max_results=3,
        include_answer=True,
    )
    answer = response.get("answer", "")
    return json.dumps({
        "ticker":       answer[:20],
        "company_name": company_name,
        "match_score":  0.0,
        "source":       "web_search",
    })
