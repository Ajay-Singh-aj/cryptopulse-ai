import json
import logging

from app.config import get_settings
from app.schemas.article import Article, ArticleCategory
from app.services.llm_service import get_llm
from app.services.scoring_service import score_articles
from app.prompts.relevance_prompts import RELEVANCE_PROMPT

logger = logging.getLogger(__name__)

MAX_AI_EVALUATIONS = 20


def _is_research_paper(article: Article) -> bool:
    return str(article.source_type) == "research_paper"


def evaluate_relevance(article: Article) -> Article:
    """Evaluate the candidate's relevance using the LLM."""

    prompt = RELEVANCE_PROMPT.format(
        title=article.title[:300],
        description=(article.description or "")[:1200],
        source=article.source_name[:150],
    )

    response = get_llm().invoke(
        prompt,
        config={"max_tokens": 300},
    )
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

    score = max(0, min(100, int(result["relevance_score"])))
    category = ArticleCategory(result["category"])

    return article.model_copy(
        update={
            "relevance_score": score,
            "category": category,
            "metadata": {
                **article.metadata,
                "relevance_reason": result.get("reason", ""),
            },
        }
    )


def filter_relevant_articles(
    articles: list[Article],
) -> list[Article]:
    """
    Score, evaluate and filter candidates by minimum relevance.

    Research papers bypass the inexpensive keyword-only gate so a relevant
    paper with unusual terminology can still receive an LLM assessment.
    The LLM, not the source label, makes the final relevance decision.
    """

    settings = get_settings()
    scored = score_articles(articles)

    papers = [
        item for item in scored
        if _is_research_paper(item)
    ]
    other_candidates = [
        item for item in scored
        if not _is_research_paper(item)
        and item.relevance_score >= settings.MIN_RELEVANCE_SCORE
    ]

    # Reserve the review budget for research papers first, then other items.
    candidates = sorted(
        papers,
        key=lambda item: item.relevance_score,
        reverse=True,
    ) + other_candidates

    evaluated_articles = []

    for index, article in enumerate(candidates):
        if index >= MAX_AI_EVALUATIONS:
            # Candidates beyond the LLM budget need to pass the deterministic
            # threshold; do not publish an unreviewed low-keyword-score paper.
            if article.relevance_score >= settings.MIN_RELEVANCE_SCORE:
                evaluated_articles.append(article)
            continue

        try:
            evaluated = evaluate_relevance(article)
            if evaluated.relevance_score >= settings.MIN_RELEVANCE_SCORE:
                evaluated_articles.append(evaluated)
        except Exception as exc:
            logger.warning(
                "AI relevance evaluation failed for %s: %s",
                article.title,
                exc,
            )
            # Fail closed for low-keyword-score papers; retain only candidates
            # that independently met the deterministic threshold.
            if article.relevance_score >= settings.MIN_RELEVANCE_SCORE:
                evaluated_articles.append(article)

    return sorted(
        evaluated_articles,
        key=lambda item: (
            _is_research_paper(item),
            item.relevance_score,
        ),
        reverse=True,
    )
