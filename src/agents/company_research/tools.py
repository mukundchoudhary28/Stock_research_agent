from langchain_core.tools import tool
from tavily import AsyncTavilyClient

tavily = AsyncTavilyClient()

# ── Constants ─────────────────────────────────────────────────────────────────

CURRENT_YEAR = "2026"
CURRENT_FY   = "FY2025"        # Most recent complete Indian fiscal year
RECENT_FYS   = "FY2024 FY2025"


# ── Helper ────────────────────────────────────────────────────────────────────

async def _search(
    query: str,
    domains: list[str],
    max_results: int = 4,
    depth: str = "basic",
) -> str:
    response = await tavily.search(
        query=query,
        search_depth=depth,
        max_results=max_results,
        include_domains=domains,
        include_answer=False,
        include_raw_content=False,
    )

    results = response.get("results", [])
    if not results:
        return "No results found."

    blocks = []
    for r in results:
        if r.get("score", 0) < 0.3:
            continue
        blocks.append(
            f"SOURCE: {r.get('url', '')}\n"
            f"RELEVANCE: {r.get('score', 0):.2f}\n\n"
            f"{r.get('content', '').strip()}"
        )

    return "\n\n---\n\n".join(blocks) if blocks else "No sufficiently relevant results found."


# ── Tool 1 — Company Overview ─────────────────────────────────────────────────

@tool
async def get_company_overview(company: str) -> str:
    """
    Use this to answer:
      - What does this company do?
      - What industry and sector is it in?
      - What are its main products, brands, and services?
      - Who are its key customers and end-markets?
      - What is its overall business model and value chain position?

    Do NOT use this for: financial data, segment breakdowns, management bios,
    risk factors, or geographic footprint.
    """
    query = (
        f"{company} business overview products brands services "
        f"industry sector end markets customers value chain {CURRENT_YEAR}"
    )
    domains = [
        "wikipedia.org", "reuters.com", "economictimes.indiatimes.com",
        "business-standard.com", "moneycontrol.com", "livemint.com",
        "annualreports.com",
    ]
    return await _search(query, domains, max_results=4)


# ── Tool 2 — Business Segments & Subsidiaries ─────────────────────────────────

@tool
async def get_business_segments(company: str) -> str:
    """
    Use this to answer:
      - How is the company's revenue split across business segments?
      - What percentage does each segment contribute to total revenue?
      - What does each segment do?
      - What are the major subsidiaries, joint ventures, and associates?

    Do NOT use this for: competitive advantages, risk factors,
    management info, or geographic footprint.
    """
    query = (
        f"{company} segment revenue contribution percentage breakdown "
        f"subsidiaries joint ventures {RECENT_FYS} annual report"
    )
    domains = [
        "screener.in", "tijorifinance.com", "trendlyne.com", "moneycontrol.com",
        "bseindia.com", "nseindia.com", "annualreports.com",
        "economictimes.indiatimes.com",
    ]
    return await _search(query, domains, max_results=5, depth="advanced")


# ── Tool 3 — Strategic Position ───────────────────────────────────────────────

@tool
async def get_strategic_position(company: str) -> str:
    """
    Use this to answer:
      - What are this company's specific competitive advantages and moat?
      - What proprietary assets, captive resources, or barriers protect it?
      - What are the key risks specific to this company?
      - What regulatory, competitive, or operational challenges does it face?
      - What is its credit rating and outlook?

    Do NOT use this for: management info, financial data,
    segment breakdown, or geographic footprint.
    """
    query = (
        f"{company} competitive advantage captive proprietary barriers market share "
        f"specific risks regulatory challenges credit rating {CURRENT_YEAR}"
    )
    domains = [
        "crisil.com", "icra.in", "careedge.in",
        "economictimes.indiatimes.com", "business-standard.com",
        "livemint.com", "reuters.com", "moneycontrol.com",
    ]
    return await _search(query, domains, max_results=5, depth="advanced")


# ── Tool 4 — Geographic Presence ──────────────────────────────────────────────

@tool
async def get_geographic_presence(company: str) -> str:
    """
    Use this to answer:
      - Which specific countries or states does this company operate in?
      - Where exactly are its manufacturing plants?
      - What is its export revenue as a % of total revenue?
      - Does it have international JVs or distribution partnerships?

    Do NOT use this for: business segments, competitive advantages,
    management info, or financial performance.
    """
    query = (
        f"{company} manufacturing plants names locations states countries "
        f"export revenue percentage international operations {CURRENT_FY}"
    )
    domains = [
        "screener.in", "tijorifinance.com", "annualreports.com",
        "reuters.com", "economictimes.indiatimes.com",
        "moneycontrol.com", "business-standard.com",
    ]
    return await _search(query, domains, max_results=4, depth="basic")


# ── Tool 5 — Management & Governance ─────────────────────────────────────────

@tool
async def get_management_info(company: str) -> str:
    """
    Use this to answer:
      - Who is the CEO or MD by name, and how long have they served?
      - Who are the key promoters and what is their exact % shareholding?
      - What is the board composition and governance quality?
      - Are there red flags — promoter pledging, management churn, related-party issues?
      - What notable capital-allocation decisions has management made recently?

    Do NOT use this for: business segments, competitive advantages,
    risk factors, or geographic footprint.
    """
    query = (
        f"{company} MD CEO managing director name appointed since tenure "
        f"promoter shareholding percentage board directors {CURRENT_YEAR}"
    )
    domains = [
        "economictimes.indiatimes.com", "livemint.com",
        "business-standard.com", "reuters.com",
        "moneycontrol.com", "bloomberg.com",
    ]
    return await _search(query, domains, max_results=4)
