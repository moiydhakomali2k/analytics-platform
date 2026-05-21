from typing import Optional
from uuid import UUID

from pydantic import BaseModel, EmailStr, Field

from app.schemas.common import ORMBase


class SignupRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    full_name: str = Field(min_length=1, max_length=255)
    organization_name: str = Field(min_length=1, max_length=255)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int


class UserResponse(ORMBase):
    id: UUID
    email: str
    full_name: str
    is_active: bool


class OrgMembershipResponse(ORMBase):
    organization_id: UUID
    organization_name: str
    organization_slug: str
    role: str


class MeResponse(BaseModel):
    user: UserResponse
    memberships: list[OrgMembershipResponse]
    current_org_id: Optional[UUID] = None


class AcceptInviteRequest(BaseModel):
    token: str
    password: Optional[str] = None
    full_name: Optional[str] = None
