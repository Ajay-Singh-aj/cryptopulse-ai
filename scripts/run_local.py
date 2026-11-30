from app.config import get_settings
from app.config.logging_config import setup_logging, get_logger
from app.database import get_connection, create_tables
from app.graph.workflow import crypto_pulse_workflow
from app.services.render_service import render_newsletter_html
from app.services.delivery_service import deliver_newsletter


def main():
    setup_logging()
    logger = get_logger(__name__)
    settings = get_settings()

    logger.info("Starting CryptoPulse AI...")
    logger.info("Dry run mode: %s", settings.DRY_RUN)

    try:
        # The database is used for the recipient directory only.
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

        newsletter = result.get("newsletter")
        if not newsletter:
            logger.warning("No newsletter was generated.")
            return

        if newsletter.total_articles == 0:
            logger.warning(
                "No eligible, verified items were found in the reporting window. "
                "Delivery skipped."
            )
            return

        logger.info(
            "Newsletter generated with %s selected item(s).",
            newsletter.total_articles,
        )

        if settings.DRY_RUN:
            # Render for validation only; do not save newsletter HTML or research data.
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

    except Exception:
        logger.exception("CryptoPulse AI workflow failed.")
        raise


if __name__ == "__main__":
    main()
