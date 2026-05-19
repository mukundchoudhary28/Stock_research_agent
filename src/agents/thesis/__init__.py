"""
Thesis Generation Agent

Consumes outputs from Company Research, Fundamental, and News agents
to generate a definitive BUY / SELL / HOLD investment thesis with
price targets and structured reasoning.

Usage::

    from src.agents.thesis import create_thesis_agent, ThesisState

    agent = create_thesis_agent()
    result = await agent.ainvoke(ThesisState(
        ticker="HINDALCO",
        company_name="Hindalco Industries",
        company_profile=profile_dict,
        screener_metrics=metrics_dict,
        fundamental_analysis=fundamentals_text,
        news_analysis=news_dict,
        thesis=None,
        error=None,
    ))
    print(result["thesis"]["investment_signal"]["signal"])  # BUY / SELL / HOLD
"""

from .graph import create_thesis_agent, thesis_agent, synthesize_thesis_node
from .schema import InvestmentThesis, InvestmentSignal
from .state import ThesisState

__all__ = [
    "create_thesis_agent",
    "thesis_agent",
    "synthesize_thesis_node",
    "ThesisState",
    "InvestmentThesis",
    "InvestmentSignal",
]
