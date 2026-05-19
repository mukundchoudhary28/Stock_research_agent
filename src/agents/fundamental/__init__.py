"""
Fundamental Analysis Agent

Scrapes Screener.in for financial data and produces a detailed LLM-written
fundamental analysis note.

Usage::

    from src.agents.fundamental import create_fundamental_agent, FundamentalState

    agent = create_fundamental_agent()
    result = agent.invoke(FundamentalState(
        ticker="HINDALCO",
        company_name="Hindalco Industries",
        company_profile=profile_dict,
        raw_screener_data=None,
        fundamental_analysis=None,
        error=None,
    ))
    print(result["fundamental_analysis"])
"""

from .graph import create_fundamental_agent, fundamental_agent
from .state import FundamentalState

__all__ = [
    "create_fundamental_agent",
    "fundamental_agent",
    "FundamentalState",
]
