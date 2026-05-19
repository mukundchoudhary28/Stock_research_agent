"""
News Analysis Agent

Generates a targeted search strategy, fetches news concurrently via Tavily,
and synthesises a structured NewsAnalysis with sentiment scoring.

Usage::

    from src.agents.news import create_news_agent, NewsState

    agent = create_news_agent()
    result = await agent.ainvoke(NewsState(
        ticker="HINDALCO",
        company_name="Hindalco Industries",
        company_profile=profile_dict,
        search_strategy=None,
        raw_news=None,
        news_analysis=None,
        error=None,
    ))
    print(result["news_analysis"]["overall_sentiment"])
"""

from .graph import create_news_agent, news_agent
from .schema import NewsAnalysis, NewsItem
from .state import NewsState

__all__ = [
    "create_news_agent",
    "news_agent",
    "NewsState",
    "NewsAnalysis",
    "NewsItem",
]
