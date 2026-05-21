from fastapi import Response

from app.core.config import get_settings
from app.schemas.auth import LoginRequest, MeResponse, SignupRequest, TokenResponse
from app.services.auth import AuthService

settings = get_settings()


class AuthController:
    def __init__(self, auth_service: AuthService) -> None:
        self.auth_service = auth_service

    def _set_refresh_cookie(self, response: Response, token: str) -> None:
        response.set_cookie(
            key=settings.refresh_cookie_name,
            value=token,
            httponly=True,
            secure=settings.refresh_cookie_secure,
            samesite=settings.refresh_cookie_samesite,
            max_age=settings.refresh_token_expire_days * 86400,
            path="/api/v1/auth",
        )

    def _clear_refresh_cookie(self, response: Response) -> None:
        response.delete_cookie(
            key=settings.refresh_cookie_name,
            path="/api/v1/auth",
        )

    async def signup(self, data: SignupRequest, response: Response) -> TokenResponse:
        user, org, access, refresh = await self.auth_service.signup(data)
        self._set_refresh_cookie(response, refresh)
        return TokenResponse(
            access_token=access,
            expires_in=settings.access_token_expire_minutes * 60,
        )

    async def login(self, data: LoginRequest, response: Response) -> TokenResponse:
        user, org, access, refresh = await self.auth_service.login(data.email, data.password)
        self._set_refresh_cookie(response, refresh)
        return TokenResponse(
            access_token=access,
            expires_in=settings.access_token_expire_minutes * 60,
        )

    async def refresh(self, raw_token: str, response: Response) -> TokenResponse:
        access, new_refresh = await self.auth_service.refresh(raw_token)
        self._set_refresh_cookie(response, new_refresh)
        return TokenResponse(
            access_token=access,
            expires_in=settings.access_token_expire_minutes * 60,
        )

    async def logout(
        self, raw_token: str | None, response: Response, user_id=None
    ) -> dict:
        await self.auth_service.logout(raw_token, user_id)
        self._clear_refresh_cookie(response)
        return {"message": "Logged out successfully"}

    async def me(self, user_id, org_id=None) -> MeResponse:
        return await self.auth_service.get_me(user_id, org_id)
