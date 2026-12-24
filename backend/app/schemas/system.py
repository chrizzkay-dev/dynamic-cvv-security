import uuid
from datetime import datetime
from typing import Literal

from pydantic import Field, field_validator

from app.schemas.base import Input, Output


class SimulationSettings(Input):
    default_ttl_hours: int = 1
    max_failed_attempts: int = Field(default=5, ge=3, le=10)
    registration_enabled: bool = True

    @field_validator("default_ttl_hours")
    @classmethod
    def allowed_ttl(cls, value: int) -> int:
        if value not in (1, 2, 6, 12, 18):
            raise ValueError("Vigencia no permitida: use 1, 2, 6, 12 o 18 horas.")
        return value


class EventResponse(Output):
    id: uuid.UUID
    card_alias: str | None
    event_type: str
    event_status: Literal["success", "rejected", "info"]
    detail: str | None
    request_id: str
    environment: str
    created_at: datetime


class AdminEventResponse(EventResponse):
    user_id: uuid.UUID | None
    username: str | None = None


class EventPage(Output):
    items: list[EventResponse]
    total: int
    page: int
    page_size: int


class AdminEventPage(Output):
    items: list[AdminEventResponse]
    total: int
    page: int
    page_size: int


class UsageStats(Output):
    total_cards: int
    codes_generated: int
    codes_active: int
    codes_accepted: int
    codes_expired: int
    validations_rejected: int


class ProviderInfo(Output):
    name: str
    label: str
    status: Literal["active", "mock", "ready", "misconfigured", "disabled", "reserved"]
    detail: str


class EnvironmentResponse(Output):
    operating_mode: Literal["simulation", "visa_sandbox"]
    banner: str
    providers: list[ProviderInfo]


class DashboardResponse(Output):
    stats: UsageStats
    recent_events: list[EventResponse]
    environment: EnvironmentResponse


class AdminOverview(Output):
    users_total: int
    users_active: int
    users_with_mfa: int
    stats: UsageStats


class UserStatusUpdate(Input):
    status: Literal["active", "disabled"]


class HealthResponse(Output):
    status: Literal["ok", "degraded"]
    database: Literal["ok", "error"]
