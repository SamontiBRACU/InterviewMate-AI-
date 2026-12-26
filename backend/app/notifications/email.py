import logging
import smtplib
from email.message import EmailMessage
from email.utils import parseaddr

import httpx

from app.core.config import get_settings
from app.worker.celery_app import celery

log = logging.getLogger(__name__)


@celery.task(
    name="email.send",
    ignore_result=True,
    autoretry_for=(OSError, smtplib.SMTPException, httpx.HTTPError),
    retry_backoff=True,
    max_retries=4,
)
def send_email(to: str, subject: str, body: str) -> None:
    settings = get_settings()
    if settings.email_provider == "brevo":
        return send_with_brevo(to, subject, body)
    message = EmailMessage()
    message["From"], message["To"], message["Subject"] = settings.mail_from, to, subject
    message.set_content(body)
    with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=10) as smtp:
        if settings.smtp_starttls:
            smtp.starttls()
        if settings.smtp_user:
            smtp.login(settings.smtp_user, settings.smtp_password)
        smtp.send_message(message)


def send_with_brevo(to: str, subject: str, body: str, transport: httpx.BaseTransport | None = None) -> None:
    settings = get_settings()
    name, address = parseaddr(settings.mail_from)
    with httpx.Client(timeout=15, transport=transport) as client:
        client.post(
            "https://api.brevo.com/v3/smtp/email", headers={"api-key": settings.brevo_api_key},
            json={"sender": {"name": name or address, "email": address}, "to": [{"email": to}],
                  "subject": subject, "textContent": body},
        ).raise_for_status()


def queue_email(to: str, subject: str, body: str) -> None:
    """A broken queue must not fail the request or reveal whether the account exists."""
    try:
        send_email.apply_async(args=(to, subject, body), retry=False)
    except Exception:
        log.exception("Could not queue email")
