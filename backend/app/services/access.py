import uuid
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.gst.permissions import Role
from app.models.identity import Membership, User
from app.models.organisation import Engagement, EngagementAssignment, Tenant


@dataclass
class Access:
    user: User
    tenant: Tenant
    role: Role
    via: str
    engagement_id: uuid.UUID | None = None
    ca_firm_tenant_id: uuid.UUID | None = None


def resolve_access(db: Session, user: User, tenant_id: uuid.UUID) -> Access | None:
    tenant = db.get(Tenant, tenant_id)
    if tenant is None or tenant.deleted_at is not None or tenant.status != "active":
        return None
    if user.platform_role == Role.SUPER_ADMIN.value:
        return Access(user=user, tenant=tenant, role=Role.SUPER_ADMIN, via="platform")

    membership = db.scalar(
        select(Membership).where(
            Membership.user_id == user.id,
            Membership.tenant_id == tenant.id,
            Membership.status == "active",
        )
    )
    if membership is not None:
        return Access(user=user, tenant=tenant, role=Role(membership.role), via="membership")

    if tenant.kind != "company":
        return None

    engagements = db.scalars(
        select(Engagement).where(
            Engagement.company_tenant_id == tenant.id,
            Engagement.status == "active",
        )
    ).all()
    for engagement in engagements:
        firm_membership = db.scalar(
            select(Membership).where(
                Membership.user_id == user.id,
                Membership.tenant_id == engagement.ca_firm_tenant_id,
                Membership.status == "active",
            )
        )
        if firm_membership is None:
            continue
        firm_role = Role(firm_membership.role)
        if firm_role == Role.CA_FIRM_ADMIN:
            return Access(
                user=user,
                tenant=tenant,
                role=Role.COMPANY_ADMIN,
                via="engagement",
                engagement_id=engagement.id,
                ca_firm_tenant_id=engagement.ca_firm_tenant_id,
            )
        if firm_role == Role.READ_ONLY:
            return Access(
                user=user,
                tenant=tenant,
                role=Role.READ_ONLY,
                via="engagement",
                engagement_id=engagement.id,
                ca_firm_tenant_id=engagement.ca_firm_tenant_id,
            )
        assignment = db.scalar(
            select(EngagementAssignment).where(
                EngagementAssignment.engagement_id == engagement.id,
                EngagementAssignment.user_id == user.id,
                EngagementAssignment.status == "active",
            )
        )
        if assignment is None:
            continue
        mapped = {
            Role.CA_ACCOUNTANT: Role.COMPANY_ACCOUNTANT,
            Role.REVIEWER: Role.REVIEWER,
            Role.READ_ONLY: Role.READ_ONLY,
        }
        role = mapped.get(Role(assignment.role))
        if role is None:
            continue
        return Access(
            user=user,
            tenant=tenant,
            role=role,
            via="engagement",
            engagement_id=engagement.id,
            ca_firm_tenant_id=engagement.ca_firm_tenant_id,
        )
    return None


def visible_company_tenant_ids(db: Session, access: Access) -> list[uuid.UUID] | None:
    """None means every company tenant. An empty list means none."""
    if access.via == "platform":
        return None
    if access.tenant.kind == "company":
        return [access.tenant.id]
    if access.tenant.kind != "ca_firm":
        return []

    engagements = db.scalars(
        select(Engagement).where(
            Engagement.ca_firm_tenant_id == access.tenant.id,
            Engagement.status == "active",
        )
    ).all()
    if access.role in {Role.CA_FIRM_ADMIN, Role.READ_ONLY, Role.SUPER_ADMIN}:
        return [item.company_tenant_id for item in engagements]

    visible: list[uuid.UUID] = []
    for engagement in engagements:
        assignment = db.scalar(
            select(EngagementAssignment).where(
                EngagementAssignment.engagement_id == engagement.id,
                EngagementAssignment.user_id == access.user.id,
                EngagementAssignment.status == "active",
            )
        )
        if assignment is not None:
            visible.append(engagement.company_tenant_id)
    return visible


def list_contexts(db: Session, user: User) -> list[dict]:
    contexts: dict[uuid.UUID, dict] = {}
    if user.platform_role == Role.SUPER_ADMIN.value:
        tenants = db.scalars(select(Tenant).where(Tenant.deleted_at.is_(None), Tenant.status == "active")).all()
        for tenant in tenants:
            contexts[tenant.id] = _context(tenant, Role.SUPER_ADMIN.value, "platform")
        return list(contexts.values())

    memberships = db.scalars(
        select(Membership).where(Membership.user_id == user.id, Membership.status == "active")
    ).all()
    for membership in memberships:
        tenant = db.get(Tenant, membership.tenant_id)
        if tenant is None or tenant.deleted_at is not None or tenant.status != "active":
            continue
        contexts[tenant.id] = _context(tenant, membership.role, "membership")
        if tenant.kind == "ca_firm" and membership.role == Role.CA_FIRM_ADMIN.value:
            _add_firm_clients(db, contexts, user, tenant, all_clients=True, firm_role=membership.role)
        elif tenant.kind == "ca_firm" and membership.role == Role.READ_ONLY.value:
            _add_firm_clients(db, contexts, user, tenant, all_clients=True, firm_role=membership.role)
        elif tenant.kind == "ca_firm":
            _add_firm_clients(db, contexts, user, tenant, all_clients=False, firm_role=membership.role)
    return list(contexts.values())


def _add_firm_clients(
    db: Session,
    contexts: dict[uuid.UUID, dict],
    user: User,
    firm: Tenant,
    *,
    all_clients: bool,
    firm_role: str,
) -> None:
    engagements = db.scalars(
        select(Engagement).where(
            Engagement.ca_firm_tenant_id == firm.id,
            Engagement.status == "active",
        )
    ).all()
    for engagement in engagements:
        if not all_clients:
            assignment = db.scalar(
                select(EngagementAssignment).where(
                    EngagementAssignment.engagement_id == engagement.id,
                    EngagementAssignment.user_id == user.id,
                    EngagementAssignment.status == "active",
                )
            )
            if assignment is None:
                continue
            role = {
                Role.CA_ACCOUNTANT.value: Role.COMPANY_ACCOUNTANT.value,
                Role.REVIEWER.value: Role.REVIEWER.value,
                Role.READ_ONLY.value: Role.READ_ONLY.value,
            }.get(assignment.role, Role.READ_ONLY.value)
        else:
            role = Role.COMPANY_ADMIN.value if firm_role == Role.CA_FIRM_ADMIN.value else Role.READ_ONLY.value
        if engagement.company_tenant_id in contexts:
            continue
        company_tenant = db.get(Tenant, engagement.company_tenant_id)
        if company_tenant is None or company_tenant.deleted_at is not None:
            continue
        contexts[company_tenant.id] = _context(company_tenant, role, "engagement")


def _context(tenant: Tenant, role: str, via: str) -> dict:
    return {
        "tenant_id": tenant.id,
        "name": tenant.name,
        "kind": tenant.kind,
        "role": role,
        "via": via,
    }
