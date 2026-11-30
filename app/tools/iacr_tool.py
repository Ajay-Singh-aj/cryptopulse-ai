import re
from datetime import datetime, timezone

import feedparser
import httpx
from bs4 import BeautifulSoup

IACR_RSS_URL = "https://eprint.iacr.org/rss/rss.xml"
IACR_BASE_URL = "https://eprint.iacr.org"


def search_iacr(max_results: int = 30) -> list[dict]:
    """Retrieve recent IACR papers from the archive RSS feed."""

    response = httpx.get(
        IACR_RSS_URL,
        timeout=30.0,
        follow_redirects=True,
        headers={"User-Agent": "CryptoPulseAI/1.0 (research discovery)"},
    )
    response.raise_for_status()

    feed = feedparser.parse(response.text)
    if feed.bozo and not feed.entries:
        raise RuntimeError("IACR RSS feed could not be parsed.")
    if not feed.entries:
        return []

    papers = []
    seen_urls = set()

    for entry in feed.entries:
        title = str(entry.get("title") or "").strip()
        link = str(entry.get("link") or "").strip()

        id_match = re.search(r"(20\d{2}/\d+)", title + " " + link)
        if not link and id_match:
            link = f"{IACR_BASE_URL}/{id_match.group(1)}"

        if not title or not link:
            continue

        if link.startswith("/"):
            link = f"{IACR_BASE_URL}{link}"

        if "eprint.iacr.org/" not in link:
            continue

        if id_match and title.startswith(id_match.group(1)):
            title = re.sub(
                r"^20\d{2}/\d+\s*[:\-]\s*",
                "",
                title,
            ).strip()

        published_struct = (
            entry.get("published_parsed")
            or entry.get("updated_parsed")
        )
        if not published_struct:
            continue

        published_at = datetime(
            *published_struct[:6],
            tzinfo=timezone.utc,
        )

        if link in seen_urls:
            continue
        seen_urls.add(link)

        summary_html = str(entry.get("summary") or entry.get("description") or "")
        summary = BeautifulSoup(summary_html, "html.parser").get_text(
            " ",
            strip=True,
        )

        author_text = str(entry.get("author") or "").strip()
        authors = [author_text] if author_text else []

        papers.append({
            "title": title,
            "url": link,
            "source_name": "IACR Cryptology ePrint",
            "source_type": "research_paper",
            "authors": authors,
            "description": summary or None,
            "published_at": published_at,
        })

        if len(papers) >= max_results:
            break

    return papers
