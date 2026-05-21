from datetime import datetime
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, EmailStr, Field

from app.schemas.common import ORMBase


class OrganizationResponse(ORMBase):
    id: UUID
    name: str
    slug: str


class OrganizationUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=255)


class MemberResponse(ORMBase):
    id: UUID
    user_id: UUID
    email: str
    full_name: str
    role: str
    joined_at: datetime


class InviteCreate(BaseModel):
    email: EmailStr
    role: str = Field(pattern="^(admin|analyst|viewer)$")


class InviteResponse(ORMBase):
    id: UUID
    email: str
    role: str
    status: str
    expires_at: datetime
    created_at: datetime


class InviteAcceptResponse(BaseModel):
    message: str
    organization_id: UUID
