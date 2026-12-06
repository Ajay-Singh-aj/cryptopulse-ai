from typing import TypedDict

from app.schemas.article import Article
from app.schemas.newsletter import Newsletter


class CryptoPulseState(TypedDict, total=False):
    """Shared state for the CryptoPulse AI workflow."""

    execution_id: str

    # Research
    raw_results: list[dict]
    articles: list[Article]
    research_errors: list[str]
    source_diagnostics: dict
    weekly_filter_diagnostics: dict

    # Processing
    relevant_articles: list[Article]
    verified_articles: list[Article]
    verification_diagnostics: dict
    analyzed_articles: list[Article]
    repeat_filter_diagnostics: dict

    # Newsletter
    newsletter: Newsletter

    # Workflow tracking
    errors: list[str]
