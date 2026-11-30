from datetime import date, datetime
from zoneinfo import ZoneInfo

from app.schemas.article import Article, ArticleCategory, SourceType
from app.services.freshness_service import (
    filter_articles_to_window,
    get_previous_week_window,
)


def _article(name, published_at):
    return Article(
        title=f"{name} cryptography development",
        url=f"https://example.com/{name.lower()}",
        source_name="Example",
        source_type=SourceType.WEB,
        category=ArticleCategory.CRYPTOGRAPHY,
        published_at=published_at,
    )


def test_previous_week_window_is_monday_to_monday_ist():
    start, end = get_previous_week_window(
        reference_date=date(2026, 11, 30),
        timezone_name="Asia/Kolkata",
    )

    assert start == datetime(2026, 11, 23, 0, 0, tzinfo=ZoneInfo("Asia/Kolkata"))
    assert end == datetime(2026, 11, 30, 0, 0, tzinfo=ZoneInfo("Asia/Kolkata"))


def test_freshness_filter_excludes_old_future_and_undated_items():
    start, end = get_previous_week_window(
        reference_date=date(2026, 11, 30),
        timezone_name="Asia/Kolkata",
    )
    tz = ZoneInfo("Asia/Kolkata")

    articles = [
        _article("inside-start", datetime(2026, 11, 23, 0, 0, tzinfo=tz)),
        _article("inside-week", datetime(2026, 11, 27, 12, 0, tzinfo=tz)),
        _article("before-window", datetime(2026, 11, 22, 23, 59, tzinfo=tz)),
        _article("at-exclusive-end", datetime(2026, 11, 30, 0, 0, tzinfo=tz)),
        _article("unknown-date", None),
    ]

    eligible, excluded = filter_articles_to_window(articles, start, end)

    assert [item.title for item in eligible] == [
        "inside-start cryptography development",
        "inside-week cryptography development",
    ]
    assert excluded == 3


def test_date_only_publication_value_is_supported():
    start, end = get_previous_week_window(
        reference_date=date(2026, 11, 30),
        timezone_name="Asia/Kolkata",
    )
    article = _article("date-only", date(2026, 11, 24))

    eligible, excluded = filter_articles_to_window([article], start, end)

    assert len(eligible) == 1
    assert excluded == 0
