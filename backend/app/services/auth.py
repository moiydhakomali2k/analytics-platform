import asyncio
from datetime import datetime, timedelta, timezone
from typing import Optional, Tuple
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.exceptions import ConflictError, NotFoundError, UnauthorizedError, ValidationError
from app.core.logging import get_logger
from app.core.security import (
    create_access_token,
    generate_refresh_token,
    hash_invite_token,
    hash_password,
    hash_token,
    verify_password,
)
from app.models.invite import InviteStatus
from app.models.organization import MemberRole, Organization, OrganizationMember
from app.models.token import RefreshToken
from app.models.user import User
from app.repositories.invite import InviteRepository
from app.repositories.organization import MemberRepository, OrganizationRepository
from app.repositories.token import RefreshTokenRepository
from app.repositories.user import UserRepository
from app.schemas.auth import MeResponse, OrgMembershipResponse, SignupRequest, UserResponse

logger = get_logger(__name__)
settings = get_settings()


class AuthService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db
        self.user_repo = UserRepository(db)
        self.org_repo = OrganizationRepository(db)
        self.member_repo = MemberRepository(db)
        self.token_repo = RefreshTokenRepository(db)
        self.invite_repo = InviteRepository(db)

    async def signup(self, data: SignupRequest) -> Tuple[User, Organization, str, str]:
        existing = await self.user_repo.get_by_email(data.email)
        if existing:
            raise ConflictError("Email already registered")

        password_hash = await asyncio.to_thread(hash_password, data.password)
        user = User(
            email=data.email.lower(),
            password_hash=password_hash,
            full_name=data.full_name,
        )
        await self.user_repo.create(user)

        slug = await self.org_repo.get_unique_slug(data.organization_name)
        org = Organization(name=data.organization_name, slug=slug)
        await self.org_repo.create(org)

        membership = OrganizationMember(
            organization_id=org.id,
            user_id=user.id,
            role=MemberRole.OWNER,
        )
        await self.member_repo.create(membership)

        access = self._create_access(user.id, org.id, MemberRole.OWNER.value)
        refresh = await self._create_refresh(user.id)

        logger.info("user_signup", user_id=str(user.id), org_id=str(org.id))
        return user, org, access, refresh

    async def login(self, email: str, password: str) -> Tuple[User, Organization, str, str]:
        user = await self.user_repo.get_by_email(email)
        valid = user and await asyncio.to_thread(
            verify_password, password, user.password_hash
        )
        if not valid:
            raise UnauthorizedError("Invalid email or password")

        user_with_orgs = await self.user_repo.get_with_memberships(user.id)
        if not user_with_orgs or not user_with_orgs.memberships:
            raise UnauthorizedError("No organization membership found")

        membership = user_with_orgs.memberships[0]
        org = membership.organization
        access = self._create_access(user.id, org.id, membership.role.value)
        refresh = await self._create_refresh(user.id)

        logger.info("user_login", user_id=str(user.id))
        return user, org, access, refresh

    async def refresh(self, raw_token: str) -> Tuple[str, str]:
        token_hash = hash_token(raw_token)
        stored = await self.token_repo.get_valid(token_hash)
        if not stored:
            raise UnauthorizedError("Invalid refresh token")

        await self.token_repo.revoke(stored)
        user = await self.user_repo.get_with_memberships(stored.user_id)
        if not user or not user.memberships:
            raise UnauthorizedError("User not found")

        membership = user.memberships[0]
        org = membership.organization
        access = self._create_access(user.id, org.id, membership.role.value)
        new_refresh = await self._create_refresh(user.id)
        return access, new_refresh

    async def logout(self, raw_token: Optional[str], user_id: Optional[UUID] = None) -> None:
        if raw_token:
            token_hash = hash_token(raw_token)
            stored = await self.token_repo.get_valid(token_hash)
            if stored:
                await self.token_repo.revoke(stored)
        elif user_id:
            await self.token_repo.revoke_all_for_user(user_id)

    async def get_me(self, user_id: UUID, org_id: Optional[UUID] = None) -> MeResponse:
        user = await self.user_repo.get_with_memberships(user_id)
        if not user:
            raise NotFoundError("User not found")

        memberships = []
        current_org_id = org_id
        for m in user.memberships:
            memberships.append(
                OrgMembershipResponse(
                    organization_id=m.organization_id,
                    organization_name=m.organization.name,
                    organization_slug=m.organization.slug,
                    role=m.role.value,
                )
            )
        if not current_org_id and memberships:
            current_org_id = memberships[0].organization_id

        return MeResponse(
            user=UserResponse.model_validate(user),
            memberships=memberships,
            current_org_id=current_org_id,
        )

    async def accept_invite(
        self, token: str, password: Optional[str], full_name: Optional[str]
    ) -> Tuple[User, Organization]:
        invite = await self.invite_repo.get_by_token_hash(hash_invite_token(token))
        if not invite:
            raise ValidationError("Invalid or expired invite")

        if invite.expires_at < datetime.now(timezone.utc):
            invite.status = InviteStatus.EXPIRED
            raise ValidationError("Invite has expired")

        user = await self.user_repo.get_by_email(invite.email)
        if not user:
            if not password or not full_name:
                raise ValidationError("Password and full name required for new users")
            password_hash = await asyncio.to_thread(hash_password, password)
            user = User(
                email=invite.email.lower(),
                password_hash=password_hash,
                full_name=full_name,
            )
            await self.user_repo.create(user)
        else:
            existing = await self.member_repo.get_membership(user.id, invite.organization_id)
            if existing:
                raise ConflictError("Already a member")

        membership = OrganizationMember(
            organization_id=invite.organization_id,
            user_id=user.id,
            role=invite.role,
        )
        await self.member_repo.create(membership)

        invite.status = InviteStatus.ACCEPTED
        invite.accepted_at = datetime.now(timezone.utc)

        org = await self.org_repo.get_by_id(invite.organization_id)
        if not org:
            raise NotFoundError("Organization not found")

        return user, org

    def _create_access(self, user_id: UUID, org_id: UUID, role: str) -> str:
        return create_access_token(
            str(user_id),
            {"org_id": str(org_id), "role": role},
        )

    async def _create_refresh(self, user_id: UUID) -> str:
        raw = generate_refresh_token()
        token = RefreshToken(
            user_id=user_id,
            token_hash=hash_token(raw),
            expires_at=datetime.now(timezone.utc)
            + timedelta(days=settings.refresh_token_expire_days),
        )
        await self.token_repo.create(token)
        return raw
