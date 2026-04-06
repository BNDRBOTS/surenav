from __future__ import annotations

from datetime import datetime
from typing import Any, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, HttpUrl, computed_field, field_validator, model_validator

from app.config import settings


VerificationStatus = Literal["pending", "verified", "rejected"]


def normalize_kind(value: str) -> str:
    normalized = value.strip().lower().replace(" ", "_")
    if normalized not in settings.allowed_kinds:
        raise ValueError(f"unsupported kind: {normalized}")
    return normalized


class Coordinate(BaseModel):
    latitude: float = Field(..., ge=-90, le=90)
    longitude: float = Field(..., ge=-180, le=180)


class Bounds(BaseModel):
    south: float = Field(..., ge=-90, le=90)
    west: float = Field(..., ge=-180, le=180)
    north: float = Field(..., ge=-90, le=90)
    east: float = Field(..., ge=-180, le=180)

    @model_validator(mode="after")
    def validate_order(self) -> "Bounds":
        if self.south > self.north:
            raise ValueError("south must be less than or equal to north")
        return self


class SiteInputBase(BaseModel):
    label: str = Field(default="", max_length=200)
    kind: str = Field(..., min_length=2, max_length=64)
    latitude: float = Field(..., ge=-90, le=90)
    longitude: float = Field(..., ge=-180, le=180)
    severity: int = Field(default=3, ge=1, le=5)
    direction_deg: Optional[float] = Field(default=None, ge=0, lt=360)
    radius_m: float = Field(default=75.0, ge=1, le=2000)
    confidence: int = Field(default=3, ge=1, le=5)
    source_url: Optional[HttpUrl] = None
    notes: str = Field(default="", max_length=5000)
    external_ref: Optional[str] = Field(default=None, max_length=255)

    @field_validator("kind")
    @classmethod
    def validate_kind(cls, value: str) -> str:
        return normalize_kind(value)

    @field_validator("label")
    @classmethod
    def normalize_label(cls, value: str) -> str:
        return value.strip()


class SiteCreate(SiteInputBase):
    verification_status: VerificationStatus = "pending"
    active: bool = True


class SiteReportCreate(SiteInputBase):
    pass


class SiteUpdate(BaseModel):
    label: Optional[str] = Field(default=None, max_length=200)
    kind: Optional[str] = Field(default=None, min_length=2, max_length=64)
    latitude: Optional[float] = Field(default=None, ge=-90, le=90)
    longitude: Optional[float] = Field(default=None, ge=-180, le=180)
    severity: Optional[int] = Field(default=None, ge=1, le=5)
    direction_deg: Optional[float] = Field(default=None, ge=0, lt=360)
    radius_m: Optional[float] = Field(default=None, ge=1, le=2000)
    confidence: Optional[int] = Field(default=None, ge=1, le=5)
    verification_status: Optional[VerificationStatus] = None
    active: Optional[bool] = None
    source_url: Optional[HttpUrl] = None
    notes: Optional[str] = Field(default=None, max_length=5000)
    external_ref: Optional[str] = Field(default=None, max_length=255)
    verification_note: Optional[str] = Field(default=None, max_length=5000)

    @field_validator("kind")
    @classmethod
    def validate_kind(cls, value: str | None) -> str | None:
        return normalize_kind(value) if value is not None else None


class SiteModerationUpdate(BaseModel):
    verification_status: VerificationStatus
    verification_note: str = Field(default="", max_length=5000)


class SiteRead(SiteInputBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    verified: bool
    verification_status: VerificationStatus
    verification_note: str = ""
    moderated_at: datetime | None = None
    active: bool
    created_from_import: bool
    created_at: datetime
    updated_at: datetime

    @computed_field
    @property
    def display_status(self) -> str:
        return self.verification_status.replace("_", " ")


class SitesEnvelope(BaseModel):
    items: list[SiteRead]
    total: int


class GeocodeResult(BaseModel):
    label: str
    latitude: float
    longitude: float
    importance: float = 0.0
    source: str = "nominatim"


class GeocodeEnvelope(BaseModel):
    items: list[GeocodeResult]


class RouteRequest(BaseModel):
    origin: Coordinate
    destination: Coordinate
    profile: Literal["fastest", "balanced", "minimum_exposure"] = "balanced"
    avoid_kinds: list[str] = Field(default_factory=list)
    corridor_m: float = Field(default_factory=lambda: settings.default_corridor_m, ge=20, le=1000)
    exposure_radius_m: float = Field(default_factory=lambda: settings.default_exposure_radius_m, ge=10, le=1500)
    max_detour_ratio: float = Field(default=0.35, ge=0, le=2.5)
    include_alternatives: bool = True
    verified_only: bool = False

    @field_validator("avoid_kinds")
    @classmethod
    def validate_kinds(cls, values: list[str]) -> list[str]:
        seen: list[str] = []
        for value in values:
            normalized = normalize_kind(value)
            if normalized not in seen:
                seen.append(normalized)
        return seen


class RouteSummary(BaseModel):
    route_id: str
    label: str
    profile: str
    distance_m: float
    duration_s: float
    exposure_score: float
    encountered_count: int
    geometry: dict[str, Any]
    bounds: Bounds
    warnings: list[str] = Field(default_factory=list)


class RouteResponse(BaseModel):
    routes: list[RouteSummary]
    encountered_sites: list[SiteRead]
    used_cached_graph: bool
    graph_bounds: Bounds


class ImportErrorRow(BaseModel):
    row: int
    reason: str


class ImportResult(BaseModel):
    inserted: int
    updated: int
    skipped: int
    errors: list[ImportErrorRow] = Field(default_factory=list)


class HealthResponse(BaseModel):
    status: str
    default_center: Coordinate
    default_zoom: float
