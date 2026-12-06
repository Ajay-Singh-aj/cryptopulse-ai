
import re
from urllib.parse import parse_qsl, urlencode, urlsplit

from app.schemas.article import Article


TRACKING_PARAMETERS = {
    "fbclid",
    "gclid",
    "mc_cid",
    "mc_eid",
    "ref",
}


def _normalized_url(value: str) -> str:
    """Normalize common URL differences without discarding meaningful IDs."""

    parts = urlsplit(str(value).strip())
    hostname = (parts.hostname or "").lower()
    if hostname.startswith("www."):
        hostname = hostname[4:]

    path = parts.path.rstrip("/")
    query_items = [
        (key, item)
        for key, item in parse_qsl(parts.query, keep_blank_values=True)
        if not key.lower().startswith("utm_")
        and key.lower() not in TRACKING_PARAMETERS
    ]
    query = urlencode(sorted(query_items))

    return f"{hostname}{path}?{query}".rstrip("?").casefold()


def _normalized_title(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", str(value).casefold()).strip()


def exclude_previously_sent_article(
    articles: list[Article],
    previous_article: dict | None,
) -> tuple[list[Article], int]:
    """
    Exclude a candidate matching the immediately previous send by URL or title.

    Only the latest sent article is compared; this is intentionally not a
    permanent no-repeat catalogue.
    """

    if not previous_article:
        return articles, 0

    previous_url = _normalized_url(previous_article.get("url", ""))
    previous_title = _normalized_title(previous_article.get("title", ""))

    remaining = []
    excluded = 0

    for article in articles:
        same_url = bool(previous_url) and (
            _normalized_url(str(article.url)) == previous_url
        )
        same_title = bool(previous_title) and (
            _normalized_title(article.title) == previous_title
        )

        if same_url or same_title:
            excluded += 1
        else:
            remaining.append(article)

    return remaining, excluded
