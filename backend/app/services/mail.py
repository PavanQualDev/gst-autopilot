from sqlalchemy.orm import Session

from app.models.identity import EmailOutbox


def queue_email(db: Session, *, to_email: str, subject: str, body_text: str) -> None:
    db.add(EmailOutbox(to_email=to_email, subject=subject, body_text=body_text, status="queued"))
