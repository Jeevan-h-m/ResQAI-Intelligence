"""Disaster assessment agent and integrated scenario-based assessment builder."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from backend.app.schemas.disaster_assessment import (
    DisasterAssessment,
    IntegratedDisasterAssessment,
)
from backend.app.schemas.earthquake import Earthquake
from digital_twin.builder import build_twin_state
from gis.scenario_builder import (
    build_disaster_scenario,
    build_latest_disaster_scenario,
    impact_radius_km,
)


def _severity_from_magnitude(magnitude: float | None) -> str:
    if magnitude is None:
        return "unknown"
    if magnitude >= 7.0:
        return "critical"
    if magnitude >= 6.0:
        return "high"
    if magnitude >= 5.0:
        return "moderate"
    return "low"


def assess_earthquake(earthquake: Earthquake) -> DisasterAssessment:
    """Analyse one validated earthquake record and return a preliminary assessment."""
    magnitude = earthquake.magnitude

    if magnitude is None:
        assessment = "Insufficient data"
        reason = "Earthquake magnitude is unavailable."
    elif magnitude >= 7.0:
        assessment = "High-priority review"
        reason = "The earthquake has a magnitude of 7.0 or above."
    elif magnitude >= 5.0:
        assessment = "Further impact assessment needed"
        reason = "The magnitude warrants checking for possible impacts."
    else:
        assessment = "Continue monitoring"
        reason = "Review other available information before determining impact."

    return DisasterAssessment(
        event_id=earthquake.source_event_id,
        magnitude=magnitude,
        place=earthquake.place,
        assessment=assessment,
        reason=reason,
        next_action=(
            "Check nearby population, infrastructure, "
            "and available emergency resources."
        ),
        severity=_severity_from_magnitude(magnitude),
        impact_radius_km=impact_radius_km(magnitude) if magnitude is not None else None,
        data_source=earthquake.data_source,
        assessment_timestamp=datetime.now(timezone.utc).isoformat(),
        assessment_status="completed" if magnitude is not None else "insufficient_data",
    )


def assess_all_earthquakes(earthquakes: list[Earthquake]) -> list[DisasterAssessment]:
    """Assess every earthquake record."""
    return [assess_earthquake(eq) for eq in earthquakes]


def rank_earthquakes(assessments: list[DisasterAssessment]) -> list[DisasterAssessment]:
    """Rank earthquake assessments by magnitude, highest first."""
    return sorted(
        assessments,
        key=lambda item: item.magnitude if item.magnitude is not None else -1,
        reverse=True,
    )


def build_integrated_assessment(
    event_id: str | None = None,
    drill: dict[str, Any] | None = None,
    scenario: dict[str, Any] | None = None,
    twin_state: dict[str, Any] | None = None,
) -> IntegratedDisasterAssessment:
    """Build a unified disaster assessment integrating scenario builder, Digital Twin, and Disaster Agent."""
    state = twin_state if twin_state is not None else build_twin_state()

    if scenario is None:
        if drill is not None:
            from gis.scenario_builder import build_drill_event
            drill_event = build_drill_event(
                latitude=float(drill["latitude"]),
                longitude=float(drill["longitude"]),
                magnitude=float(drill["magnitude"]),
            )
            scenario = build_disaster_scenario(
                event=drill_event,
                known_locations=state.get("locations", []),
                facilities=[],
                facility_lookup_status="offline_drill",
            )
        else:
            scenario = build_latest_disaster_scenario(event_id=event_id)

    event_info = scenario.get("event", {})
    mag = event_info.get("magnitude")
    mag_float = float(mag) if mag is not None else None
    radius = (
        float(scenario["impact_radius_km"])
        if scenario.get("impact_radius_km") is not None
        else (impact_radius_km(mag_float) if mag_float is not None else 0.0)
    )

    eq_model = Earthquake(
        data_source=str(event_info.get("data_source") or "SIMULATED_DRILL"),
        source_event_id=str(event_id or event_info.get("event_id") or "UNKNOWN"),
        magnitude=mag_float,
        place=event_info.get("place"),
        latitude=float(event_info.get("latitude", 0.0)),
        longitude=float(event_info.get("longitude", 0.0)),
        depth_km=event_info.get("depth_km"),
        event_time=datetime.now(timezone.utc),
        source_updated_at=None,
        event_status=event_info.get("status"),
        source_url=event_info.get("source_url"),
    )
    prelim = assess_earthquake(eq_model)

    locations = scenario.get("locations") or state.get("locations", [])
    affected_zones = [
        loc for loc in locations
        if loc.get("location_type") == "disaster_zone"
    ]
    zone_distances = {
        str(z["location_id"]): float(z["distance_from_epicenter_km"])
        for z in affected_zones
        if z.get("distance_from_epicenter_km") is not None
    }
    requirements = scenario.get("resource_requirements") or state.get("resource_requirements", [])
    zone_priorities: dict[str, int] = {}
    for req in requirements:
        zid = str(req.get("zone_id", ""))
        prio = int(req.get("priority", 1))
        if zid:
            zone_priorities[zid] = max(zone_priorities.get(zid, 0), prio)

    inventory = scenario.get("resources") or state.get("resources", [])

    return IntegratedDisasterAssessment(
        event_id=eq_model.source_event_id,
        event_location={
            "latitude": eq_model.latitude,
            "longitude": eq_model.longitude,
            "place": eq_model.place,
            "depth_km": eq_model.depth_km,
        },
        magnitude=mag_float,
        severity=prelim.severity,
        impact_radius_km=radius,
        affected_zones=affected_zones,
        zone_distances=zone_distances,
        zone_priorities=zone_priorities,
        resource_requirements=requirements,
        available_inventory=inventory,
        explanation={
            "assessment": prelim.assessment,
            "reason": prelim.reason,
            "next_action": prelim.next_action,
            "methodology": "Rule-based scenario heuristic + Digital Twin inventory (prototype decision support).",
        },
        data_source=eq_model.data_source,
        assessment_timestamp=datetime.now(timezone.utc).isoformat(),
        assessment_status=prelim.assessment_status,
        scenario_id=scenario.get("scenario_id"),
        warnings=list(scenario.get("warnings", [])) + list(state.get("warnings", [])),
    )
