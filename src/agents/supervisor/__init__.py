"""
Supervisor Agent — Multi-Agent Orchestrator

Entry point for the entire investment research workflow.

Usage::

    from src.agents.supervisor import supervisor, SupervisorState

    result = await supervisor.ainvoke({
        "raw_query":            "Research Hindalco, give me a buy/sell/hold",
        "company_name":         None,
        "ticker":               None,
        "intent":               None,
        "horizon":              None,
        "company_profile":      None,
        "raw_screener_data":    None,
        "fundamental_analysis": None,
        "news_analysis":        None,
        "thesis":               None,
        "final_report":         None,
        "messages":             [],
        "iteration_count":      0,
        "errors":               [],
    })
"""

from .graph import create_supervisor, supervisor
from .state import SupervisorState

__all__ = ["create_supervisor", "supervisor", "SupervisorState"]
