import uuid
from datetime import datetime

from sqlalchemy.orm import Session

from app.models.base import utcnow
from app.models.organisation import AuditLog


def record(
    db: Session,
    *,
    action: str,
    entity_type: str,
    tenant_id: uuid.UUID | None = None,
    actor_user_id: uuid.UUID | None = None,
    entity_id: str | None = None,
    details: dict | None = None,
    ip_address: str | None = None,
    at: datetime | None = None,
) -> None:
    db.add(
        AuditLog(
            tenant_id=tenant_id,
            actor_user_id=actor_user_id,
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            details=details or {},
            ip_address=ip_address,
            created_at=at or utcnow(),
        )
    )
