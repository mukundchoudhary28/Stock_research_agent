from typing import TypedDict, Optional, Dict, Any


class FundamentalState(TypedDict):
    ticker: str
    company_name: Optional[str]
    company_profile: Optional[Dict[str, Any]]   # Passed through from company research agent
    raw_screener_data: Optional[Dict[str, Any]] # Raw structured output from Screener.in
    fundamental_analysis: Optional[str]         # LLM-generated analysis text
    error: Optional[str]
