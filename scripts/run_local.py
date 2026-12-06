from datetime import datetime
from zoneinfo import ZoneInfo

from app.config import get_settings
from app.config.logging_config import setup_logging, get_logger
from app.database import (
    create_tables,
    get_connection,
    save_last_sent_article,
)
from app.graph.workflow import crypto_pulse_workflow
from app.services.render_service import render_newsletter_html
from app.services.delivery_service import deliver_newsletter


def _first_newsletter_article(newsletter):
    for section in newsletter.sections:
        if section.articles:
            return section.articles[0]
    return None


def main():
    setup_logging()
    logger = get_logger(__name__)
    settings = get_settings()

    local_now = datetime.now(ZoneInfo(settings.TIMEZONE))
    send_day = local_now.strftime("%A").lower()

    logger.info("Starting CryptoPulse AI...")
    logger.info("Dry run mode: %s", settings.DRY_RUN)
    logger.info("Scheduled newsletter day: %s", send_day)

    if not settings.DRY_RUN and send_day not in {"monday", "wednesday"}:
        raise RuntimeError(
            "Live newsletter delivery is restricted to Monday and Wednesday."
        )

    try:
        # The database stores the subscriber directory and one latest-article
        # reference used only to avoid repeating Monday/Wednesday content.
        with get_connection() as connection:
            create_tables(connection)

        result = crypto_pulse_workflow.invoke({})

        logger.info(
            "Research source diagnostics: %s",
            result.get("source_diagnostics", {}),
        )
        logger.info(
            "Weekly filter diagnostics: %s",
            result.get("weekly_filter_diagnostics", {}),
        )
        logger.info(
            "Verification diagnostics: %s",
            result.get("verification_diagnostics", {}),
        )
        logger.info(
            "Previous-send repeat-filter diagnostics: %s",
            result.get("repeat_filter_diagnostics", {}),
        )

        newsletter = result.get("newsletter")
        if not newsletter:
            logger.warning("No newsletter was generated.")
            return

        if newsletter.total_articles == 0:
            logger.warning(
                "No eligible, verified, non-repeated items were found in the "
                "reporting window. Delivery skipped."
            )
            return

        logger.info(
            "Newsletter generated with %s selected item(s).",
            newsletter.total_articles,
        )

        if settings.DRY_RUN:
            # Render for validation only; do not save newsletter HTML or article data.
            render_newsletter_html(newsletter)
            logger.info(
                "Dry run completed. No email sent and no newsletter content stored."
            )
            return

        delivery_result = deliver_newsletter(newsletter)
        logger.info("Delivery completed.")
        logger.info("Total recipients: %s", delivery_result["total"])
        logger.info("Successfully sent: %s", delivery_result["sent"])
        logger.info("Failed: %s", delivery_result["failed"])

        # Update the single retained article reference only after at least one
        # recipient's SMTP submission succeeds. A failed send leaves the
        # previous reference unchanged so the item can be considered next run.
        if delivery_result["sent"] > 0:
            article = _first_newsletter_article(newsletter)
            if article is not None:
                save_last_sent_article(article, send_day)
                logger.info(
                    "Replaced the previous send reference with this %s issue's "
                    "article; only title and URL are retained.",
                    send_day,
                )
        else:
            logger.warning(
                "No recipient send succeeded; the previous-article reference "
                "was left unchanged."
            )

    except Exception:
        logger.exception("CryptoPulse AI workflow failed.")
        raise


if __name__ == "__main__":
    main()
