"""
Company Research Agent

Researches a company via five targeted Tavily web searches, then synthesises
the results into a structured CompanyProfile using a second LLM pass.

Usage::

    from src.agents.company_research import create_company_research_agent, CompanyResearchState

    agent = create_company_research_agent()
    result = await agent.ainvoke(CompanyResearchState(
        ticker="HINDALCO",
        company_name="Hindalco Industries",
        raw_query="Research Hindalco",
        messages=[],
        iteration_count=0,
        web_research_notes=None,
        company_profile=None,
        error=None,
    ))
"""

from .graph import company_research_agent, create_company_research_agent
from .schema import CompanyProfile, BusinessSegment
from .state import CompanyResearchState

__all__ = [
    "company_research_agent",
    "create_company_research_agent",
    "CompanyProfile",
    "BusinessSegment",
    "CompanyResearchState",
]
