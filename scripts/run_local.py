from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from app.config import get_settings
from app.config.logging_config import setup_logging, get_logger
from app.database import (
    claim_newsletter_issue,
    create_tables,
    finalize_newsletter_issue,
    get_connection,
    release_newsletter_issue,
)
from app.graph.workflow import crypto_pulse_workflow
from app.services.render_service import render_newsletter_html
from app.services.delivery_service import deliver_newsletter


def _first_newsletter_article(newsletter):
    for section in newsletter.sections:
        if section.articles:
            return section.articles[0]
    return None


def _resolve_scheduled_issue(local_now, scheduled_day, dry_run):
    """
    Resolve the intended issue day from the workflow's cron event.

    GitHub can start scheduled jobs after midnight in Asia/Kolkata. In live
    mode, trust the cron expression's day rather than the runner's current
    weekday. Allow a one-calendar-day delay, but reject older events rather
    than accidentally assigning a stale event to a newer issue slot.
    """

    if dry_run:
        return local_now.strftime("%A").lower(), local_now.date()

    scheduled_day = (scheduled_day or "").strip().lower()
    weekday_numbers = {"monday": 0, "wednesday": 2}
    if scheduled_day not in weekday_numbers:
        raise RuntimeError(
            "Live newsletter runs require NEWSLETTER_SCHEDULE_DAY from the "
            "GitHub schedule event."
        )

    days_late = (local_now.weekday() - weekday_numbers[scheduled_day]) % 7
    if days_late > 1:
        raise RuntimeError(
            f"The {scheduled_day} newsletter event arrived {days_late} "
            "calendar days late. Refusing to send it as a newer issue."
        )

    issue_date = local_now.date() - timedelta(days=days_late)
    return scheduled_day, issue_date


def main():
    setup_logging()
    logger = get_logger(__name__)
    settings = get_settings()

    local_now = datetime.now(ZoneInfo(settings.TIMEZONE))
    actual_day = local_now.strftime("%A").lower()
    send_day, issue_date = _resolve_scheduled_issue(
        local_now,
        settings.NEWSLETTER_SCHEDULE_DAY,
        settings.DRY_RUN,
    )

    logger.info("Starting CryptoPulse AI...")
    logger.info("Dry run mode: %s", settings.DRY_RUN)
    logger.info("Actual local weekday: %s", actual_day)
    logger.info("Scheduled newsletter day: %s", send_day)
    logger.info("Scheduled newsletter issue date: %s", issue_date.isoformat())

    try:
        # The database stores the subscriber directory, the latest article
        # reference, and a minimal issue claim to prevent duplicate sends.
        # It does not store newsletter HTML or recipient delivery history.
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

        # Use the original scheduled slot in the newsletter metadata even if
        # GitHub starts the job on the following local calendar day.
        newsletter.issue_date = issue_date
        newsletter.issue_id = f"cryptopulse-{issue_date.isoformat()}-{send_day}"

        logger.info(
            "Newsletter generated with %s selected item(s).",
            newsletter.total_articles,
        )

        if settings.DRY_RUN:
            # Render for validation only; do not claim a live issue or send.
            render_newsletter_html(newsletter)
            logger.info(
                "Dry run completed. No email sent and no newsletter content stored."
            )
            return

        # Claim only after content generation. The unique issue date prevents
        # a delayed duplicate trigger or a retry from sending the same issue
        # twice. A claim is retained after any accepted SMTP submission.
        if not claim_newsletter_issue(issue_date, send_day):
            logger.warning(
                "Issue %s (%s) was already claimed or sent. "
                "Skipping to prevent duplicate delivery.",
                issue_date.isoformat(),
                send_day,
            )
            return

        delivery_result = deliver_newsletter(newsletter)
        logger.info("Delivery completed.")
        logger.info("Total recipients: %s", delivery_result["total"])
        logger.info("Successfully sent: %s", delivery_result["sent"])
        logger.info("Failed: %s", delivery_result["failed"])

        if delivery_result["sent"] > 0:
            article = _first_newsletter_article(newsletter)
            # Finalize the issue and replace the single article reference in
            # one transaction, after at least one SMTP submission succeeds.
            finalize_newsletter_issue(
                issue_date=issue_date,
                send_day=send_day,
                sent_count=delivery_result["sent"],
                failed_count=delivery_result["failed"],
                article=article,
            )
            logger.info(
                "Issue %s finalized; status is %s.",
                issue_date.isoformat(),
                "partial" if delivery_result["failed"] else "sent",
            )
        else:
            # No email was accepted by SMTP, so a future retry can safely
            # attempt this issue again.
            release_newsletter_issue(issue_date)
            logger.warning(
                "No recipient send succeeded; released the issue claim and "
                "left the previous-article reference unchanged."
            )

    except Exception:
        logger.exception("CryptoPulse AI workflow failed.")
        raise


if __name__ == "__main__":
    main()
