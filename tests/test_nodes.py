from datetime import datetime
from zoneinfo import ZoneInfo

from app.graph import nodes
from app.schemas.article import Article, ArticleCategory, SourceType


def test_research_node_filters_to_previous_complete_week(monkeypatch):
    tz = ZoneInfo("Asia/Kolkata")
    monkeypatch.setattr(
        nodes,
        "run_research",
        lambda: {
            "execution_id": "test-run",
            "errors": [],
            "source_diagnostics": {
                "arxiv": {
                    "status": "results_found",
                    "accessible": True,
                    "result_count": 1,
                }
            },
            "results": [
                {
                    "title": "New research paper",
                    "url": "https://arxiv.org/abs/2611.12345",
                    "source_name": "arXiv",
                    "source_type": "research_paper",
                    "published_at": datetime(2026, 11, 27, 10, 0, tzinfo=tz),
                },
                {
                    "title": "Old research paper",
                    "url": "https://arxiv.org/abs/2601.12345",
                    "source_name": "arXiv",
                    "source_type": "research_paper",
                    "published_at": datetime(2026, 11, 20, 10, 0, tzinfo=tz),
                },
                {
                    "title": "Paper without a date",
                    "url": "https://arxiv.org/abs/2611.11111",
                    "source_name": "arXiv",
                    "source_type": "research_paper",
                },
            ],
        },
    )
    monkeypatch.setattr(
        nodes,
        "get_previous_week_window",
        lambda: (
            datetime(2026, 11, 23, 0, 0, tzinfo=tz),
            datetime(2026, 11, 30, 0, 0, tzinfo=tz),
        ),
    )

    result = nodes.research_node({})

    assert len(result["articles"]) == 1
    assert result["articles"][0].title == "New research paper"
    assert result["weekly_filter_diagnostics"]["excluded_results"] == 2
    assert result["weekly_filter_diagnostics"]["missing_publication_dates"] == 1
    assert result["source_diagnostics"]["arxiv"]["status"] == "results_found"


def test_analysis_node_excludes_the_previous_send_and_analyzes_the_alternative(monkeypatch):
    previous = {
        "title": "Previously emailed paper",
        "url": "https://arxiv.org/abs/2611.22222",
        "sent_day": "monday",
    }
    old_article = Article(
        title="Previously emailed paper",
        url="https://arxiv.org/abs/2611.22222",
        source_name="arXiv",
        source_type=SourceType.RESEARCH_PAPER,
        category=ArticleCategory.CRYPTOGRAPHY,
        verified=True,
    )
    alternative = Article(
        title="Different new research paper",
        url="https://arxiv.org/abs/2611.33333",
        source_name="arXiv",
        source_type=SourceType.RESEARCH_PAPER,
        category=ArticleCategory.CRYPTOGRAPHY,
        verified=True,
    )

    monkeypatch.setattr(nodes, "get_last_sent_article", lambda: previous)
    monkeypatch.setattr(nodes, "analyze_articles", lambda articles: articles)

    result = nodes.analysis_node({
        "verified_articles": [old_article, alternative],
    })

    assert result["analyzed_articles"] == [alternative]
    assert result["repeat_filter_diagnostics"]["repeated_candidates_excluded"] == 1
    assert result["repeat_filter_diagnostics"]["previous_send_day"] == "monday"
