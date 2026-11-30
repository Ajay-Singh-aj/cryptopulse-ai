import json
import logging
from uuid import uuid4

from app.services.llm_service import get_llm
from app.prompts.research_prompts import RESEARCH_PROMPT
from app.utils.date_utils import get_current_date

from app.tools.tavily_tool import get_tavily_tool
from app.tools.arxiv_tool import search_arxiv
from app.tools.iacr_tool import search_iacr
from app.tools.certin_tool import search_certin
from app.tools.nist_tool import search_nist
from app.tools.rbi_tool import search_rbi

logger = logging.getLogger(__name__)

RESEARCH_TOPICS = [
    "Post-quantum cryptography and cryptographic research",
    "Zero-knowledge proofs, homomorphic encryption and multi-party computation",
    "UPI and digital payment security in India",
    "Fintech and banking security, financial API security and payment fraud",
    "RBI and NPCI regulatory and security developments",
    "Financial-sector cybersecurity and cryptographic vulnerabilities",
]

ARXIV_SEARCH_QUERIES = [
    'cat:cs.CR AND (all:cryptography OR all:cryptographic OR all:"post-quantum")',
    '(all:"zero-knowledge" OR all:"homomorphic encryption" OR all:"multi-party computation")',
    '(all:"financial cybersecurity" OR all:"fintech security" OR all:"payment security" OR all:"payment cryptography")',
]


def generate_research_queries() -> list[str]:
    """Generate focused web-search queries using the configured LLM."""

    prompt = RESEARCH_PROMPT.format(
        topic=", ".join(RESEARCH_TOPICS),
        current_date=get_current_date().isoformat(),
        max_queries=5,
    )

    response = get_llm().invoke(prompt)
    output = response.content

    if not isinstance(output, str):
        raise ValueError("Unexpected LLM response format.")

    fence = chr(96) * 3
    output = (
        output.strip()
        .removeprefix(fence + "json")
        .removesuffix(fence)
        .strip()
    )

    result = json.loads(output)
    queries = result.get("queries", [])

    if not isinstance(queries, list):
        raise ValueError("Research queries must be a list.")

    return [
        query.strip()
        for query in queries
        if isinstance(query, str) and query.strip()
    ][:5]


def _search_arxiv_papers() -> list[dict]:
    """Search several focused arXiv areas and deduplicate paper URLs."""

    papers_by_url: dict[str, dict] = {}
    failures = []

    for query in ARXIV_SEARCH_QUERIES:
        try:
            for paper in search_arxiv(query, max_results=20):
                url = str(paper.get("url") or "").strip()
                if url:
                    papers_by_url.setdefault(url, paper)
        except Exception as exc:
            failures.append(str(exc))
            logger.warning("arXiv query failed: %s", exc)

    if failures and not papers_by_url:
        raise RuntimeError("All arXiv searches failed.")

    return list(papers_by_url.values())


def _collect_source(
    name: str,
    search_function,
    results: list[dict],
    diagnostics: dict,
    errors: list[str],
) -> None:
    """Collect one source and record whether it was reachable and productive."""

    try:
        discovered = search_function() or []
        results.extend(discovered)
        diagnostics[name] = {
            "status": "results_found" if discovered else "no_results",
            "accessible": True,
            "result_count": len(discovered),
        }
        logger.info(
            "Research source %s: %s (%s results)",
            name,
            diagnostics[name]["status"],
            len(discovered),
        )
    except Exception as exc:
        diagnostics[name] = {
            "status": "error",
            "accessible": False,
            "result_count": 0,
        }
        errors.append(f"{name}: {exc}")
        logger.exception("Research source %s failed.", name)


def run_research() -> dict:
    """Collect web, research-paper and official-source results with diagnostics."""

    execution_id = str(uuid4())
    results: list[dict] = []
    errors: list[str] = []
    diagnostics: dict[str, dict] = {}

    try:
        queries = generate_research_queries()
    except Exception as exc:
        logger.exception("AI query generation failed.")
        errors.append(f"Query generation: {exc}")
        queries = [
            "New cryptography and post-quantum cryptography developments",
            "New fintech security and financial cybersecurity developments",
            "New UPI and digital payment security developments in India",
            "Recent zero-knowledge proof and privacy-enhancing cryptography research",
            "New cryptographic vulnerabilities and security advisories",
        ]

    try:
        tavily = get_tavily_tool()
        web_results = []
        web_errors = []

        for query in queries:
            try:
                response = tavily.invoke({"query": query})
                if isinstance(response, dict):
                    web_results.extend(response.get("results", []))
            except Exception as exc:
                web_errors.append(str(exc))
                errors.append(f"Web search ({query}): {exc}")
                logger.warning("Web search query failed: %s", exc)

        results.extend(web_results)
        diagnostics["web_search"] = {
            "status": "results_found" if web_results else "no_results",
            "accessible": not (web_errors and not web_results),
            "result_count": len(web_results),
        }
    except Exception as exc:
        diagnostics["web_search"] = {
            "status": "error",
            "accessible": False,
            "result_count": 0,
        }
        errors.append(f"Web search initialization: {exc}")
        logger.exception("Web search initialization failed.")

    sources = [
        ("arxiv", _search_arxiv_papers),
        ("iacr", lambda: search_iacr(max_results=30)),
        ("cert_in", lambda: search_certin(max_results=10)),
        ("nist", lambda: search_nist(max_results=10)),
        ("rbi_notifications", lambda: search_rbi(max_results=10)),
        (
            "rbi_press_releases",
            lambda: search_rbi(max_results=10, feed_type="press_releases"),
        ),
    ]

    for source_name, search_function in sources:
        _collect_source(
            source_name,
            search_function,
            results,
            diagnostics,
            errors,
        )

    return {
        "execution_id": execution_id,
        "total_results": len(results),
        "results": results,
        "errors": errors,
        "source_diagnostics": diagnostics,
    }
