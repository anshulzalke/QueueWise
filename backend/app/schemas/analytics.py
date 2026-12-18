from pydantic import BaseModel


class DailyVolumePoint(BaseModel):
    date: str
    total: int
    completed: int
    no_show: int
    cancelled: int


class PeakHourPoint(BaseModel):
    hour_label: str
    count: int


class ServiceBreakdownPoint(BaseModel):
    service_name: str
    code_prefix: str
    total: int
    completed: int
    no_show: int


class AnalyticsSummaryOut(BaseModel):
    days: int
    total_tokens: int
    completed_tokens: int
    no_show_tokens: int
    cancelled_tokens: int
    active_tokens: int
    no_show_rate_percent: float
    avg_wait_minutes: float
    avg_service_minutes: float
    daily_volume: list[DailyVolumePoint]
    peak_hours: list[PeakHourPoint]
    by_service: list[ServiceBreakdownPoint]
