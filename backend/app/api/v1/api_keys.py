from uuid import UUID

from fastapi import APIRouter

from app.api.deps import DbSession, RequireAdmin
from app.schemas.api_key import ApiKeyCreate, ApiKeyCreatedResponse, ApiKeyResponse
from app.schemas.common import MessageResponse
from app.services.api_key import ApiKeyService

router = APIRouter(prefix="/api-keys", tags=["API Keys"])


@router.get("", response_model=list[ApiKeyResponse])
async def list_keys(tenant: RequireAdmin, db: DbSession):
    return await ApiKeyService(db).list_keys(tenant.organization_id)


@router.post("", response_model=ApiKeyCreatedResponse)
async def create_key(
    data: ApiKeyCreate,
    tenant: RequireAdmin,
    db: DbSession,
):
    return await ApiKeyService(db).create(
        tenant.organization_id, data, tenant.user_id
    )


@router.delete("/{key_id}", response_model=MessageResponse)
async def revoke_key(key_id: UUID, tenant: RequireAdmin, db: DbSession):
    await ApiKeyService(db).revoke(tenant.organization_id, key_id)
    return MessageResponse(message="API key revoked")


@router.post("/{key_id}/rotate", response_model=ApiKeyCreatedResponse)
async def rotate_key(key_id: UUID, tenant: RequireAdmin, db: DbSession):
    return await ApiKeyService(db).rotate(
        tenant.organization_id, key_id, tenant.user_id
    )
