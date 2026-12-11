from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy.orm import Session

from app.api.deps import REFRESH_COOKIE, client_ip, get_access, require_app_header
from app.core.config import get_settings
from app.core.database import get_db
from app.core.rate_limit import rate_limiter
from app.schemas import (
    EmailRequest,
    InviteAcceptRequest,
    LoginRequest,
    LoginResponse,
    MeResponse,
    MessageResponse,
    MfaCodeRequest,
    MfaDisableRequest,
    MfaSetupResponse,
    MfaVerifyRequest,
    PasswordResetRequest,
    ProfileUpdate,
    RegisterRequest,
    RegisterResponse,
    SwitchTenantRequest,
    TokenRequest,
)
from app.services import auth_service
from app.services.access import Access

router = APIRouter(prefix="/auth", tags=["auth"])


def _set_refresh(response: Response, raw: str) -> None:
    settings = get_settings()
    response.set_cookie(
        REFRESH_COOKIE,
        raw,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="lax",
        max_age=settings.refresh_token_days * 24 * 60 * 60,
        path="/api/v1/auth",
    )


@router.post("/register", response_model=RegisterResponse, status_code=201)
def register(payload: RegisterRequest, request: Request, db: Session = Depends(get_db)):
    rate_limiter.hit(f"register:{client_ip(request)}", 10, 60)
    return auth_service.register(db, payload, client_ip(request))


@router.post("/login", response_model=LoginResponse)
def login(payload: LoginRequest, request: Request, response: Response, db: Session = Depends(get_db)):
    rate_limiter.hit(f"login:{client_ip(request)}", 20, 60)
    result = auth_service.login(db, email=payload.email, password=payload.password, ip=client_ip(request))
    raw = result.pop("refresh_token", None)
    if raw:
        _set_refresh(response, raw)
    return result


@router.post("/mfa/verify", response_model=LoginResponse)
def verify_mfa(payload: MfaVerifyRequest, request: Request, response: Response, db: Session = Depends(get_db)):
    rate_limiter.hit(f"mfa:{client_ip(request)}", 10, 60)
    result = auth_service.verify_mfa(db, mfa_token=payload.mfa_token, code=payload.code, ip=client_ip(request))
    raw = result.pop("refresh_token", None)
    if raw:
        _set_refresh(response, raw)
    return result


@router.post("/refresh", response_model=LoginResponse)
def refresh(request: Request, response: Response, db: Session = Depends(get_db), _: None = Depends(require_app_header)):
    result = auth_service.refresh_session(db, request.cookies.get(REFRESH_COOKIE, ""))
    raw = result.pop("refresh_token", None)
    if raw:
        _set_refresh(response, raw)
    result["mfa_required"] = False
    return result


@router.post("/logout", response_model=MessageResponse)
def logout(request: Request, response: Response, db: Session = Depends(get_db), _: None = Depends(require_app_header)):
    auth_service.logout(db, request.cookies.get(REFRESH_COOKIE), client_ip(request))
    response.delete_cookie(REFRESH_COOKIE, path="/api/v1/auth")
    return {"message": "Signed out."}


@router.post("/verify-email", response_model=MessageResponse)
def verify_email(payload: TokenRequest, db: Session = Depends(get_db)):
    auth_service.verify_email(db, payload.token)
    return {"message": "Email verified. You can sign in."}


@router.post("/resend-verification", response_model=MessageResponse)
def resend(payload: EmailRequest, request: Request, db: Session = Depends(get_db)):
    rate_limiter.hit(f"resend:{client_ip(request)}", 5, 60)
    body = auth_service.resend_verification(db, payload.email)
    return {"message": "If the account needs verification, a message has been queued.", **body}


@router.post("/forgot-password", response_model=MessageResponse)
def forgot(payload: EmailRequest, request: Request, db: Session = Depends(get_db)):
    rate_limiter.hit(f"forgot:{client_ip(request)}", 5, 60)
    body = auth_service.forgot_password(db, payload.email)
    return {"message": "If the account can be reset, a message has been queued.", **body}


@router.post("/reset-password", response_model=MessageResponse)
def reset_password(payload: PasswordResetRequest, db: Session = Depends(get_db)):
    auth_service.reset_password(db, payload.token, payload.password)
    return {"message": "Password updated. Sign in with the new password."}


@router.post("/accept-invite", response_model=MessageResponse)
def accept_invite(payload: InviteAcceptRequest, db: Session = Depends(get_db)):
    auth_service.accept_invite(db, payload.token, payload.password, payload.full_name)
    return {"message": "Invite accepted. You can sign in."}


@router.get("/me", response_model=MeResponse)
def me(access: Access = Depends(get_access), db: Session = Depends(get_db)):
    return auth_service.current_profile(db, access)


@router.patch("/me", response_model=MeResponse)
def update_me(payload: ProfileUpdate, access: Access = Depends(get_access), db: Session = Depends(get_db)):
    auth_service.update_profile(db, access.user, payload.full_name)
    return auth_service.current_profile(db, access)


@router.post("/mfa/setup", response_model=MfaSetupResponse)
def setup_mfa(access: Access = Depends(get_access), db: Session = Depends(get_db)):
    return auth_service.setup_mfa(db, access.user)


@router.post("/mfa/enable", response_model=MessageResponse)
def enable_mfa(
    payload: MfaCodeRequest,
    request: Request,
    access: Access = Depends(get_access),
    db: Session = Depends(get_db),
):
    auth_service.enable_mfa(db, access.user, payload.code, client_ip(request))
    return {"message": "Authenticator enabled."}


@router.post("/mfa/disable", response_model=MessageResponse)
def disable_mfa(
    payload: MfaDisableRequest,
    request: Request,
    access: Access = Depends(get_access),
    db: Session = Depends(get_db),
):
    auth_service.disable_mfa(db, access.user, payload.password, payload.code, client_ip(request))
    return {"message": "Authenticator disabled."}


@router.get("/tenants")
def tenants(access: Access = Depends(get_access), db: Session = Depends(get_db)):
    return auth_service.contexts_for(db, access.user)


@router.post("/switch-tenant", response_model=LoginResponse)
def switch_tenant(
    payload: SwitchTenantRequest,
    request: Request,
    access: Access = Depends(get_access),
    db: Session = Depends(get_db),
    _: None = Depends(require_app_header),
):
    result = auth_service.switch_tenant(
        db,
        access.user,
        payload.tenant_id,
        request.cookies.get(REFRESH_COOKIE),
        client_ip(request),
    )
    result["mfa_required"] = False
    return result
