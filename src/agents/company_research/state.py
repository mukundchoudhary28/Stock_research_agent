from typing import TypedDict, Optional, List, Annotated
from langchain_core.messages import BaseMessage
from .schema import CompanyProfile
import operator


class CompanyResearchState(TypedDict):
    ticker: str
    company_name: Optional[str]
    raw_query: str
    messages: Annotated[List[BaseMessage], operator.add]
    iteration_count: int  # Must be initialised to 0
    web_research_notes: Optional[str]
    company_profile: Optional[CompanyProfile]
    error: Optional[str]
