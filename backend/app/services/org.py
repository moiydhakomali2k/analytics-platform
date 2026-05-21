from datetime import datetime, timedelta, timezone
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ConflictError, ForbiddenError, NotFoundError, ValidationError
from app.core.security import generate_invite_token, hash_invite_token
from app.models.invite import Invite, InviteStatus
from app.models.organization import MemberRole
from app.repositories.invite import InviteRepository
from app.repositories.organization import MemberRepository, OrganizationRepository
from app.repositories.user import UserRepository
from app.schemas.org import InviteCreate, InviteResponse, MemberResponse, OrganizationResponse

INVITE_EXPIRE_DAYS = 7


class OrgService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db
        self.org_repo = OrganizationRepository(db)
        self.member_repo = MemberRepository(db)
        self.invite_repo = InviteRepository(db)
        self.user_repo = UserRepository(db)

    async def get_current(self, org_id: UUID) -> OrganizationResponse:
        org = await self.org_repo.get_by_id(org_id)
        if not org:
            raise NotFoundError()
        return OrganizationResponse.model_validate(org)

    async def update(self, org_id: UUID, name: str | None) -> OrganizationResponse:
        org = await self.org_repo.get_by_id(org_id)
        if not org:
            raise NotFoundError()
        if name:
            org.name = name
        await self.db.flush()
        return OrganizationResponse.model_validate(org)

    async def list_members(self, org_id: UUID) -> list[MemberResponse]:
        members = await self.member_repo.list_by_org(org_id)
        return [
            MemberResponse(
                id=m.id,
                user_id=m.user_id,
                email=m.user.email,
                full_name=m.user.full_name,
                role=m.role.value,
                joined_at=m.created_at,
            )
            for m in members
        ]

    async def remove_member(self, org_id: UUID, member_id: UUID, actor_role: str) -> None:
        member = await self.member_repo.get_by_id(member_id)
        if not member or member.organization_id != org_id:
            raise NotFoundError()

        if member.role == MemberRole.OWNER:
            owners = await self.member_repo.count_owners(org_id)
            if owners <= 1:
                raise ValidationError("Cannot remove the only owner")

        if member.role == MemberRole.OWNER and actor_role != MemberRole.OWNER.value:
            raise ForbiddenError()

        await self.member_repo.delete(member)

    async def create_invite(
        self, org_id: UUID, data: InviteCreate, invited_by_id: UUID
    ) -> tuple[InviteResponse, str]:
        role_map = {
            "admin": MemberRole.ADMIN,
            "analyst": MemberRole.ANALYST,
            "viewer": MemberRole.VIEWER,
        }
        role = role_map.get(data.role)
        if not role:
            raise ValidationError("Invalid role")

        existing_user = await self.user_repo.get_by_email(data.email)
        if existing_user:
            membership = await self.member_repo.get_membership(existing_user.id, org_id)
            if membership:
                raise ConflictError("User is already a member")

        pending = await self.invite_repo.get_pending_for_email(org_id, data.email)
        if pending:
            raise ConflictError("Invite already pending for this email")

        raw_token = generate_invite_token()
        invite = Invite(
            organization_id=org_id,
            email=data.email.lower(),
            role=role,
            token_hash=hash_invite_token(raw_token),
            invited_by_id=invited_by_id,
            expires_at=datetime.now(timezone.utc) + timedelta(days=INVITE_EXPIRE_DAYS),
            status=InviteStatus.PENDING,
        )
        await self.invite_repo.create(invite)
        return InviteResponse.model_validate(invite), raw_token

    async def list_invites(self, org_id: UUID) -> list[InviteResponse]:
        invites = await self.invite_repo.list_by_org(org_id)
        return [InviteResponse.model_validate(i) for i in invites]
