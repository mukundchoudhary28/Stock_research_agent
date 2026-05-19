from typing import TypedDict, Optional, Dict, Any

class ThesisState(TypedDict):
    # Inputs from subagents
    ticker: str
    company_name: Optional[str]
    company_profile: Optional[Dict[str, Any]]      # From Company Research Agent
    
    screener_metrics: Optional[Dict[str, Any]]
    fundamental_analysis: Optional[str]            # From Fundamental Agent (text)
    news_analysis: Optional[Dict[str, Any]]        # From News Agent
    
    # Output
    thesis: Optional[Dict[str, Any]]
    error: Optional[str]