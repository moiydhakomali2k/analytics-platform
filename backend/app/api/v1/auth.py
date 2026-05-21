from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, Response

from app.api.deps import (
    RequireViewer,
    TenantContext,
    get_auth_service,
    get_current_user_optional,
    get_refresh_token,
)
from app.controllers.auth import AuthController
from app.schemas.auth import AcceptInviteRequest, LoginRequest, MeResponse, SignupRequest, TokenResponse
from app.schemas.common import MessageResponse
from app.services.auth import AuthService

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post("/signup", response_model=TokenResponse)
async def signup(
    data: SignupRequest,
    response: Response,
    auth_service: AuthService = Depends(get_auth_service),
):
    return await AuthController(auth_service).signup(data, response)


@router.post("/login", response_model=TokenResponse)
async def login(
    data: LoginRequest,
    response: Response,
    auth_service: AuthService = Depends(get_auth_service),
):
    return await AuthController(auth_service).login(data, response)


@router.post("/refresh", response_model=TokenResponse)
async def refresh_token(
    response: Response,
    raw_token: Optional[str] = Depends(get_refresh_token),
    auth_service: AuthService = Depends(get_auth_service),
):
    if not raw_token:
        from app.core.exceptions import UnauthorizedError

        raise UnauthorizedError("Refresh token missing")
    return await AuthController(auth_service).refresh(raw_token, response)


@router.post("/logout", response_model=MessageResponse)
async def logout(
    response: Response,
    raw_token: Optional[str] = Depends(get_refresh_token),
    auth_service: AuthService = Depends(get_auth_service),
    tenant: Optional[TenantContext] = Depends(get_current_user_optional),
):
    user_id = tenant.user_id if tenant else None
    result = await AuthController(auth_service).logout(raw_token, response, user_id)
    return MessageResponse(**result)


@router.get("/me", response_model=MeResponse)
async def me(
    tenant: RequireViewer,
    auth_service: AuthService = Depends(get_auth_service),
):
    return await AuthController(auth_service).me(
        tenant.user_id, tenant.organization_id
    )


@router.post("/invites/accept", response_model=MessageResponse)
async def accept_invite(
    data: AcceptInviteRequest,
    auth_service: AuthService = Depends(get_auth_service),
):
    user, org = await auth_service.accept_invite(data.token, data.password, data.full_name)
    return MessageResponse(message=f"Joined organization {org.name}")
