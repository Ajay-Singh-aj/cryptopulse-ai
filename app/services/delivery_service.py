import logging

from app.database.repository import get_active_subscribers
from app.services.email_service import send_email
from app.services.render_service import render_newsletter_html
from app.schemas.newsletter import Newsletter

logger = logging.getLogger(__name__)


def deliver_newsletter(newsletter: Newsletter) -> dict:
    """
    Deliver a transient newsletter without persisting its content or history.

    Subscriber addresses remain in the subscriber directory. The generated
    newsletter HTML, article data and per-recipient delivery records are not
    written to the application database.
    """

    subscribers = get_active_subscribers()

    if not subscribers:
        logger.warning("No active subscribers found.")
        return {"total": 0, "sent": 0, "failed": 0}

    html_content = render_newsletter_html(newsletter)
    sent = 0
    failed = 0

    for subscriber in subscribers:
        email = subscriber["email"]
        try:
            send_email(
                subject=newsletter.title,
                html_content=html_content,
                recipients=[email],
                text_content=(
                    f"{newsletter.title}\n\n"
                    f"{newsletter.introduction or ''}"
                ),
            )
            sent += 1
            logger.info("Newsletter accepted for recipient delivery.")
        except Exception:
            failed += 1
            logger.exception("Newsletter delivery failed for one recipient.")

    return {
        "total": len(subscribers),
        "sent": sent,
        "failed": failed,
    }
