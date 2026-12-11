import uuid
from datetime import date

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.gst.states import state_name
from app.models.organisation import AuditLog, Company, FinancialYear, GstRegistration
from app.services.access import Access, visible_company_tenant_ids
from app.services.organisation import get_company_or_404

UNAVAILABLE = {
    "sales_invoices": {
        "available": False,
        "phase": 2,
        "reason": "Sales invoice totals are calculated after invoice processing is enabled.",
    },
    "purchase_invoices": {
        "available": False,
        "phase": 2,
        "reason": "Purchase invoice totals are calculated after invoice processing is enabled.",
    },
    "output_tax": {
        "available": False,
        "phase": 4,
        "reason": "Output tax is prepared from verified rules and source invoices, not estimated here.",
    },
    "eligible_itc": {
        "available": False,
        "phase": 4,
        "reason": "Eligible ITC is not inferred from invoice counts or GSTR-2B presence.",
    },
    "reconciliation": {
        "available": False,
        "phase": 3,
        "reason": "Purchase reconciliation against GSTR-2B is not available yet.",
    },
    "returns": {
        "available": False,
        "phase": 4,
        "reason": "Return preparation and filing status are not available yet.",
    },
    "deadlines": {
        "available": False,
        "phase": 6,
        "reason": "Filing deadlines come from the versioned due-date calendar, which has no verified dates yet.",
    },
    "einvoice": {
        "available": False,
        "phase": 5,
        "reason": "E-invoice status requires an authorised IRP integration. None is connected.",
    },
}


def summary(
    db: Session,
    access: Access,
    *,
    financial_year: str | None,
    company_id: uuid.UUID | None,
    period_from: date | None,
    period_to: date | None,
) -> dict:
    scope = visible_company_tenant_ids(db, access)
    if company_id is not None:
        company = get_company_or_404(db, access, company_id)
        scope = [company.tenant_id]
    if financial_year:
        year_statement = select(FinancialYear).where(FinancialYear.label == financial_year)
        if scope is not None:
            year_statement = year_statement.where(FinancialYear.tenant_id.in_(scope or [uuid.UUID(int=0)]))
        matched = db.scalar(year_statement)
        if matched is None:
            raise AppError("not_found", "That financial year is not in this workspace.", 404)

    company_statement = select(func.count()).select_from(Company).where(Company.deleted_at.is_(None))
    gst_statement = select(func.count()).select_from(GstRegistration).where(GstRegistration.deleted_at.is_(None))
    unverified_statement = select(func.count()).select_from(GstRegistration).where(
        GstRegistration.deleted_at.is_(None),
        GstRegistration.verification_status == "unverified",
    )
    if scope is not None:
        ids = scope or [uuid.UUID(int=0)]
        company_statement = company_statement.where(Company.tenant_id.in_(ids))
        gst_statement = gst_statement.where(GstRegistration.tenant_id.in_(ids))
        unverified_statement = unverified_statement.where(GstRegistration.tenant_id.in_(ids))

    by_state_statement = (
        select(GstRegistration.state_code, func.count())
        .where(GstRegistration.deleted_at.is_(None))
        .group_by(GstRegistration.state_code)
        .order_by(GstRegistration.state_code.asc())
    )
    if scope is not None:
        by_state_statement = by_state_statement.where(GstRegistration.tenant_id.in_(scope or [uuid.UUID(int=0)]))
    by_state = [
        {"state_code": code, "state_name": state_name(code) or code, "count": count}
        for code, count in db.execute(by_state_statement).all()
    ]

    if access.via == "platform" and company_id is None:
        activity_statement = select(AuditLog).order_by(AuditLog.created_at.desc()).limit(8)
    else:
        activity_ids = list(scope or [])
        if company_id is None and access.tenant.kind == "ca_firm":
            activity_ids.append(access.tenant.id)
        activity_statement = (
            select(AuditLog)
            .where(AuditLog.tenant_id.in_(activity_ids or [uuid.UUID(int=0)]))
            .order_by(AuditLog.created_at.desc())
            .limit(8)
        )
    activity = [
        {
            "id": row.id,
            "action": row.action,
            "entity_type": row.entity_type,
            "entity_id": row.entity_id,
            "created_at": row.created_at,
        }
        for row in db.scalars(activity_statement).all()
    ]

    return {
        "context": access.tenant.kind,
        "active_tenant_name": access.tenant.name,
        "company_count": db.scalar(company_statement) or 0,
        "gst_registration_count": db.scalar(gst_statement) or 0,
        "unverified_gstin_count": db.scalar(unverified_statement) or 0,
        "financial_year": financial_year,
        "period_from": period_from,
        "period_to": period_to,
        "registrations_by_state": by_state,
        "metrics": UNAVAILABLE,
        "recent_activity": activity,
    }
