from typing import TypedDict, Optional, Dict, Any, Annotated, List
from langchain_core.messages import BaseMessage
import operator


class SupervisorState(TypedDict):
    # Input
    raw_query: str
    company_name: Optional[str]

    # Derived
    ticker: Optional[str]
    intent: str   # buy | sell | hold | research
    horizon: str  # short | medium | long

    # Sub-agent outputs
    company_profile: Optional[Dict[str, Any]]
    raw_screener_data: Optional[Dict[str, Any]]
    fundamental_analysis: Optional[str]
    news_analysis: Optional[Dict[str, Any]]

    # Final outputs
    thesis: Optional[Dict[str, Any]]
    final_report: Optional[str]

    # Orchestration
    messages: Annotated[List[BaseMessage], operator.add]
    iteration_count: int
    errors: Annotated[List[str], operator.add]
