
import sqlite3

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


def test_saving_new_send_replaces_the_previous_singleton_record(monkeypatch):
    connection = sqlite3.connect(":memory:")
    connection.row_factory = sqlite3.Row
    create_tables(connection)
    monkeypatch.setattr(repository, "get_connection", lambda: connection)

    monday_article = _article(
        "Monday research paper",
        "https://example.com/monday",
    )
    wednesday_article = _article(
        "Wednesday research paper",
        "https://example.com/wednesday",
    )

    repository.save_last_sent_article(monday_article, "monday")
    monday_record = repository.get_last_sent_article()

    assert monday_record["title"] == "Monday research paper"
    assert monday_record["sent_day"] == "monday"

    repository.save_last_sent_article(wednesday_article, "wednesday")
    latest_record = repository.get_last_sent_article()

    assert latest_record["title"] == "Wednesday research paper"
    assert latest_record["url"] == "https://example.com/wednesday"
    assert latest_record["sent_day"] == "wednesday"

    count = connection.execute(
        "SELECT COUNT(*) AS total FROM newsletter_last_sent_article"
    ).fetchone()["total"]
    assert count == 1

    connection.close()


def test_rejects_unsupported_send_day(monkeypatch):
    monkeypatch.setattr(repository, "get_connection", lambda: None)
    article = _article("Monday research paper", "https://example.com/monday")

    try:
        repository.save_last_sent_article(article, "friday")
    except ValueError as exc:
        assert "monday" in str(exc)
    else:
        raise AssertionError("Unsupported day should have raised ValueError")
