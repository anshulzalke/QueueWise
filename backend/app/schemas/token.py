import uuid
from datetime import datetime
from typing import Any
from pydantic import BaseModel, Field

from app.models.enums import TokenStatus
from app.schemas.business import FormConfig


class PublicServiceSummaryOut(BaseModel):
    id: int
    name: str
    code_prefix: str
    avg_service_minutes: int
    waiting_count: int
    estimated_wait_minutes: int


class PublicBusinessInfoOut(BaseModel):
    name: str
    slug: str
    is_open: bool
    is_paused: bool
    grace_period_minutes: int
    max_rejoin_attempts: int
    working_hours_json: dict
    form_config: FormConfig
    services: list[PublicServiceSummaryOut]


class PublicJoinRequest(BaseModel):
    service_id: int
    customer_name: str = Field(min_length=2, max_length=120)
    customer_phone: str | None = Field(default=None, max_length=30)
    customer_meta: dict[str, Any] = Field(default_factory=dict)


class WalkInCreateRequest(BaseModel):
    service_id: int
    customer_name: str = Field(min_length=2, max_length=120)
    customer_phone: str | None = Field(default=None, max_length=30)
    customer_meta: dict[str, Any] = Field(default_factory=dict)
    priority_level: int = Field(default=0, ge=0, le=10)
    mark_arrived: bool = True


class CustomerActionRequest(BaseModel):
    action: str = Field(pattern="^(on_the_way|arrived|cancel)$")
    expected_version: int | None = None


class CallNextRequest(BaseModel):
    counter_id: int


class StaffTransitionRequest(BaseModel):
    to_status: TokenStatus
    counter_id: int | None = None
    note: str | None = Field(default=None, max_length=300)
    expected_version: int | None = None


class QueueEventPublicOut(BaseModel):
    from_status: TokenStatus | None
    to_status: TokenStatus
    note: str | None
    created_at: datetime


class PublicTokenOut(BaseModel):
    """Public tracking representation: omits internal DB IDs and customer phone numbers."""

    public_tracking_id: uuid.UUID
    token_number: str
    status: TokenStatus
    business_name: str
    business_slug: str
    is_paused: bool
    is_open: bool
    service_name: str
    counter_name: str | None
    customer_first_name: str
    queue_ahead_count: int
    estimated_wait_minutes: int
    eta_window_min: int
    eta_window_max: int
    last_updated_at: datetime
    called_at: datetime | None
    grace_expires_at: datetime | None
    rejoin_count: int
    max_rejoin_attempts: int
    can_rejoin: bool
    version: int
    created_at: datetime
    events: list[QueueEventPublicOut] = []


class StaffTokenOut(BaseModel):
    id: int
    business_id: int
    service_id: int
    service_name: str
    service_prefix: str
    counter_id: int | None
    counter_name: str | None
    token_number: str
    public_tracking_id: uuid.UUID
    customer_name: str
    customer_phone: str | None
    customer_meta: dict[str, Any] = Field(default_factory=dict)
    status: TokenStatus
    priority_level: int
    rejoin_count: int
    is_walk_in: bool
    called_at: datetime | None
    grace_expires_at: datetime | None
    started_at: datetime | None
    completed_at: datetime | None
    version: int
    created_at: datetime
    updated_at: datetime
    queue_ahead_count: int = 0
    estimated_wait_minutes: int = 0
