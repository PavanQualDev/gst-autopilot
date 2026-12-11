import os
from pathlib import Path

from celery import Celery
from sqlalchemy import select

from app.core.config import get_settings
from app.core.database import SessionLocal
from app.models.identity import EmailOutbox

settings = get_settings()
celery_app = Celery("gst_autopilot", broker=settings.redis_url or "redis://localhost:6379/0")


def deliver_queued() -> int:
    """Send queued mail when SMTP is configured. Otherwise leave rows queued."""
    if not settings.smtp_host:
        return 0
    import smtplib
    from email.message import EmailMessage

    db = SessionLocal()
    sent = 0
    try:
        rows = db.scalars(select(EmailOutbox).where(EmailOutbox.status == "queued")).all()
        for row in rows:
            message = EmailMessage()
            message["From"] = settings.smtp_from
            message["To"] = row.to_email
            message["Subject"] = row.subject
            message.set_content(row.body_text)
            with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=20) as smtp:
                if settings.smtp_username:
                    smtp.starttls()
                    smtp.login(settings.smtp_username, settings.smtp_password or "")
                smtp.send_message(message)
            row.status = "sent"
            sent += 1
        db.commit()
    finally:
        db.close()
    return sent


@celery_app.task(name="mail.deliver_queued")
def deliver_queued_task() -> int:
    return deliver_queued()


if __name__ == "__main__":
    Path(settings.storage_local_path).mkdir(parents=True, exist_ok=True)
    os.environ.setdefault("APP_ENV", settings.app_env)
    raise SystemExit(deliver_queued())
