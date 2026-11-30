from types import SimpleNamespace

from app.schemas.article import Article, ArticleCategory, SourceType
from app.services import newsletter_service


def _candidate(title, source_type, source_name, score, category):
    return Article(
        title=title,
        url=f"https://example.com/{title.lower().replace(' ', '-')}",
        source_name=source_name,
        source_type=source_type,
        category=category,
        relevance_score=score,
    )


def test_accessible_research_paper_gets_priority_over_higher_scoring_nist_item(monkeypatch):
    monkeypatch.setattr(
        newsletter_service,
        "get_settings",
        lambda: SimpleNamespace(MAX_ARTICLES_PER_NEWSLETTER=1),
    )

    nist_item = _candidate(
        "New NIST standards update",
        SourceType.OFFICIAL_ANNOUNCEMENT,
        "NIST",
        99,
        ArticleCategory.CRYPTOGRAPHY,
    )
    paper = _candidate(
        "New cryptographic research paper",
        SourceType.RESEARCH_PAPER,
        "arXiv",
        65,
        ArticleCategory.CRYPTOGRAPHY,
    )

    newsletter = newsletter_service.create_newsletter([nist_item, paper])
    selected = newsletter.sections[0].articles[0]

    assert selected.title == "New cryptographic research paper"


def test_industry_item_is_selected_when_no_research_paper_is_available(monkeypatch):
    monkeypatch.setattr(
        newsletter_service,
        "get_settings",
        lambda: SimpleNamespace(MAX_ARTICLES_PER_NEWSLETTER=1),
    )

    nist_item = _candidate(
        "New NIST standards update",
        SourceType.OFFICIAL_ANNOUNCEMENT,
        "NIST",
        99,
        ArticleCategory.CRYPTOGRAPHY,
    )

    newsletter = newsletter_service.create_newsletter([nist_item])

    assert newsletter.sections[0].articles[0].title == "New NIST standards update"
