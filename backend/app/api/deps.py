from dataclasses import dataclass
from typing import Annotated, Optional
from uuid import UUID

from fastapi import Cookie, Depends, Header, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.exceptions import ForbiddenError, UnauthorizedError
from app.core.permissions import role_at_least
from app.core.security import decode_token, verify_api_key
from app.db.session import get_db
from app.repositories.api_key import ApiKeyRepository
from app.repositories.user import UserRepository
from app.services.auth import AuthService

settings = get_settings()


@dataclass
class TenantContext:
    user_id: UUID
    organization_id: UUID
    role: str
    email: str
    auth_method: str = "jwt"


async def get_current_user_optional(
    request: Request,
    authorization: Annotated[Optional[str], Header()] = None,
    x_api_key: Annotated[Optional[str], Header(alias="X-API-Key")] = None,
    db: AsyncSession = Depends(get_db),
) -> Optional[TenantContext]:
    if x_api_key and x_api_key.startswith("apk_"):
        repo = ApiKeyRepository(db)
        api_key = await repo.get_by_key(x_api_key)
        if not api_key or api_key.revoked_at:
            return None
        if not verify_api_key(x_api_key, api_key.key_hash):
            return None
        await repo.touch_last_used(api_key.id)
        return TenantContext(
            user_id=api_key.created_by_id,
            organization_id=api_key.organization_id,
            role="analyst",
            email="api-key@system",
            auth_method="api_key",
        )

    if not authorization or not authorization.startswith("Bearer "):
        return None

    token = authorization.split(" ", 1)[1]
    try:
        payload = decode_token(token)
    except ValueError:
        return None

    if payload.get("type") != "access":
        return None

    user_id = UUID(payload["sub"])
    org_id = payload.get("org_id")
    role = payload.get("role", "viewer")

    if not org_id:
        return None

    user_repo = UserRepository(db)
    user = await user_repo.get_by_id(user_id)
    if not user or not user.is_active or user.is_deleted:
        return None

    return TenantContext(
        user_id=user_id,
        organization_id=UUID(org_id),
        role=role,
        email=user.email,
        auth_method="jwt",
    )


async def get_current_user(
    tenant: Annotated[Optional[TenantContext], Depends(get_current_user_optional)],
) -> TenantContext:
    if not tenant:
        raise UnauthorizedError()
    return tenant


def require_role(minimum_role: str):
    async def checker(
        tenant: Annotated[TenantContext, Depends(get_current_user)],
    ) -> TenantContext:
        if not role_at_least(tenant.role, minimum_role):
            raise ForbiddenError(f"Requires {minimum_role} role or higher")
        return tenant

    return checker


RequireViewer = Annotated[TenantContext, Depends(require_role("viewer"))]
RequireAnalyst = Annotated[TenantContext, Depends(require_role("analyst"))]
RequireAdmin = Annotated[TenantContext, Depends(require_role("admin"))]
RequireOwner = Annotated[TenantContext, Depends(require_role("owner"))]

DbSession = Annotated[AsyncSession, Depends(get_db)]


async def get_auth_service(db: DbSession) -> AuthService:
    return AuthService(db)


async def get_refresh_token(
    refresh_token: Annotated[Optional[str], Cookie(alias=settings.refresh_cookie_name)] = None,
) -> Optional[str]:
    return refresh_token
