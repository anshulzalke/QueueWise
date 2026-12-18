from datetime import datetime
from typing import Literal
from pydantic import BaseModel, Field, field_validator, model_validator


class ExtraFieldConfig(BaseModel):
    key: str = Field(min_length=1, max_length=50, pattern=r"^[a-zA-Z0-9_]+$")
    label: str = Field(min_length=1, max_length=80)
    type: Literal["text", "number", "tel", "email"] = "text"
    required: bool = False


class FormConfig(BaseModel):
    service_label: str = Field(default="Service", min_length=1, max_length=60)
    show_phone: bool = True
    require_phone: bool = False
    extra_fields: list[ExtraFieldConfig] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_phone_flags_and_keys(self) -> "FormConfig":
        if not self.show_phone:
            self.require_phone = False
        seen: set[str] = set()
        for f in self.extra_fields:
            if f.key in seen:
                raise ValueError(f"Duplicate extra field key: {f.key}")
            seen.add(f.key)
        return self


class BusinessOut(BaseModel):
    model_config = {"from_attributes": True}

    id: int
    name: str
    slug: str
    grace_period_minutes: int
    alert_intervals_json: list[int]
    working_hours_json: dict
    form_config: FormConfig
    max_rejoin_attempts: int
    is_paused: bool
    is_open: bool
    created_at: datetime
    updated_at: datetime


class BusinessUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=150)
    grace_period_minutes: int | None = Field(default=None, ge=1, le=60)
    alert_intervals_json: list[int] | None = None
    working_hours_json: dict[str, str] | None = None
    form_config: FormConfig | None = None
    max_rejoin_attempts: int | None = Field(default=None, ge=0, le=10)
    is_paused: bool | None = None
    is_open: bool | None = None

    @field_validator("alert_intervals_json")
    @classmethod
    def validate_intervals(cls, value: list[int] | None) -> list[int] | None:
        if value is None:
            return None
        unique_sorted = sorted({v for v in value if 1 <= v <= 240}, reverse=True)
        if len(unique_sorted) != len(value):
            raise ValueError("Alert intervals must be unique integers between 1 and 240 minutes")
        return unique_sorted
