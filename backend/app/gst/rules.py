"""Load versioned GST rules. An empty table means the rule is not available."""

from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.rules import GstRuleSet


def active_rule(db: Session, code: str, on: date) -> GstRuleSet | None:
    statement = (
        select(GstRuleSet)
        .where(
            GstRuleSet.code == code,
            GstRuleSet.status == "active",
            GstRuleSet.effective_from <= on,
            (GstRuleSet.effective_to.is_(None)) | (GstRuleSet.effective_to >= on),
        )
        .order_by(GstRuleSet.effective_from.desc())
    )
    return db.scalars(statement).first()
