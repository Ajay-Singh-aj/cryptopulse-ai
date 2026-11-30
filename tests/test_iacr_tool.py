from app.tools import iacr_tool


class FakeResponse:
    status_code = 200
    text = """<?xml version="1.0"?>
    <rss version="2.0">
      <channel>
        <title>IACR Cryptology ePrint Archive</title>
        <item>
          <title>2026/1234: New Cryptographic Research Paper</title>
          <link>https://eprint.iacr.org/2026/1234</link>
          <description><![CDATA[An abstract about a new cryptographic method.]]></description>
          <pubDate>Mon, 30 Nov 2026 12:00:00 GMT</pubDate>
          <author>Research Author</author>
        </item>
      </channel>
    </rss>
    """

    def raise_for_status(self):
        return None


def test_iacr_search_returns_original_paper_link_and_publication_date(monkeypatch):
    monkeypatch.setattr(
        iacr_tool.httpx,
        "get",
        lambda *args, **kwargs: FakeResponse(),
    )

    papers = iacr_tool.search_iacr(max_results=5)

    assert len(papers) == 1
    assert papers[0]["title"] == "New Cryptographic Research Paper"
    assert papers[0]["url"] == "https://eprint.iacr.org/2026/1234"
    assert papers[0]["source_name"] == "IACR Cryptology ePrint"
    assert papers[0]["source_type"] == "research_paper"
    assert papers[0]["published_at"].isoformat() == "2026-11-30T12:00:00+00:00"
