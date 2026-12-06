import logging

from app.agents.research_agent import run_research
from app.agents.relevance_agent import filter_relevant_articles
from app.agents.verification_agent import verify_articles
from app.agents.analysis_agent import analyze_articles
from app.agents.newsletter_agent import generate_newsletter
from app.database.repository import get_last_sent_article

from app.schemas.article import Article, ArticleCategory, SourceType
from app.services.article_memory_service import exclude_previously_sent_article
from app.services.freshness_service import (
    filter_articles_to_window,
    get_previous_week_window,
)

logger = logging.getLogger(__name__)


def _normalize_article(raw: dict) -> Article | None:
    """Convert source results into our standard Article schema."""

    title = raw.get("title")
    url = raw.get("url")

    if not title or not url:
        return None

    text = " ".join([
        str(title),
        str(raw.get("description") or raw.get("content") or ""),
    ]).lower()

    fintech_security_terms = [
        "fintech security",
        "financial cybersecurity",
        "banking security",
        "mobile banking security",
        "financial api security",
        "payment gateway security",
        "open banking security",
        "financial data security",
    ]

    if any(term in text for term in fintech_security_terms):
        category = ArticleCategory.FINTECH_SECURITY
    elif any(term in text for term in [
        "upi", "payment security", "payment tokenization",
        "transaction security", "payment authentication",
    ]):
        category = ArticleCategory.PAYMENT_SECURITY
    elif any(term in text for term in [
        "rbi", "npci", "fintech", "digital payment", "regulation",
    ]):
        category = ArticleCategory.FINTECH_REGULATION
    elif any(term in text for term in [
        "vulnerability", "cybersecurity", "security advisory",
        "data breach", "cyber resilience",
    ]):
        category = ArticleCategory.CYBERSECURITY
    else:
        category = ArticleCategory.CRYPTOGRAPHY

    source_name = raw.get("source_name") or raw.get("source") or "Web"
    source_type_value = raw.get("source_type")

    if source_type_value not in [item.value for item in SourceType]:
        source_lower = str(source_name).lower()
        if "arxiv" in source_lower or "iacr" in source_lower:
            source_type_value = SourceType.RESEARCH_PAPER.value
        elif "cert-in" in source_lower:
            source_type_value = SourceType.SECURITY_ADVISORY.value
        elif source_lower in [
            "nist", "npci", "reserve bank of india",
        ]:
            source_type_value = SourceType.OFFICIAL_ANNOUNCEMENT.value
        else:
            source_type_value = SourceType.WEB.value

    publication_value = (
        raw.get("published_at")
        or raw.get("published_date")
        or raw.get("date")
    )

    try:
        return Article(
            title=str(title),
            url=url,
            source_name=str(source_name),
            source_type=source_type_value,
            category=category,
            description=raw.get("description") or raw.get("content"),
            authors=raw.get("authors") or [],
            published_at=publication_value,
            keywords=raw.get("keywords") or [],
            metadata=raw,
        )
    except Exception:
        logger.warning("Discarding malformed research result: %s", title)
        return None


def research_node(state: dict) -> dict:
    """Collect, normalize and strictly filter results to the last full week."""

    result = run_research()
    articles = [
        article
        for raw in result["results"]
        if (article := _normalize_article(raw)) is not None
    ]

    start, end = get_previous_week_window()
    eligible, excluded = filter_articles_to_window(articles, start, end)
    missing_dates = sum(article.published_at is None for article in articles)

    source_diagnostics = result.get("source_diagnostics", {})
    weekly_filter_diagnostics = {
        "window_start": start.isoformat(),
        "window_end_exclusive": end.isoformat(),
        "normalized_results": len(articles),
        "eligible_results": len(eligible),
        "excluded_results": excluded,
        "missing_publication_dates": missing_dates,
    }

    logger.info(
        "Weekly publication filter: %s eligible, %s excluded; window %s to %s",
        len(eligible),
        excluded,
        start.isoformat(),
        end.isoformat(),
    )

    return {
        "execution_id": result["execution_id"],
        "articles": eligible,
        "research_errors": result["errors"],
        "source_diagnostics": source_diagnostics,
        "weekly_filter_diagnostics": weekly_filter_diagnostics,
    }


def relevance_node(state: dict) -> dict:
    """Filter articles by relevance."""
    articles = filter_relevant_articles(state.get("articles", []))
    return {"relevant_articles": articles}


def verification_node(state: dict) -> dict:
    """Verify original URLs and report research-paper accessibility."""

    candidates = state.get("relevant_articles", [])
    articles = verify_articles(candidates)

    diagnostics = {}
    for label, predicate in [
        ("research_papers", lambda item: str(item.source_type) == "research_paper"),
        ("other_items", lambda item: str(item.source_type) != "research_paper"),
    ]:
        subset = [item for item in articles if predicate(item)]
        diagnostics[label] = {
            "checked": len(subset),
            "verified": sum(item.verified for item in subset),
            "inaccessible_or_unverified": sum(not item.verified for item in subset),
        }

    logger.info("Original-source verification diagnostics: %s", diagnostics)
    return {
        "verified_articles": articles,
        "verification_diagnostics": diagnostics,
    }


def analysis_node(state: dict) -> dict:
    """Exclude the previous issue's article, then analyze alternatives."""

    articles = [
        article
        for article in state.get("verified_articles", [])
        if article.verified
    ]

    previous_article = get_last_sent_article()
    remaining, repeat_count = exclude_previously_sent_article(
        articles,
        previous_article,
    )

    if previous_article:
        logger.info(
            "Repeat filter excluded %s previously sent candidate(s); "
            "previous send day: %s",
            repeat_count,
            previous_article.get("sent_day"),
        )

    analyzed = analyze_articles(remaining)
    return {
        "analyzed_articles": analyzed,
        "repeat_filter_diagnostics": {
            "previous_send_found": previous_article is not None,
            "previous_send_day": (
                previous_article.get("sent_day")
                if previous_article else None
            ),
            "repeated_candidates_excluded": repeat_count,
            "remaining_candidates": len(remaining),
        },
    }


def newsletter_node(state: dict) -> dict:
    """Generate the final newsletter draft."""
    newsletter = generate_newsletter(
        state.get("analyzed_articles", [])
    )
    return {"newsletter": newsletter}
