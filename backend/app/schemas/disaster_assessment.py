"""Pydantic schemas for disaster assessment outputs."""
from __future__ import annotations

from typing import Any
from pydantic import BaseModel, Field


class DisasterAssessment(BaseModel):
    event_id: str
    magnitude: float | None
    place: str | None
    assessment: str
    reason: str
    next_action: str
    severity: str = "unknown"
    impact_radius_km: float | None = None
    data_source: str = "USGS"
    assessment_timestamp: str | None = None
    assessment_status: str = "completed"


class IntegratedDisasterAssessment(BaseModel):
    event_id: str
    event_location: dict[str, Any]
    magnitude: float | None
    severity: str
    impact_radius_km: float
    affected_zones: list[dict[str, Any]] = Field(default_factory=list)
    zone_distances: dict[str, float] = Field(default_factory=dict)
    zone_priorities: dict[str, int] = Field(default_factory=dict)
    resource_requirements: list[dict[str, Any]] = Field(default_factory=list)
    available_inventory: list[dict[str, Any]] = Field(default_factory=list)
    explanation: dict[str, Any] = Field(default_factory=dict)
    data_source: str
    assessment_timestamp: str
    assessment_status: str
    scenario_id: str | None = None
    warnings: list[str] = Field(default_factory=list)
