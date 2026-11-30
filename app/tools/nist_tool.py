import re
from datetime import datetime

import httpx
from bs4 import BeautifulSoup
from urllib.parse import urljoin

NIST_PQC_URL = (
    "https://csrc.nist.gov/Projects/post-quantum-cryptography/news"
)
DATE_PATTERN = re.compile(
    r"\b(January|February|March|April|May|June|July|August|September|October|November|December)\s+\d{1,2},\s+\d{4}\b",
    re.IGNORECASE,
)


def _extract_published_at(link):
    """Extract the date displayed beside a NIST news link."""

    candidates = [
        link.parent,
        link.parent.parent if link.parent else None,
        link.find_parent("li"),
        link.find_parent("article"),
        link.find_parent("div"),
    ]

    seen = set()
    for node in candidates:
        if node is None or id(node) in seen:
            continue
        seen.add(id(node))
        match = DATE_PATTERN.search(node.get_text(" ", strip=True))
        if match:
            try:
                return datetime.strptime(match.group(0), "%B %d, %Y")
            except ValueError:
                continue

    return None


def search_nist(max_results: int = 10) -> list[dict]:
    """Retrieve NIST PQC news with the displayed publication date."""

    response = httpx.get(
        NIST_PQC_URL,
        timeout=30.0,
        follow_redirects=True,
        headers={"User-Agent": "Mozilla/5.0 CryptoPulseAI/1.0"},
    )
    response.raise_for_status()

    soup = BeautifulSoup(response.text, "html.parser")
    articles = []
    seen_urls = set()
    main_content = soup.find("main") or soup

    for link in main_content.find_all("a", href=True):
        title = link.get_text(" ", strip=True)
        url = urljoin(NIST_PQC_URL, link["href"])

        if not title or len(title) < 20:
            continue
        if "/Projects/post-quantum-cryptography/" not in url:
            continue
        if url.rstrip("/") == NIST_PQC_URL.rstrip("/"):
            continue
        if url in seen_urls:
            continue

        seen_urls.add(url)
        articles.append({
            "title": title,
            "url": url,
            "source_name": "NIST",
            "source_type": "official_announcement",
            "published_at": _extract_published_at(link),
        })

        if len(articles) >= max_results:
            break

    return articles
