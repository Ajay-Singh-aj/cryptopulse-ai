from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from app.config import get_settings
from app.schemas.article import Article


def get_previous_week_window(
    reference_date: date | None = None,
    timezone_name: str | None = None,
) -> tuple[datetime, datetime]:
    """Return the previous complete Monday-to-Monday reporting window."""

    timezone_name = timezone_name or get_settings().TIMEZONE
    tz = ZoneInfo(timezone_name)
    today = reference_date or datetime.now(tz).date()

    this_week_monday = today - timedelta(days=today.weekday())
    previous_week_monday = this_week_monday - timedelta(days=7)

    start = datetime.combine(previous_week_monday, time.min, tzinfo=tz)
    end = datetime.combine(this_week_monday, time.min, tzinfo=tz)
    return start, end


def _publication_datetime(value, tz: ZoneInfo) -> datetime | None:
    if value is None:
        return None

    if isinstance(value, datetime):
        published = value
    elif isinstance(value, date):
        published = datetime.combine(value, time.min)
    elif isinstance(value, str):
        text = value.strip()
        if not text:
            return None
        try:
            published = datetime.fromisoformat(text.replace("Z", "+00:00"))
        except ValueError:
            try:
                published_date = date.fromisoformat(text[:10])
                published = datetime.combine(published_date, time.min)
            except ValueError:
                return None
    else:
        return None

    if published.tzinfo is None:
        published = published.replace(tzinfo=tz)

    return published.astimezone(tz)


def filter_articles_to_window(
    articles: list[Article],
    start: datetime,
    end: datetime,
) -> tuple[list[Article], int]:
    """
    Keep only items with a verifiable publication date in [start, end).

    Items with missing or invalid publication dates are excluded. Discovery
    timestamps are deliberately not used as substitutes for publication dates.
    """

    tz = start.tzinfo or ZoneInfo(get_settings().TIMEZONE)
    eligible = []
    excluded = 0

    for article in articles:
        published = _publication_datetime(article.published_at, tz)
        if published is None or not (start <= published < end):
            excluded += 1
            continue

        eligible.append(
            article.model_copy(update={"published_at": published})
        )

    return eligible, excluded
