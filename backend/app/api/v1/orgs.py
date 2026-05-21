from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import DbSession, RequireAdmin, RequireViewer
from app.schemas.common import MessageResponse
from app.schemas.org import InviteCreate, InviteResponse, MemberResponse, OrganizationResponse, OrganizationUpdate
from app.services.org import OrgService

router = APIRouter(prefix="/orgs", tags=["Organizations"])


@router.get("/current", response_model=OrganizationResponse)
async def get_current_org(tenant: RequireViewer, db: DbSession):
    return await OrgService(db).get_current(tenant.organization_id)


@router.patch("/current", response_model=OrganizationResponse)
async def update_org(
    data: OrganizationUpdate,
    tenant: RequireAdmin,
    db: DbSession,
):
    return await OrgService(db).update(tenant.organization_id, data.name)


@router.get("/members", response_model=list[MemberResponse])
async def list_members(tenant: RequireViewer, db: DbSession):
    return await OrgService(db).list_members(tenant.organization_id)


@router.delete("/members/{member_id}", response_model=MessageResponse)
async def remove_member(
    member_id: UUID,
    tenant: RequireAdmin,
    db: DbSession,
):
    await OrgService(db).remove_member(
        tenant.organization_id, member_id, tenant.role
    )
    return MessageResponse(message="Member removed")


@router.post("/invites", response_model=InviteResponse)
async def create_invite(
    data: InviteCreate,
    tenant: RequireAdmin,
    db: DbSession,
):
    invite, _token = await OrgService(db).create_invite(
        tenant.organization_id, data, tenant.user_id
    )
    return invite


@router.get("/invites", response_model=list[InviteResponse])
async def list_invites(tenant: RequireAdmin, db: DbSession):
    return await OrgService(db).list_invites(tenant.organization_id)
