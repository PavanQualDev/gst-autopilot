from uuid import UUID

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.errors import AppError
from app.core.security import decode_token
from app.gst.permissions import Permission, has_permission
from app.models.identity import User
from app.services.access import Access, resolve_access

bearer = HTTPBearer(auto_error=False)
REFRESH_COOKIE = "gst_refresh"


def client_ip(request: Request) -> str | None:
    return request.client.host if request.client else None


def require_app_header(request: Request) -> None:
    if request.headers.get("x-gst-client") != "web":
        raise AppError("unauthenticated", "This call is only accepted from the application.", 401)


def get_access(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
    db: Session = Depends(get_db),
) -> Access:
    if credentials is None:
        raise AppError("unauthenticated", "Sign in again.", 401)
    try:
        payload = decode_token(credentials.credentials)
    except ValueError as exc:
        raise AppError("unauthenticated", "Sign in again.", 401) from exc
    if payload.get("typ") != "access":
        raise AppError("unauthenticated", "Sign in again.", 401)
    user = db.get(User, UUID(payload["sub"]))
    if user is None or not user.is_active:
        raise AppError("unauthenticated", "Sign in again.", 401)
    access = resolve_access(db, user, UUID(payload["tid"]))
    if access is None or access.role.value != payload.get("role") or access.via != payload.get("via"):
        raise AppError("unauthenticated", "Sign in again.", 401)
    return access


def require(permission: Permission):
    def dependency(access: Access = Depends(get_access)) -> Access:
        if not has_permission(access.role, permission):
            raise AppError("forbidden", "You do not have permission to do that.", 403)
        return access

    return dependency
