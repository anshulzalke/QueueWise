import re
from datetime import datetime
from pydantic import BaseModel, EmailStr, Field, field_validator

from app.models.enums import UserRole


class RegisterBusinessRequest(BaseModel):
    business_name: str = Field(min_length=2, max_length=150)
    business_slug: str | None = Field(default=None, min_length=2, max_length=120)
    owner_name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)

    @field_validator("business_slug")
    @classmethod
    def validate_slug(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip().lower()
        if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", cleaned):
            raise ValueError("Slug must contain lowercase letters, numbers, and hyphens only")
        return cleaned


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class StaffCreateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    role: UserRole = UserRole.STAFF


class StaffUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=120)
    role: UserRole | None = None
    is_active: bool | None = None


class UserOut(BaseModel):
    model_config = {"from_attributes": True}

    id: int
    business_id: int
    name: str
    email: EmailStr
    role: UserRole
    is_active: bool
    created_at: datetime


class BusinessSummaryOut(BaseModel):
    model_config = {"from_attributes": True}

    id: int
    name: str
    slug: str
    is_paused: bool
    is_open: bool


class AuthTokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut
    business: BusinessSummaryOut
