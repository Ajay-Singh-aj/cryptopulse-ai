import sqlite3
from datetime import date

from app.database.models import create_tables
from app.database import repository
from app.schemas.article import Article, ArticleCategory, SourceType


def _article(title, url):
    return Article(
        title=title,
        url=url,
        source_name="Example Research",
        source_type=SourceType.RESEARCH_PAPER,
        category=ArticleCategory.CRYPTOGRAPHY,
        verified=True,
    )


def _database(monkeypatch):
    connection = sqlite3.connect(":memory:")
    connection.row_factory = sqlite3.Row
    create_tables(connection)
    monkeypatch.setattr(repository, "get_connection", lambda: connection)
    return connection


def test_issue_claim_is_idempotent_and_finalizes_article_memory(monkeypatch):
    connection = _database(monkeypatch)
    issue_date = date(2026, 12, 9)
    article = _article(
        "Wednesday research paper",
        "https://example.com/wednesday",
    )

    assert repository.claim_newsletter_issue(issue_date, "wednesday") is True
    assert repository.claim_newsletter_issue(issue_date, "wednesday") is False

    repository.finalize_newsletter_issue(
        issue_date=issue_date,
        send_day="wednesday",
        sent_count=3,
        failed_count=1,
        article=article,
    )

    issue = connection.execute(
        """
        SELECT issue_date, send_day, status, sent_count, failed_count
        FROM newsletter_issue_dispatches
        WHERE issue_date = ?
        """,
        (issue_date.isoformat(),),
    ).fetchone()

    assert issue["send_day"] == "wednesday"
    assert issue["status"] == "partial"
    assert issue["sent_count"] == 3
    assert issue["failed_count"] == 1

    previous_article = repository.get_last_sent_article()
    assert previous_article["title"] == "Wednesday research paper"
    assert previous_article["sent_day"] == "wednesday"

    # A completed issue remains claimed, including after partial delivery.
    assert repository.claim_newsletter_issue(issue_date, "wednesday") is False
    connection.close()


def test_issue_claim_can_be_released_when_no_email_was_accepted(monkeypatch):
    connection = _database(monkeypatch)
    issue_date = date(2026, 12, 14)

    assert repository.claim_newsletter_issue(issue_date, "monday") is True
    repository.release_newsletter_issue(issue_date)

    assert repository.claim_newsletter_issue(issue_date, "monday") is True
    connection.close()


def test_claim_rejects_unsupported_issue_day(monkeypatch):
    monkeypatch.setattr(repository, "get_connection", lambda: None)

    try:
        repository.claim_newsletter_issue(date(2026, 12, 11), "friday")
    except ValueError as exc:
        assert "monday" in str(exc)
    else:
        raise AssertionError("Unsupported day should have raised ValueError")
