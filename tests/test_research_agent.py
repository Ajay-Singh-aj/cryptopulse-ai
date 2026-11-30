from app.agents import research_agent


class MockTavily:
    """Mock web search tool for tests."""

    def invoke(self, input_data):
        return {
            "results": [
                {
                    "title": "Fintech Security Developments",
                    "url": "https://example.com/fintech-security",
                    "content": "A new financial cybersecurity update.",
                    "source": "Example Research",
                    "published_at": "2026-11-27T10:00:00+05:30",
                }
            ]
        }


def _mock_non_paper_sources(monkeypatch):
    monkeypatch.setattr(research_agent, "search_certin", lambda **kwargs: [])
    monkeypatch.setattr(research_agent, "search_nist", lambda **kwargs: [])
    monkeypatch.setattr(research_agent, "search_rbi", lambda **kwargs: [])


def test_run_research(monkeypatch):
    """Test collection and source diagnostics without external API calls."""

    monkeypatch.setattr(
        research_agent,
        "generate_research_queries",
        lambda: ["test fintech security query"],
    )
    monkeypatch.setattr(
        research_agent,
        "get_tavily_tool",
        lambda: MockTavily(),
    )

    arxiv_calls = []
    monkeypatch.setattr(
        research_agent,
        "search_arxiv",
        lambda query, **kwargs: arxiv_calls.append(query) or [],
    )
    monkeypatch.setattr(research_agent, "search_iacr", lambda **kwargs: [])
    _mock_non_paper_sources(monkeypatch)

    result = research_agent.run_research()

    assert result["execution_id"]
    assert result["total_results"] == 1
    assert len(result["results"]) == 1
    assert result["errors"] == []
    assert len(arxiv_calls) == len(research_agent.ARXIV_SEARCH_QUERIES)
    assert result["source_diagnostics"]["arxiv"]["accessible"] is True
    assert result["source_diagnostics"]["arxiv"]["status"] == "no_results"
    assert result["source_diagnostics"]["iacr"]["status"] == "no_results"


def test_run_research_records_unreachable_paper_source(monkeypatch):
    monkeypatch.setattr(
        research_agent,
        "generate_research_queries",
        lambda: ["test query"],
    )
    monkeypatch.setattr(
        research_agent,
        "get_tavily_tool",
        lambda: MockTavily(),
    )
    monkeypatch.setattr(research_agent, "search_arxiv", lambda *args, **kwargs: [])
    monkeypatch.setattr(
        research_agent,
        "search_iacr",
        lambda **kwargs: (_ for _ in ()).throw(RuntimeError("feed unavailable")),
    )
    _mock_non_paper_sources(monkeypatch)

    result = research_agent.run_research()

    assert result["source_diagnostics"]["iacr"]["accessible"] is False
    assert result["source_diagnostics"]["iacr"]["status"] == "error"
    assert any("iacr" in error for error in result["errors"])
