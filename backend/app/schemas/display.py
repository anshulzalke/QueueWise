from datetime import datetime
from pydantic import BaseModel

from app.models.enums import TokenStatus


class DisplayNowServingItem(BaseModel):
    token_number: str
    service_name: str
    counter_name: str | None
    status: TokenStatus


class DisplayUpNextItem(BaseModel):
    token_number: str
    service_name: str
    status: TokenStatus


class DisplayCompletedItem(BaseModel):
    token_number: str
    service_name: str
    counter_name: str | None
    completed_at: datetime | None


class PublicDisplayOut(BaseModel):
    """Read-only waiting-room display payload: strictly excludes names, phones, and DB IDs."""

    business_name: str
    business_slug: str
    is_open: bool
    is_paused: bool
    updated_at: datetime
    now_serving: list[DisplayNowServingItem]
    up_next: list[DisplayUpNextItem]
    recently_completed: list[DisplayCompletedItem]
