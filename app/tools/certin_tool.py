import re
from datetime import datetime

import httpx
from bs4 import BeautifulSoup
from urllib.parse import urljoin

CERTIN_URL = (
    "https://www.cert-in.org.in/"
    "s2cMainServlet?pageid=PUBADVLIST02"
)

DATE_PATTERNS = [
    re.compile(
        r"Original Issue Date:\s*([A-Za-z]+\s+\d{1,2},\s+\d{4})",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b([A-Za-z]+\s+\d{1,2},\s+\d{4})\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(\d{1,2}\s+[A-Za-z]+\s+\d{4})\b",
        re.IGNORECASE,
    ),
]


def _parse_date(text):
    for pattern in DATE_PATTERNS:
        match = pattern.search(text)
        if not match:
            continue
        value = match.group(1)
        for date_format in ("%B %d, %Y", "%d %B %Y"):
            try:
                return datetime.strptime(value, date_format)
            except ValueError:
                pass
    return None


def search_certin(max_results: int = 10) -> list[dict]:
    """Retrieve CERT-In advisories and publication dates from listing rows."""

    response = httpx.get(
        CERTIN_URL,
        timeout=30.0,
        follow_redirects=True,
        headers={"User-Agent": "Mozilla/5.0 CryptoPulseAI/1.0"},
    )
    response.raise_for_status()

    soup = BeautifulSoup(response.text, "html.parser")
    advisories = []
    seen_urls = set()

    for link in soup.find_all("a", href=True):
        title = link.get_text(" ", strip=True)
        url = urljoin(CERTIN_URL, link["href"])

        if not title or url in seen_urls:
            continue
        if "VLCODE=CIAD-" not in url:
            continue

        seen_urls.add(url)
        row = link.find_parent("tr") or link.parent
        row_text = row.get_text(" ", strip=True) if row else title

        advisories.append({
            "title": title,
            "url": url,
            "source_name": "CERT-In",
            "source_type": "security_advisory",
            "published_at": _parse_date(row_text),
        })

        if len(advisories) >= max_results:
            break

    return advisories
