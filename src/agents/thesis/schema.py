from pydantic import BaseModel, Field
from typing import List, Optional, Literal


class SignalReasoning(BaseModel):
    bullish_factors: List[str] = Field(
        description="Top 3-5 factors supporting BUY. Each must cite a specific number."
    )
    bearish_factors: List[str] = Field(
        description="Top 3-5 factors supporting SELL. Each must cite a specific number."
    )
    decision_logic: str = Field(
        description="Step-by-step weighing: 'Bullish factor X is strong, but bearish factor Y outweighs it because...'"
    )
    tiebreaker: str = Field(
        description="What specifically tipped the scale. Must reference a specific metric or valuation level."
    )
    what_would_change_signal: List[str] = Field(
        description="2-3 specific conditions that flip the signal, each with a number. "
                    "e.g. 'Becomes BUY if PB drops below 0.6x' or 'Becomes SELL if D/E exceeds 12x'"
    )


class InvestmentSignal(BaseModel):
    signal: Literal["BUY", "SELL", "HOLD"]
    confidence: float = Field(
        ge=0.0, le=1.0,
        description="0.8-1.0: strong conviction. 0.6-0.8: moderate, risks unresolved. "
                    "0.4-0.6: low conviction, needs catalyst. Below 0.4: HOLD only."
    )
    time_horizon: Literal["short_term", "medium_term", "long_term"]

    target_price_low: float = Field(description="Bear case target price — must be derived from PB, PE, or DCF")
    target_price_base: float = Field(description="Base case target price")
    target_price_high: float = Field(description="Bull case target price")
    target_price_methodology: str = Field(description="Explain derivation method and assumptions")

    current_price_context: str = Field(description="Current valuation multiples — e.g. 'Trading at 0.74x PB vs 1.2x historical average'")
    conviction_drivers: List[str] = Field(description="Top 3 reasons for the signal. Each must cite a specific number.")
    key_risks: List[str] = Field(description="Top 3 risks that could invalidate the thesis. Each must cite a specific number.")
    key_catalysts: List[str] = Field(description="Upcoming events that could change the signal.")
    reasoning: SignalReasoning


class InvestmentThesis(BaseModel):
    ticker: str
    company_name: str

    executive_summary: str = Field(description="2-3 paragraphs. Lead with signal. Every claim must cite a number.")
    news_flow_impact: str = Field(description="How recent news affects the investment case. Flag any contradictions with fundamentals.")

    investment_signal: InvestmentSignal

    red_flags: List[str] = Field(description="Deal-breakers or major concerns. Each must cite a number.")
    bull_case: str = Field(description="Best case scenario with specific upside target.")
    bear_case: str = Field(description="Worst case scenario with specific downside floor.")
    portfolio_fit: str = Field(description="Who should own this — risk tolerance, mandate, position sizing.")

    data_quality_flags: List[str] = Field(
        default_factory=list,
        description="Data gaps or conflicts affecting confidence. e.g. 'FCF unavailable', 'ROCE figures conflict'"
    )
    data_freshness: str = Field(description="Date thesis was generated.")