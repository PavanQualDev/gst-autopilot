from datetime import date
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import require
from app.core.database import get_db
from app.gst.gstin import parse_gstin
from app.gst.permissions import Permission
from app.gst.states import STATES
from app.models.organisation import AuditLog
from app.product import MODULES
from app.schemas import AuditPage, DashboardOut, GstinCheck, GstinCheckResult, ModuleOut, StateOut
from app.services.access import Access, visible_company_tenant_ids
from app.services.dashboard import summary

router = APIRouter(tags=["reference"])


@router.get("/reference/states", response_model=list[StateOut])
def states():
    return [{"code": code, "name": name} for code, name in STATES.items()]


@router.post("/reference/gstin/validate", response_model=GstinCheckResult)
def validate_gstin(payload: GstinCheck):
    parsed = parse_gstin(payload.gstin)
    if parsed.ok:
        message = "Format and checksum are valid. This does not confirm the GSTIN is active."
    else:
        message = " ".join(parsed.problems)
    return {
        "gstin": parsed.gstin,
        "format_valid": parsed.format_valid,
        "checksum_valid": parsed.checksum_valid,
        "state_code": parsed.state_code,
        "state_name": parsed.state_name,
        "pan": parsed.pan,
        "registration_active": None,
        "problems": parsed.problems,
        "message": message,
    }


@router.get("/meta/modules", response_model=list[ModuleOut])
def modules():
    return MODULES


@router.get("/dashboard/summary", response_model=DashboardOut)
def dashboard(
    financial_year: str | None = None,
    company_id: UUID | None = None,
    period_from: date | None = None,
    period_to: date | None = None,
    access: Access = Depends(require(Permission.DASHBOARD_READ)),
    db: Session = Depends(get_db),
):
    return summary(
        db,
        access,
        financial_year=financial_year,
        company_id=company_id,
        period_from=period_from,
        period_to=period_to,
    )


@router.get("/audit-logs", response_model=AuditPage)
def audit_logs(
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    access: Access = Depends(require(Permission.AUDIT_READ)),
    db: Session = Depends(get_db),
):
    statement = select(AuditLog)
    if access.via != "platform":
        scope = visible_company_tenant_ids(db, access)
        ids = list(scope or [])
        if access.tenant.kind != "company":
            ids.append(access.tenant.id)
        statement = statement.where(AuditLog.tenant_id.in_(ids or [UUID(int=0)]))
    total = db.scalar(select(func.count()).select_from(statement.subquery())) or 0
    rows = db.scalars(statement.order_by(AuditLog.created_at.desc()).limit(limit).offset(offset)).all()
    return {
        "items": [
            {
                "id": row.id,
                "tenant_id": row.tenant_id,
                "actor_user_id": row.actor_user_id,
                "action": row.action,
                "entity_type": row.entity_type,
                "entity_id": row.entity_id,
                "details": row.details,
                "ip_address": row.ip_address,
                "created_at": row.created_at,
            }
            for row in rows
        ],
        "total": total,
        "limit": limit,
        "offset": offset,
    }
