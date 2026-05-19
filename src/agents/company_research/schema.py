from pydantic import BaseModel, Field
from typing import List, Optional


class BusinessSegment(BaseModel):
    name: str = Field(default="Unnamed Segment", description="Name of the business segment")
    description: str = Field(default="", description="What this segment does")
    revenue_contribution_pct: Optional[float] = Field(
        default=None, description="Approximate % of total revenue if available"
    )


class Subsidiary(BaseModel):
    name: str
    description: str = ""
    ownership_pct: Optional[float] = None


class CompanyProfile(BaseModel):
    """ALL fields have defaults — no validation crashes on partial LLM output."""

    company_name: str = Field(default="", description="Full legal name of the company")
    ticker: str = Field(default="", description="Stock ticker symbol")
    industry: str = Field(default="Unknown", description="Specific industry classification")
    sector: str = Field(default="Unknown", description="Broad sector")

    business_summary: str = Field(
        default="", description="2-3 paragraph overview of what the company does"
    )

    business_segments: List[BusinessSegment] = Field(
        default_factory=list, description="Major revenue-generating business segments"
    )

    subsidiary: List[Subsidiary] = Field(
        default_factory=list, description="List of subsidiaries with ownership stakes and descriptions"
    )

    key_products_services: List[str] = Field(
        default_factory=list, description="Flagship products, services, or brands"
    )

    competitive_moat: str = Field(
        default="Not assessed", description="Sustainable competitive advantages"
    )

    geographic_presence: str = Field(
        default="Not specified", description="Where the company operates"
    )

    management_quality: str = Field(
        default="Not assessed", description="Assessment of leadership"
    )

    recent_strategic_initiatives: List[str] = Field(
        default_factory=list, description="Recent M&A, pivots, AI adoption, restructuring"
    )

    key_risk_factors: List[str] = Field(
        default_factory=list, description="Top 3-5 business risks"
    )

    data_freshness: str = Field(
        default="Not specified", description="Date or period the research data is based on"
    )
