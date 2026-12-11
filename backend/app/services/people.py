import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.core.security import hash_password, new_token
from app.gst.permissions import (
    COMPANY_INVITE_ROLES,
    FIRM_ASSIGNABLE,
    FIRM_INVITE_ROLES,
    ROLE_RANK,
    Role,
)
from app.models.identity import Membership, User
from app.models.organisation import Company, Engagement, EngagementAssignment
from app.services.access import Access
from app.services.audit import record
from app.services.auth_service import issue_invite
from app.services.mail import queue_email
from app.services.organisation import get_company_or_404


def list_users(db: Session, access: Access) -> list[dict]:
    rows = db.execute(
        select(Membership, User)
        .join(User, User.id == Membership.user_id)
        .where(Membership.tenant_id == access.tenant.id)
        .order_by(User.full_name.asc())
    ).all()
    return [
        {
            "membership_id": membership.id,
            "user_id": user.id,
            "email": user.email,
            "full_name": user.full_name,
            "role": membership.role,
            "status": membership.status,
        }
        for membership, user in rows
    ]


def _role(value: str) -> Role:
    try:
        return Role(value)
    except ValueError as exc:
        raise AppError("validation_error", "That role is not recognised.", 422) from exc


def invite_user(db: Session, access: Access, payload, ip: str | None) -> dict:
    role = _role(payload.role)
    allowed = FIRM_INVITE_ROLES if access.tenant.kind == "ca_firm" else COMPANY_INVITE_ROLES
    if access.tenant.kind == "platform":
        raise AppError("forbidden", "Invite people into a firm or company workspace.", 403)
    if role not in allowed:
        raise AppError("forbidden", "That role is not available in this workspace.", 403)
    if ROLE_RANK[role] > ROLE_RANK[access.role]:
        raise AppError("forbidden", "You cannot assign a role above your own.", 403)

    email = payload.email.lower()
    user = db.scalar(select(User).where(User.email == email))
    created = False
    raw_invite = None
    if user is None:
        user = User(
            email=email,
            full_name=payload.full_name.strip(),
            password_hash=hash_password(new_token()),
            is_active=True,
        )
        db.add(user)
        db.flush()
        created = True
        raw_invite = issue_invite(db, user.id)
        queue_email(
            db,
            to_email=user.email,
            subject="You have been invited to GST Autopilot",
            body_text=f"Invite token: {raw_invite}\n",
        )
    existing = db.scalar(
        select(Membership).where(Membership.user_id == user.id, Membership.tenant_id == access.tenant.id)
    )
    if existing is not None and existing.status != "revoked":
        raise AppError("conflict", "This person is already in the workspace.", 409)
    if existing is not None:
        existing.role = role.value
        existing.status = "active" if user.email_verified_at else "invited"
        membership = existing
    else:
        membership = Membership(
            user_id=user.id,
            tenant_id=access.tenant.id,
            role=role.value,
            status="active" if user.email_verified_at else "invited",
        )
        db.add(membership)
        db.flush()
    record(
        db,
        action="user.invited",
        entity_type="membership",
        tenant_id=access.tenant.id,
        actor_user_id=access.user.id,
        entity_id=str(membership.id),
        details={"email": email, "role": role.value, "created": created},
        ip_address=ip,
    )
    db.commit()
    from app.core.config import get_settings

    body = {
        "membership_id": membership.id,
        "user_id": user.id,
        "email": user.email,
        "full_name": user.full_name,
        "role": membership.role,
        "status": membership.status,
    }
    if raw_invite and get_settings().dev_tokens_enabled:
        body["dev_token"] = raw_invite
    return body


def update_membership(db: Session, access: Access, membership_id: uuid.UUID, payload, ip: str | None) -> dict:
    membership = db.get(Membership, membership_id)
    if membership is None or membership.tenant_id != access.tenant.id:
        raise AppError("not_found", "Membership not found.", 404)
    if payload.role is not None:
        role = _role(payload.role)
        allowed = FIRM_INVITE_ROLES if access.tenant.kind == "ca_firm" else COMPANY_INVITE_ROLES
        if role not in allowed or ROLE_RANK[role] > ROLE_RANK[access.role]:
            raise AppError("forbidden", "That role change is not allowed.", 403)
        _guard_last_admin(db, membership, role.value if payload.status != "revoked" else None)
        membership.role = role.value
    if payload.status is not None:
        if payload.status not in {"active", "revoked"}:
            raise AppError("validation_error", "Status must be active or revoked.", 422)
        if payload.status == "revoked":
            _guard_last_admin(db, membership, None)
        membership.status = payload.status
    record(
        db,
        action="membership.updated",
        entity_type="membership",
        tenant_id=access.tenant.id,
        actor_user_id=access.user.id,
        entity_id=str(membership.id),
        details={"role": membership.role, "status": membership.status},
        ip_address=ip,
    )
    db.commit()
    user = db.get(User, membership.user_id)
    return {
        "membership_id": membership.id,
        "user_id": membership.user_id,
        "email": user.email if user else "",
        "full_name": user.full_name if user else "",
        "role": membership.role,
        "status": membership.status,
    }


def list_assignments(db: Session, access: Access, company_id: uuid.UUID) -> list[dict]:
    company = get_company_or_404(db, access, company_id)
    engagement = _engagement_for_actor(db, access, company)
    if engagement is None:
        return []
    rows = db.execute(
        select(EngagementAssignment, User)
        .join(User, User.id == EngagementAssignment.user_id)
        .where(
            EngagementAssignment.engagement_id == engagement.id,
            EngagementAssignment.status == "active",
        )
    ).all()
    return [
        {
            "id": assignment.id,
            "user_id": user.id,
            "email": user.email,
            "full_name": user.full_name,
            "role": assignment.role,
        }
        for assignment, user in rows
    ]


def create_assignment(db: Session, access: Access, company_id: uuid.UUID, payload, ip: str | None) -> dict:
    company = get_company_or_404(db, access, company_id)
    engagement = _engagement_for_actor(db, access, company)
    if engagement is None:
        raise AppError("not_found", "This company is not a client of the active firm.", 404)
    role = _role(payload.role)
    if role not in FIRM_ASSIGNABLE:
        raise AppError("validation_error", "Assign a CA accountant, reviewer, or read-only user.", 422)
    member = db.scalar(
        select(Membership).where(
            Membership.user_id == payload.user_id,
            Membership.tenant_id == engagement.ca_firm_tenant_id,
            Membership.status == "active",
        )
    )
    if member is None:
        raise AppError("not_found", "That user is not an active member of the firm.", 404)
    existing = db.scalar(
        select(EngagementAssignment).where(
            EngagementAssignment.engagement_id == engagement.id,
            EngagementAssignment.user_id == payload.user_id,
        )
    )
    if existing is not None:
        existing.role = role.value
        existing.status = "active"
        assignment = existing
    else:
        assignment = EngagementAssignment(
            engagement_id=engagement.id,
            user_id=payload.user_id,
            role=role.value,
            status="active",
        )
        db.add(assignment)
        db.flush()
    record(
        db,
        action="assignment.created",
        entity_type="engagement_assignment",
        tenant_id=company.tenant_id,
        actor_user_id=access.user.id,
        entity_id=str(assignment.id),
        details={"role": role.value},
        ip_address=ip,
    )
    db.commit()
    user = db.get(User, payload.user_id)
    return {
        "id": assignment.id,
        "user_id": user.id,
        "email": user.email,
        "full_name": user.full_name,
        "role": assignment.role,
    }


def revoke_assignment(db: Session, access: Access, assignment_id: uuid.UUID, ip: str | None) -> None:
    assignment = db.get(EngagementAssignment, assignment_id)
    if assignment is None:
        raise AppError("not_found", "Assignment not found.", 404)
    engagement = db.get(Engagement, assignment.engagement_id)
    if engagement is None:
        raise AppError("not_found", "Assignment not found.", 404)
    company = db.scalar(select(Company).where(Company.tenant_id == engagement.company_tenant_id))
    if company is None:
        raise AppError("not_found", "Assignment not found.", 404)
    get_company_or_404(db, access, company.id)
    if access.role not in {Role.CA_FIRM_ADMIN, Role.SUPER_ADMIN}:
        raise AppError("forbidden", "Only a firm admin can change assignments.", 403)
    if access.role == Role.CA_FIRM_ADMIN and access.tenant.id != engagement.ca_firm_tenant_id:
        raise AppError("not_found", "Assignment not found.", 404)
    assignment.status = "revoked"
    record(
        db,
        action="assignment.revoked",
        entity_type="engagement_assignment",
        tenant_id=company.tenant_id,
        actor_user_id=access.user.id,
        entity_id=str(assignment.id),
        ip_address=ip,
    )
    db.commit()


def _engagement_for_actor(db: Session, access: Access, company: Company) -> Engagement | None:
    if access.role == Role.SUPER_ADMIN:
        return db.scalar(
            select(Engagement).where(
                Engagement.company_tenant_id == company.tenant_id,
                Engagement.status == "active",
            )
        )
    if access.tenant.kind != "ca_firm":
        return None
    return db.scalar(
        select(Engagement).where(
            Engagement.ca_firm_tenant_id == access.tenant.id,
            Engagement.company_tenant_id == company.tenant_id,
            Engagement.status == "active",
        )
    )


def _guard_last_admin(db: Session, membership: Membership, next_role: str | None) -> None:
    admin_roles = {Role.COMPANY_ADMIN.value, Role.CA_FIRM_ADMIN.value}
    if membership.role not in admin_roles or membership.status != "active":
        return
    if next_role in admin_roles:
        return
    others = db.scalars(
        select(Membership).where(
            Membership.tenant_id == membership.tenant_id,
            Membership.status == "active",
            Membership.role == membership.role,
            Membership.id != membership.id,
        )
    ).all()
    if not others:
        raise AppError("conflict", "This workspace needs at least one active admin.", 409)
