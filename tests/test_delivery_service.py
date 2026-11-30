from unittest.mock import Mock

from app.schemas.newsletter import Newsletter
from app.services import delivery_service


def test_deliver_newsletter_does_not_persist_content_or_delivery_history(monkeypatch):
    """Send emails while avoiding newsletter/HTML and delivery-history writes."""

    newsletter = Newsletter(
        issue_id="test-issue-001",
        title="CryptoPulse AI - Test Newsletter",
        introduction="Test newsletter introduction.",
    )

    subscribers = [
        {"id": 1, "email": "alice@example.com"},
        {"id": 2, "email": "bob@example.com"},
    ]

    monkeypatch.setattr(
        delivery_service,
        "get_active_subscribers",
        lambda: subscribers,
    )
    monkeypatch.setattr(
        delivery_service,
        "render_newsletter_html",
        lambda newsletter: "<h1>Test newsletter content</h1>",
    )

    email_mock = Mock()
    monkeypatch.setattr(delivery_service, "send_email", email_mock)

    result = delivery_service.deliver_newsletter(newsletter)

    assert result == {"total": 2, "sent": 2, "failed": 0}
    assert email_mock.call_count == 2
    assert [
        call.kwargs["recipients"]
        for call in email_mock.call_args_list
    ] == [
        ["alice@example.com"],
        ["bob@example.com"],
    ]
    assert not hasattr(delivery_service, "save_newsletter")
    assert not hasattr(delivery_service, "record_delivery")


def test_delivery_continues_after_email_failure(monkeypatch):
    """Ensure one failed email doesn't stop other deliveries."""

    newsletter = Newsletter(
        issue_id="test-issue-002",
        title="CryptoPulse AI - Failure Test",
    )

    subscribers = [
        {"id": 1, "email": "alice@example.com"},
        {"id": 2, "email": "bob@example.com"},
    ]

    monkeypatch.setattr(
        delivery_service,
        "get_active_subscribers",
        lambda: subscribers,
    )
    monkeypatch.setattr(
        delivery_service,
        "render_newsletter_html",
        lambda newsletter: "<h1>Test</h1>",
    )

    def mock_send_email(**kwargs):
        if kwargs["recipients"] == ["alice@example.com"]:
            raise RuntimeError("Simulated email failure")

    monkeypatch.setattr(delivery_service, "send_email", mock_send_email)

    result = delivery_service.deliver_newsletter(newsletter)

    assert result == {"total": 2, "sent": 1, "failed": 1}
