"""Canonical input-driven GIS disaster planning schemas."""
from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator, model_validator


class DisasterContext(BaseModel):
    """Generic disaster context supporting earthquakes, floods, wildfires, landslides, cyclones, etc."""

    disaster_id: str = Field(..., min_length=1)
    disaster_type: str = Field(default="earthquake", min_length=1)
    disaster_name: str | None = None
    latitude: float = Field(..., ge=-90.0, le=90.0)
    longitude: float = Field(..., ge=-180.0, le=180.0)
    event_time: str | None = None
    severity: str | float | None = None
    data_source: str = Field(default="user_supplied", min_length=1)

    @field_validator("disaster_id", "disaster_type", "data_source")
    @classmethod
    def _strip_non_empty(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("must not be empty")
        return cleaned


class ZoneRequirementInput(BaseModel):
    """Resource requirement for an affected zone."""

    requirement_id: str | None = None
    resource_type: str = Field(..., min_length=1)
    required_quantity: int = Field(..., ge=0)
    priority: int | None = Field(default=None, ge=1)

    @model_validator(mode="before")
    @classmethod
    def _accept_quantity_alias(cls, data: Any) -> Any:
        if isinstance(data, dict) and "required_quantity" not in data and "quantity" in data:
            return {**data, "required_quantity": data["quantity"]}
        return data


class AffectedZoneInput(BaseModel):
    """Arbitrary affected zone with coordinates, priority, and resource demands."""

    zone_id: str = Field(..., min_length=1)
    name: str | None = None
    latitude: float = Field(..., ge=-90.0, le=90.0)
    longitude: float = Field(..., ge=-180.0, le=180.0)
    priority: int = Field(default=1, ge=1)
    affected_population: int | None = Field(default=None, ge=0)
    resource_requirements: list[ZoneRequirementInput] = Field(default_factory=list)
    status: str = Field(default="operational")

    @field_validator("zone_id")
    @classmethod
    def _strip_zone_id(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("zone_id must not be empty")
        return cleaned


class ResourceSupplyInput(BaseModel):
    """Discrete emergency resource unit supply."""

    resource_id: str = Field(..., min_length=1)
    resource_type: str = Field(..., min_length=1)
    quantity: int = Field(..., ge=0)
    availability_status: str = Field(default="available")
    facility_id: str | None = None
    capacity: int | None = Field(default=None, ge=0)
    operational_constraints: dict[str, Any] | list[str] | None = None

    @model_validator(mode="before")
    @classmethod
    def _accept_aliases(cls, data: Any) -> Any:
        if not isinstance(data, dict):
            return data
        normalized = dict(data)
        if "quantity" not in normalized and "available_quantity" in normalized:
            normalized["quantity"] = normalized["available_quantity"]
        if "availability_status" not in normalized and "status" in normalized:
            normalized["availability_status"] = normalized["status"]
        if "facility_id" not in normalized and "location_id" in normalized:
            normalized["facility_id"] = normalized["location_id"]
        return normalized


class FacilityInput(BaseModel):
    """Emergency facility or staging location."""

    facility_id: str = Field(..., min_length=1)
    facility_type: str = Field(default="resource_station", min_length=1)
    name: str | None = None
    latitude: float = Field(..., ge=-90.0, le=90.0)
    longitude: float = Field(..., ge=-180.0, le=180.0)
    operational_status: str = Field(default="operational")
    available_resources: list[ResourceSupplyInput] = Field(default_factory=list)

    @model_validator(mode="before")
    @classmethod
    def _accept_aliases(cls, data: Any) -> Any:
        if not isinstance(data, dict):
            return data
        normalized = dict(data)
        if "facility_id" not in normalized and "location_id" in normalized:
            normalized["facility_id"] = normalized["location_id"]
        if "facility_type" not in normalized and "location_type" in normalized:
            normalized["facility_type"] = normalized["location_type"]
        if "operational_status" not in normalized and "status" in normalized:
            normalized["operational_status"] = normalized["status"]
        return normalized


class GenericDisasterPlanRequest(BaseModel):
    """Location-independent, input-driven GIS disaster planning request."""

    disaster: DisasterContext
    affected_zones: list[AffectedZoneInput] = Field(..., min_length=1)
    facilities: list[FacilityInput] = Field(default_factory=list)
    resources: list[ResourceSupplyInput] = Field(default_factory=list)
    radius_m: int | None = Field(default=None, ge=100, le=50_000)
    max_snap_distance_m: float | None = Field(default=None, gt=0.0)
    use_osm_facility_discovery: bool = False
    # auto: try OpenStreetMap, fall back to an estimated straight-line network if OSM is unreachable.
    # osm: OpenStreetMap only (fail if unavailable).  estimated: never contact OSM.
    routing_mode: Literal["auto", "osm", "estimated"] = "auto"
    estimated_speed_kmh: float = Field(default=30.0, gt=0.0, le=200.0)
    estimated_detour_factor: float = Field(default=1.35, ge=1.0, le=5.0)
