
from app.schemas.article import Article, ArticleCategory, SourceType
from app.services.article_memory_service import (
    exclude_previously_sent_article,
)


def _article(title, url):
    return Article(
        title=title,
        url=url,
        source_name="Example Research",
        source_type=SourceType.RESEARCH_PAPER,
        category=ArticleCategory.CRYPTOGRAPHY,
        verified=True,
    )


def test_excludes_previous_article_by_url_and_ignores_tracking_parameters():
    previous = {
        "title": "Old title from source",
        "url": "https://www.example.com/research/paper-1?utm_source=mail",
        "sent_day": "monday",
    }
    repeated = _article(
        "Slightly revised title",
        "https://example.com/research/paper-1?utm_campaign=wednesday",
    )
    alternative = _article(
        "A different cryptography paper",
        "https://example.com/research/paper-2",
    )

    remaining, excluded = exclude_previously_sent_article(
        [repeated, alternative],
        previous,
    )

    assert excluded == 1
    assert [str(item.url) for item in remaining] == [
        "https://example.com/research/paper-2"
    ]


def test_excludes_same_title_when_source_url_changes():
    previous = {
        "title": "Quantum Safe Payment Signatures",
        "url": "https://old.example.com/paper",
    }
    same_article = _article(
        "Quantum-safe payment signatures!",
        "https://mirror.example.com/new-path",
    )

    remaining, excluded = exclude_previously_sent_article(
        [same_article],
        previous,
    )

    assert remaining == []
    assert excluded == 1


def test_keeps_all_candidates_when_no_previous_send_exists():
    candidates = [
        _article("First cryptography paper", "https://example.com/1"),
        _article("Second cryptography paper", "https://example.com/2"),
    ]

    remaining, excluded = exclude_previously_sent_article(candidates, None)

    assert remaining == candidates
    assert excluded == 0
