from typing import TypedDict, Optional, Dict, Any, List


class NewsState(TypedDict):
    ticker:       str
    company_name: Optional[str]

    # Input from company research agent
    company_profile: Optional[Dict[str, Any]]

    # LLM-generated search strategy
    search_strategy: Optional[Dict[str, Any]]

    # Aggregated raw news — list of labeled fetch results
    raw_news: Optional[List[Dict[str, Any]]]

    # Final structured output
    news_analysis: Optional[Dict[str, Any]]

    error: Optional[str]