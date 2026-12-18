from datetime import datetime
from pydantic import BaseModel, Field, field_validator


class ServiceCreateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    code_prefix: str = Field(min_length=1, max_length=10)
    avg_service_minutes: int = Field(default=10, ge=1, le=240)
    is_active: bool = True

    @field_validator("code_prefix")
    @classmethod
    def normalize_prefix(cls, value: str) -> str:
        cleaned = value.strip().upper()
        if not cleaned.isalnum():
            raise ValueError("code_prefix must be alphanumeric")
        return cleaned


class ServiceUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=120)
    code_prefix: str | None = Field(default=None, min_length=1, max_length=10)
    avg_service_minutes: int | None = Field(default=None, ge=1, le=240)
    is_active: bool | None = None

    @field_validator("code_prefix")
    @classmethod
    def normalize_prefix(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip().upper()
        if not cleaned.isalnum():
            raise ValueError("code_prefix must be alphanumeric")
        return cleaned


class ServiceOut(BaseModel):
    model_config = {"from_attributes": True}

    id: int
    business_id: int
    name: str
    code_prefix: str
    avg_service_minutes: int
    is_active: bool
    created_at: datetime
    updated_at: datetime
