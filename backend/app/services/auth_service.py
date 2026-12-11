import uuid
from datetime import date, datetime, timedelta, timezone

import pyotp
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import AppError
from app.core.security import (
    create_access_token,
    create_mfa_token,
    decrypt_secret,
    encrypt_secret,
    hash_password,
    new_token,
    sha256_text,
    verify_password,
)
from app.gst.permissions import Role
from app.models.base import utcnow
from app.models.identity import AuthToken, Membership, MfaFactor, RefreshToken, User
from app.models.organisation import Tenant
from app.services.access import Access, list_contexts, resolve_access
from app.services.audit import record
from app.services.mail import queue_email
from app.services.organisation import create_ca_firm, create_company_tenant

TOKEN_HOURS = {"verify_email": 24, "reset_password": 1, "invite": 24 * 7}


def register(db: Session, payload, ip: str | None) -> dict:
    existing = db.scalar(select(User).where(User.email == payload.email.lower()))
    if existing is not None:
        raise AppError("conflict", "An account with this email already exists.", 409)

    user = User(
        email=payload.email.lower(),
        full_name=payload.full_name.strip(),
        password_hash=hash_password(payload.password),
        is_active=True,
    )
    db.add(user)
    db.flush()

    if payload.account_type == "company":
        tenant, company = create_company_tenant(
            db,
            legal_name=payload.organization_name,
            trade_name=payload.trade_name,
            pan=payload.pan,
            constitution=payload.constitution,
            email=payload.email.lower(),
            phone=payload.phone,
            address_line1=payload.address_line1,
            address_line2=payload.address_line2,
            city=payload.city,
            state_code=payload.state_code,
            pincode=payload.pincode,
            gstin=payload.gstin,
            registration_type=payload.registration_type,
        )
        role = Role.COMPANY_ADMIN
    else:
        tenant = create_ca_firm(
            db,
            name=payload.organization_name,
            contact_email=payload.email.lower(),
            phone=payload.phone,
        )
        company = None
        role = Role.CA_FIRM_ADMIN

    db.add(Membership(user_id=user.id, tenant_id=tenant.id, role=role.value, status="active"))
    raw = _issue_auth_token(db, user.id, "verify_email")
    queue_email(
        db,
        to_email=user.email,
        subject="Verify your GST Autopilot email",
        body_text=(
            "Confirm this address to sign in to GST Autopilot.\n\n"
            f"Verification token: {raw}\n"
        ),
    )
    record(
        db,
        action="auth.register",
        entity_type="user",
        tenant_id=tenant.id,
        actor_user_id=user.id,
        entity_id=str(user.id),
        details={"account_type": payload.account_type},
        ip_address=ip,
    )
    db.commit()
    body = {
        "user_id": user.id,
        "tenant_id": tenant.id,
        "email": user.email,
        "verification_required": True,
    }
    if company is not None:
        body["company_id"] = company.id
    body.update(_dev_token(raw))
    return body


def login(db: Session, *, email: str, password: str, ip: str | None) -> dict:
    user = db.scalar(select(User).where(User.email == email.lower()))
    if user is None or not verify_password(password, user.password_hash) or not user.is_active:
        raise AppError("unauthenticated", "Invalid email or password.", 401)
    if user.email_verified_at is None:
        raise AppError("email_unverified", "Verify your email before signing in.", 403)
    if user.mfa_enabled:
        return {"mfa_required": True, "mfa_token": create_mfa_token(user_id=user.id)}
    return _start_session(db, user, ip)


def verify_mfa(db: Session, *, mfa_token: str, code: str, ip: str | None) -> dict:
    from app.core.security import decode_token

    try:
        payload = decode_token(mfa_token)
    except ValueError as exc:
        raise AppError("unauthenticated", "The sign-in challenge expired. Start again.", 401) from exc
    if payload.get("typ") != "mfa":
        raise AppError("unauthenticated", "The sign-in challenge expired. Start again.", 401)
    user = db.get(User, uuid.UUID(payload["sub"]))
    if user is None or not user.mfa_enabled:
        raise AppError("unauthenticated", "The sign-in challenge expired. Start again.", 401)
    _assert_totp(db, user, code)
    return _start_session(db, user, ip)


def _start_session(db: Session, user: User, ip: str | None) -> dict:
    access = _home_access(db, user)
    raw_refresh = _issue_refresh(db, user.id, access.tenant.id)
    token = create_access_token(
        user_id=user.id, tenant_id=access.tenant.id, role=access.role.value, via=access.via
    )
    record(
        db,
        action="auth.login",
        entity_type="user",
        tenant_id=access.tenant.id,
        actor_user_id=user.id,
        entity_id=str(user.id),
        ip_address=ip,
    )
    db.commit()
    return {
        "mfa_required": False,
        "access_token": token,
        "token_type": "bearer",
        "refresh_token": raw_refresh,
        "user": _me(db, user, access),
    }


def refresh_session(db: Session, raw_token: str) -> dict:
    row = _live_refresh(db, raw_token)
    user = db.get(User, row.user_id)
    if user is None or not user.is_active:
        raise AppError("unauthenticated", "Sign in again.", 401)
    access = resolve_access(db, user, row.tenant_id)
    if access is None:
        raise AppError("unauthenticated", "Sign in again.", 401)
    row.revoked_at = utcnow()
    raw_refresh = _issue_refresh(db, user.id, access.tenant.id)
    token = create_access_token(
        user_id=user.id, tenant_id=access.tenant.id, role=access.role.value, via=access.via
    )
    db.commit()
    return {
        "access_token": token,
        "token_type": "bearer",
        "refresh_token": raw_refresh,
        "user": _me(db, user, access),
    }


def logout(db: Session, raw_token: str | None, ip: str | None) -> None:
    if raw_token:
        row = db.scalar(select(RefreshToken).where(RefreshToken.token_hash == sha256_text(raw_token)))
        if row is not None and row.revoked_at is None:
            row.revoked_at = utcnow()
            record(
                db,
                action="auth.logout",
                entity_type="user",
                tenant_id=row.tenant_id,
                actor_user_id=row.user_id,
                entity_id=str(row.user_id),
                ip_address=ip,
            )
    db.commit()


def switch_tenant(db: Session, user: User, tenant_id: uuid.UUID, raw_refresh: str | None, ip: str | None) -> dict:
    access = resolve_access(db, user, tenant_id)
    if access is None:
        raise AppError("not_found", "That workspace is not available.", 404)
    if raw_refresh:
        row = _live_refresh(db, raw_refresh)
        if row.user_id != user.id:
            raise AppError("unauthenticated", "Sign in again.", 401)
        row.tenant_id = access.tenant.id
    token = create_access_token(
        user_id=user.id, tenant_id=access.tenant.id, role=access.role.value, via=access.via
    )
    record(
        db,
        action="auth.tenant_switch",
        entity_type="tenant",
        tenant_id=access.tenant.id,
        actor_user_id=user.id,
        entity_id=str(access.tenant.id),
        details={"role": access.role.value, "via": access.via},
        ip_address=ip,
    )
    db.commit()
    return {"access_token": token, "token_type": "bearer", "user": _me(db, user, access)}


def verify_email(db: Session, token: str) -> None:
    auth = _consume_auth_token(db, token, "verify_email")
    user = db.get(User, auth.user_id)
    if user is None:
        raise AppError("unauthenticated", "This verification link is not valid.", 400)
    user.email_verified_at = utcnow()
    record(db, action="auth.verify_email", entity_type="user", actor_user_id=user.id, entity_id=str(user.id))
    db.commit()


def resend_verification(db: Session, email: str) -> dict:
    user = db.scalar(select(User).where(User.email == email.lower()))
    raw = None
    if user is not None and user.email_verified_at is None and user.is_active:
        raw = _issue_auth_token(db, user.id, "verify_email")
        queue_email(
            db,
            to_email=user.email,
            subject="Verify your GST Autopilot email",
            body_text=f"Verification token: {raw}\n",
        )
        db.commit()
    return _dev_token(raw)


def forgot_password(db: Session, email: str) -> dict:
    user = db.scalar(select(User).where(User.email == email.lower()))
    raw = None
    if user is not None and user.is_active and user.email_verified_at is not None:
        raw = _issue_auth_token(db, user.id, "reset_password")
        queue_email(
            db,
            to_email=user.email,
            subject="Reset your GST Autopilot password",
            body_text=f"Password reset token: {raw}\n",
        )
        db.commit()
    return _dev_token(raw)


def reset_password(db: Session, token: str, password: str) -> None:
    auth = _consume_auth_token(db, token, "reset_password")
    user = db.get(User, auth.user_id)
    if user is None:
        raise AppError("unauthenticated", "This reset link is not valid.", 400)
    user.password_hash = hash_password(password)
    _revoke_all_refresh(db, user.id)
    record(db, action="auth.password_reset", entity_type="user", actor_user_id=user.id, entity_id=str(user.id))
    db.commit()


def accept_invite(db: Session, token: str, password: str, full_name: str | None) -> None:
    auth = _consume_auth_token(db, token, "invite")
    user = db.get(User, auth.user_id)
    if user is None:
        raise AppError("unauthenticated", "This invite is not valid.", 400)
    user.password_hash = hash_password(password)
    user.email_verified_at = utcnow()
    user.is_active = True
    if full_name:
        user.full_name = full_name.strip()
    memberships = db.scalars(select(Membership).where(Membership.user_id == user.id, Membership.status == "invited")).all()
    for membership in memberships:
        membership.status = "active"
    record(db, action="auth.invite_accepted", entity_type="user", actor_user_id=user.id, entity_id=str(user.id))
    db.commit()


def setup_mfa(db: Session, user: User) -> dict:
    secret = pyotp.random_base32()
    factor = db.get(MfaFactor, user.id)
    if factor is None:
        factor = MfaFactor(user_id=user.id, secret_encrypted=encrypt_secret(secret))
        db.add(factor)
    else:
        factor.secret_encrypted = encrypt_secret(secret)
        factor.confirmed_at = None
    user.mfa_enabled = False
    db.commit()
    uri = pyotp.TOTP(secret).provisioning_uri(name=user.email, issuer_name="GST Autopilot")
    return {"secret": secret, "otpauth_uri": uri}


def enable_mfa(db: Session, user: User, code: str, ip: str | None) -> None:
    _assert_totp(db, user, code, allow_unconfirmed=True)
    factor = db.get(MfaFactor, user.id)
    if factor is None:
        raise AppError("mfa_unavailable", "Set up an authenticator before enabling it.", 400)
    factor.confirmed_at = utcnow()
    user.mfa_enabled = True
    record(
        db,
        action="auth.mfa_enabled",
        entity_type="user",
        actor_user_id=user.id,
        entity_id=str(user.id),
        ip_address=ip,
    )
    db.commit()


def disable_mfa(db: Session, user: User, password: str, code: str, ip: str | None) -> None:
    if not verify_password(password, user.password_hash):
        raise AppError("unauthenticated", "Password is incorrect.", 401)
    _assert_totp(db, user, code)
    factor = db.get(MfaFactor, user.id)
    if factor is not None:
        db.delete(factor)
    user.mfa_enabled = False
    record(
        db,
        action="auth.mfa_disabled",
        entity_type="user",
        actor_user_id=user.id,
        entity_id=str(user.id),
        ip_address=ip,
    )
    db.commit()


def update_profile(db: Session, user: User, full_name: str) -> User:
    user.full_name = full_name.strip()
    db.commit()
    db.refresh(user)
    return user


def current_profile(db: Session, access: Access) -> dict:
    return _me(db, access.user, access)


def contexts_for(db: Session, user: User) -> list[dict]:
    return list_contexts(db, user)


def bootstrap_platform_admin(db: Session) -> None:
    settings = get_settings()
    if not settings.bootstrap_admin_email or not settings.bootstrap_admin_password:
        return
    existing = db.scalar(select(User).where(User.platform_role == Role.SUPER_ADMIN.value))
    if existing is not None:
        return
    tenant = db.scalar(select(Tenant).where(Tenant.kind == "platform", Tenant.deleted_at.is_(None)))
    if tenant is None:
        tenant = Tenant(kind="platform", name="GST Autopilot", status="active")
        db.add(tenant)
        db.flush()
    user = User(
        email=settings.bootstrap_admin_email.lower(),
        full_name="Platform admin",
        password_hash=hash_password(settings.bootstrap_admin_password),
        email_verified_at=utcnow(),
        is_active=True,
        platform_role=Role.SUPER_ADMIN.value,
    )
    db.add(user)
    db.flush()
    db.add(Membership(user_id=user.id, tenant_id=tenant.id, role=Role.SUPER_ADMIN.value, status="active"))
    db.commit()


def _home_access(db: Session, user: User) -> Access:
    if user.platform_role == Role.SUPER_ADMIN.value:
        tenant = db.scalar(select(Tenant).where(Tenant.kind == "platform", Tenant.deleted_at.is_(None)))
        if tenant is None:
            raise AppError("unauthenticated", "Platform workspace is missing.", 401)
        return Access(user=user, tenant=tenant, role=Role.SUPER_ADMIN, via="platform")
    membership = db.scalar(
        select(Membership)
        .where(Membership.user_id == user.id, Membership.status == "active")
        .order_by(Membership.created_at.asc())
    )
    if membership is None:
        raise AppError("forbidden", "This account has no active workspace.", 403)
    access = resolve_access(db, user, membership.tenant_id)
    if access is None:
        raise AppError("forbidden", "This account has no active workspace.", 403)
    return access


def _issue_refresh(db: Session, user_id: uuid.UUID, tenant_id: uuid.UUID) -> str:
    raw = new_token()
    settings = get_settings()
    db.add(
        RefreshToken(
            user_id=user_id,
            tenant_id=tenant_id,
            token_hash=sha256_text(raw),
            expires_at=datetime.now(timezone.utc) + timedelta(days=settings.refresh_token_days),
        )
    )
    return raw


def _live_refresh(db: Session, raw_token: str) -> RefreshToken:
    row = db.scalar(select(RefreshToken).where(RefreshToken.token_hash == sha256_text(raw_token)))
    if row is None or row.revoked_at is not None or row.expires_at < datetime.now(timezone.utc):
        raise AppError("unauthenticated", "Sign in again.", 401)
    return row


def _revoke_all_refresh(db: Session, user_id: uuid.UUID) -> None:
    rows = db.scalars(
        select(RefreshToken).where(RefreshToken.user_id == user_id, RefreshToken.revoked_at.is_(None))
    ).all()
    now = utcnow()
    for row in rows:
        row.revoked_at = now


def _issue_auth_token(db: Session, user_id: uuid.UUID, purpose: str) -> str:
    raw = new_token()
    db.add(
        AuthToken(
            user_id=user_id,
            purpose=purpose,
            token_hash=sha256_text(raw),
            expires_at=datetime.now(timezone.utc) + timedelta(hours=TOKEN_HOURS[purpose]),
        )
    )
    return raw


def _consume_auth_token(db: Session, raw: str, purpose: str) -> AuthToken:
    row = db.scalar(
        select(AuthToken).where(AuthToken.token_hash == sha256_text(raw), AuthToken.purpose == purpose)
    )
    if row is None or row.used_at is not None or row.expires_at < datetime.now(timezone.utc):
        raise AppError("unauthenticated", "This link is not valid or has already been used.", 400)
    row.used_at = utcnow()
    return row


def _assert_totp(db: Session, user: User, code: str, allow_unconfirmed: bool = False) -> None:
    factor = db.get(MfaFactor, user.id)
    if factor is None or (factor.confirmed_at is None and not allow_unconfirmed):
        raise AppError("mfa_unavailable", "Multi-factor authentication is not active.", 400)
    secret = decrypt_secret(factor.secret_encrypted)
    if not pyotp.TOTP(secret).verify(code, valid_window=1):
        raise AppError("unauthenticated", "That authenticator code is not valid.", 401)


def _dev_token(raw: str | None) -> dict:
    if raw and get_settings().dev_tokens_enabled:
        return {"dev_token": raw}
    return {}


def _me(db: Session, user: User, access: Access) -> dict:
    return {
        "id": user.id,
        "email": user.email,
        "full_name": user.full_name,
        "mfa_enabled": user.mfa_enabled,
        "email_verified": user.email_verified_at is not None,
        "active_tenant": {
            "tenant_id": access.tenant.id,
            "name": access.tenant.name,
            "kind": access.tenant.kind,
            "role": access.role.value,
            "via": access.via,
        },
    }


def issue_invite(db: Session, user_id: uuid.UUID) -> str:
    return _issue_auth_token(db, user_id, "invite")


def today() -> date:
    return datetime.now(timezone.utc).date()
