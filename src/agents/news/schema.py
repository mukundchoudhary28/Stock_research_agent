from typing import Literal, List, Optional,Dict
from pydantic import BaseModel, Field, model_validator


# ── Search Strategy ───────────────────────────────────────────────────────────

class NewsDriver(BaseModel):
    driver: str
    category: Literal[
        "macroeconomic", "industry", "operational", "regulatory",
        "commodity", "currency", "consumer", "technology", "geopolitical"
    ]
    impact_direction: Literal["positive", "negative", "mixed"] = Field(
        description=(
            "Effect of a RISE or IMPROVEMENT in this driver on the company. "
            "Producer benefits from rising commodity prices → positive. "
            "Manufacturer paying higher input costs → negative."
        )
    )
    importance: int = Field(ge=4, le=5)
    rationale: str
    search_query: str


class ShortTermCatalyst(BaseModel):
    catalyst: str
    importance: int = Field(ge=4, le=5)
    impact_direction: Literal["positive", "negative", "mixed"]
    search_query: str


class SearchStrategy(BaseModel):
    geography_focus: List[str]
    company_specific_queries: List[str] = Field(min_length=3, max_length=3)
    drivers:   List[NewsDriver]         = Field(min_length=3, max_length=4)
    catalysts: List[ShortTermCatalyst]  = Field(min_length=2, max_length=3)

    @model_validator(mode="after")
    def check_query_budget(self) -> "SearchStrategy":
        total = (
            len(self.company_specific_queries)
            + len(self.drivers)
            + len(self.catalysts)
        )
        if total > 10:
            raise ValueError(
                f"Total queries ({total}) exceeds budget of 10. "
                "Reduce drivers or catalysts."
            )
        return self

    def all_queries(self) -> List[Dict]:
        """Flatten all queries into a labeled list for the fetch node."""
        items = []
        for q in self.company_specific_queries:
            items.append({"query": q, "label": "company", "importance": 5, "impact_direction": "mixed"})
        for d in self.drivers:
            items.append({"query": d.search_query, "label": f"driver:{d.driver}",
                          "importance": d.importance, "impact_direction": d.impact_direction,
                          "rationale": d.rationale})
        for c in self.catalysts:
            items.append({"query": c.search_query, "label": f"catalyst:{c.catalyst}",
                          "importance": c.importance, "impact_direction": c.impact_direction})
        return items


# ── News Analysis ─────────────────────────────────────────────────────────────

class NewsItem(BaseModel):
    headline:         str
    source:           str
    date:             Optional[str] = None
    category:         Literal["macro", "sector", "company-specific"]
    summary:          str = Field(description="2–3 sentence summary")
    impact_direction: Literal["positive", "negative", "neutral", "mixed"]
    impact_magnitude: Literal["high", "medium", "low"]
    impact_rationale: str = Field(description="Why this matters for THIS company specifically")
    affected_segments: List[str] = Field(default_factory=list)


class NewsAnalysis(BaseModel):
    ticker:             str
    company_name:       str
    overall_sentiment:  Literal["bullish", "cautiously_bullish", "neutral", "cautiously_bearish", "bearish"]
    sentiment_score:    float = Field(ge=-1.0, le=1.0, description="-1.0 = strongly bearish, +1.0 = strongly bullish")
    summary:            str   = Field(description="3–4 paragraph written market sentiment note")
    key_headlines:      List[NewsItem] = Field(description="Top 5–8 most impactful news items")
    macro_factors:      List[str] = Field(description="Macro themes affecting the stock")
    sector_trends:      List[str] = Field(description="Sector-specific trends from news")
    upcoming_catalysts: List[str] = Field(description="Events that could move the stock")
    emerging_risks:     List[str] = Field(description="New risks not already in company profile")
    data_freshness:     str       = Field(description="Date range of news analyzed e.g. 'Apr 1 – May 12 2026'")