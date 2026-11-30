from types import SimpleNamespace

from app.agents.relevance_agent import filter_relevant_articles
from app.schemas.article import Article, ArticleCategory, SourceType


def test_filter_relevant_articles():
    articles = [
        Article(
            title="Post Quantum Cryptography in Payment Systems",
            url="https://example.com/pqc",
            source_name="Test",
            source_type=SourceType.WEB,
            category=ArticleCategory.CRYPTOGRAPHY,
            description="Research on post-quantum cryptography.",
        ),
        Article(
            title="General Technology News",
            url="https://example.com/general",
            source_name="Test",
            source_type=SourceType.WEB,
            category=ArticleCategory.CYBERSECURITY,
            description="An unrelated general technology update.",
        ),
    ]

    results = filter_relevant_articles(articles)

    assert all(
        article.relevance_score >= 60
        for article in results
    )


def test_research_paper_bypasses_keyword_prefilter_and_gets_llm_review(monkeypatch):
    """A relevant paper with uncommon terms must reach the LLM for assessment."""

    calls = []

    class FakeLLM:
        def invoke(self, prompt, config=None):
            calls.append(prompt)
            return SimpleNamespace(
                content=(
                    '{"relevance_score": 92, '
                    '"category": "cryptography", '
                    '"reason": "A new formal cryptographic contribution."}'
                )
            )

    monkeypatch.setattr(
        "app.agents.relevance_agent.get_llm",
        lambda: FakeLLM(),
    )

    paper = Article(
        title="Formal Soundness of a Distributed Protocol",
        url="https://eprint.iacr.org/2026/999",
        source_name="IACR Cryptology ePrint",
        source_type=SourceType.RESEARCH_PAPER,
        category=ArticleCategory.CRYPTOGRAPHY,
        description="A proof of soundness for a distributed protocol under a new adversarial model.",
    )

    results = filter_relevant_articles([paper])

    assert len(calls) == 1
    assert len(results) == 1
    assert results[0].title == paper.title
    assert results[0].relevance_score == 92
