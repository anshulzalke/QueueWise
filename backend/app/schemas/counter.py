from datetime import datetime
from pydantic import BaseModel, Field


class CounterCreateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    service_id: int | None = None
    assigned_staff_id: int | None = None
    is_active: bool = True


class CounterUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    service_id: int | None = None
    assigned_staff_id: int | None = None
    is_active: bool | None = None


class CounterOut(BaseModel):
    model_config = {"from_attributes": True}

    id: int
    business_id: int
    name: str
    service_id: int | None
    assigned_staff_id: int | None
    is_active: bool
    created_at: datetime
    updated_at: datetime
