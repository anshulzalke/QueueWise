from datetime import datetime
from sqlalchemy import Boolean, DateTime, Integer, String, func, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


def default_form_config() -> dict:
    return {
        "service_label": "Service",
        "show_phone": True,
        "require_phone": False,
        "extra_fields": [],
    }


class Business(Base):
    __tablename__ = "businesses"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    slug: Mapped[str] = mapped_column(String(120), unique=True, index=True, nullable=False)
    grace_period_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=5)
    alert_intervals_json: Mapped[list[int]] = mapped_column(
        JSONB,
        nullable=False,
        default=lambda: [30, 15, 5],
    )
    working_hours_json: Mapped[dict] = mapped_column(
        JSONB,
        nullable=False,
        default=dict,
    )
    form_config: Mapped[dict] = mapped_column(
        JSONB,
        nullable=False,
        server_default=text(
            "'{\"service_label\": \"Service\", \"show_phone\": true, \"require_phone\": false, \"extra_fields\": []}'::jsonb"
        ),
        default=default_form_config,
    )
    max_rejoin_attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=2)
    is_paused: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_open: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    users = relationship("User", back_populates="business", cascade="all, delete-orphan")
    services = relationship("Service", back_populates="business", cascade="all, delete-orphan")
    counters = relationship("Counter", back_populates="business", cascade="all, delete-orphan")
    tokens = relationship("QueueToken", back_populates="business", cascade="all, delete-orphan")
