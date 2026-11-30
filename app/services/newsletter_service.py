from uuid import uuid4

from app.config import get_settings
from app.schemas.article import Article, ArticleCategory, SourceType
from app.schemas.newsletter import Newsletter, NewsletterSection


SECTION_TITLES = {
    ArticleCategory.CRYPTOGRAPHY: "Cryptography & Research",
    ArticleCategory.PAYMENT_SECURITY: "Payment Security",
    ArticleCategory.FINTECH_SECURITY: "FinTech Security",
    ArticleCategory.FINTECH_REGULATION: "Fintech & Regulation",
    ArticleCategory.CYBERSECURITY: "Cybersecurity Alerts",
}


def _is_research_paper(article: Article) -> bool:
    return str(article.source_type) == SourceType.RESEARCH_PAPER.value


def create_newsletter(
    articles: list[Article],
    introduction: str | None = None,
) -> Newsletter:
    """Select verified research papers first, then other eligible items."""

    settings = get_settings()
    limit = settings.MAX_ARTICLES_PER_NEWSLETTER

    ordered = sorted(
        articles,
        key=lambda article: (
            article.relevance_score,
            article.published_at.timestamp() if article.published_at else 0,
        ),
        reverse=True,
    )

    research_papers = [
        article for article in ordered if _is_research_paper(article)
    ]
    other_items = [
        article for article in ordered if not _is_research_paper(article)
    ]

    # Research papers get first selection priority. If no accessible,
    # verified paper is available, the best eligible industry item is used.
    selected_articles = (research_papers + other_items)[:limit]

    sections = []
    for category, title in SECTION_TITLES.items():
        category_articles = [
            article
            for article in selected_articles
            if article.category == category
        ]

        if category_articles:
            sections.append(
                NewsletterSection(
                    title=title,
                    articles=category_articles,
                )
            )

    return Newsletter(
        issue_id=str(uuid4()),
        introduction=introduction,
        sections=sections,
        total_articles=len(selected_articles),
        status="draft",
    )
