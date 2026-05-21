from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFoundError
from app.core.security import generate_api_key
from app.models.api_key import ApiKey
from app.repositories.api_key import ApiKeyRepository
from app.schemas.api_key import ApiKeyCreate, ApiKeyCreatedResponse, ApiKeyResponse


class ApiKeyService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db
        self.repo = ApiKeyRepository(db)

    async def list_keys(self, org_id: UUID) -> list[ApiKeyResponse]:
        keys = await self.repo.list_by_org(org_id)
        return [ApiKeyResponse.model_validate(k) for k in keys]

    async def create(
        self, org_id: UUID, data: ApiKeyCreate, user_id: UUID
    ) -> ApiKeyCreatedResponse:
        full_key, prefix, key_hash = generate_api_key()
        api_key = ApiKey(
            organization_id=org_id,
            name=data.name,
            key_prefix=prefix,
            key_hash=key_hash,
            created_by_id=user_id,
        )
        await self.repo.create(api_key)
        response = ApiKeyCreatedResponse.model_validate(api_key)
        response.key = full_key
        return response

    async def revoke(self, org_id: UUID, key_id: UUID) -> None:
        key = await self.repo.get_by_id(key_id)
        if not key or key.organization_id != org_id:
            raise NotFoundError()
        key.revoked_at = datetime.now(timezone.utc)

    async def rotate(
        self, org_id: UUID, key_id: UUID, user_id: UUID
    ) -> ApiKeyCreatedResponse:
        await self.revoke(org_id, key_id)
        key = await self.repo.get_by_id(key_id)
        return await self.create(org_id, ApiKeyCreate(name=f"{key.name} (rotated)"), user_id)
