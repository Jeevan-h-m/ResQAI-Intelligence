"""Rule-based earthquake scenario generation for ResQAI Phase 3.

USGS supplies earthquake event measurements and OpenStreetMap supplies facility
locations and named places. Resource quantities and impact-zone demands are
explicitly labelled as planning estimates; neither source provides live
emergency inventory.
"""
from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

from gis.integrations.osm_facilities import (
    build_resources_for_facilities,
    load_osm_facilities,
    load_osm_impact_zones,
)

EARTH_RADIUS_KM = 6371.0

# Transparent prototype rules. These are operational heuristics, not a
# validated earthquake-impact model. Distances are epicentral straight-line km.
IMPACT_RADIUS_BY_MAGNITUDE_KM = (
    (7.0, 50.0),
    (6.0, 35.0),
    (5.0, 20.0),
    (0.0, 10.0),
)
AMBULANCE_BASE_DEMAND = ((7.0, 4), (6.0, 3), (5.0, 2), (0.0, 1))
RESCUE_TEAM_BASE_DEMAND = ((7.0, 3), (6.0, 2), (5.0, 1), (0.0, 0))

# Below this magnitude no emergency demand is generated. It matches the
# Disaster Agent, which labels M < 5.0 events "Continue monitoring".
MIN_DEMAND_MAGNITUDE = 5.0

# Default OSM search radius around the epicentre for facilities and zones.
# Kept modest because the routing network is downloaded to cover all of them.
DEFAULT_FACILITY_SEARCH_RADIUS_M = 10_000
MAX_ZONE_SEARCH_RADIUS_M = 15_000


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Return great-circle distance in kilometres."""
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * EARTH_RADIUS_KM * math.asin(math.sqrt(min(1.0, a)))


def _threshold_value(magnitude: float, rules: tuple[tuple[float, float], ...]) -> float:
    for threshold, value in rules:
        if magnitude >= threshold:
            return value
    return rules[-1][1]


def impact_radius_km(magnitude: float) -> float:
    """Return the heuristic impact radius for a magnitude."""
    return _threshold_value(magnitude, IMPACT_RADIUS_BY_MAGNITUDE_KM)


def _priority(magnitude: float, distance_km: float) -> int:
    """Priority 1-5 from magnitude band plus a near-epicentre bonus.

    Magnitude band: M>=7 -> 4, M>=6 -> 3, M>=5 -> 2, otherwise 1.
    Bonus: +1 within 5 km of the epicentre. A heuristic, not official severity.
    """
    if magnitude >= 7.0:
        band = 4
    elif magnitude >= 6.0:
        band = 3
    elif magnitude >= 5.0:
        band = 2
    else:
        band = 1
    bonus = 1 if distance_km <= 5.0 else 0
    return min(5, band + bonus)


def _distance_multiplier(distance_km: float) -> float:
    if distance_km <= 5.0:
        return 1.5
    if distance_km <= 15.0:
        return 1.2
    return 1.0


def build_disaster_scenario(
    event: Any,
    known_locations: list[dict[str, Any]],
    facilities: list[dict[str, Any]],
    facility_lookup_status: str = "success",
    facility_lookup_error: str | None = None,
    osm_zones: list[dict[str, Any]] | None = None,
    zone_lookup_status: str = "not_requested",
    zone_lookup_error: str | None = None,
    extra_warnings: list[str] | None = None,
    event_selection: str | None = None,
) -> dict[str, Any]:
    """Build the GIS planner payload from one earthquake event and facilities.

    Zone choice, in order: (1) operational disaster zones from ``known_locations``
    inside the magnitude-derived impact radius, (2) named OSM places from
    ``osm_zones`` inside that radius, (3) a single generated epicentre zone so
    the scenario stays routable and explicit.
    """
    get = (lambda key, default=None: event.get(key, default)) if isinstance(event, dict) else (lambda key, default=None: getattr(event, key, default))
    event_id = get("source_event_id", get("event_id"))
    magnitude = get("magnitude")
    latitude, longitude = get("latitude"), get("longitude")
    if not event_id:
        raise ValueError("Earthquake event must have an event ID")
    if magnitude is None:
        raise ValueError("Earthquake magnitude is required for scenario estimation")
    magnitude = float(magnitude)
    latitude, longitude = float(latitude), float(longitude)
    if not math.isfinite(magnitude) or not (-90 <= latitude <= 90) or not (-180 <= longitude <= 180):
        raise ValueError("Earthquake magnitude or coordinates are invalid")

    data_source = get("data_source", "USGS")
    radius_km = impact_radius_km(magnitude)
    warnings: list[str] = list(extra_warnings or [])

    zones: list[dict[str, Any]] = []
    zone_origin = "known_sample_zone"
    for row in known_locations:
        if row.get("location_type") != "disaster_zone" or row.get("status") != "operational":
            continue
        distance = haversine_km(latitude, longitude, float(row["latitude"]), float(row["longitude"]))
        if distance <= radius_km:
            zone = dict(row)
            zone["distance_from_epicenter_km"] = round(distance, 3)
            zones.append(zone)

    if not zones and osm_zones:
        zone_origin = "osm_named_place"
        for row in osm_zones:
            distance = haversine_km(latitude, longitude, float(row["latitude"]), float(row["longitude"]))
            if distance <= radius_km:
                zone = dict(row)
                zone["distance_from_epicenter_km"] = round(distance, 3)
                zone["zone_status"] = "candidate_area"
                zone["is_confirmed_affected_zone"] = False
                zones.append(zone)
        zones.sort(key=lambda z: (z["distance_from_epicenter_km"], z["location_id"]))

    if not zones:
        zone_origin = "generated_epicentre_zone"
        zones = [{
            "location_id": f"ZONE_{event_id}",
            "name": f"Candidate epicentre area — {get('place') or event_id}",
            "location_type": "disaster_zone",
            "latitude": latitude,
            "longitude": longitude,
            "node_id": None,
            "status": "operational",
            "zone_status": "candidate_area",
            "is_confirmed_affected_zone": False,
            "distance_from_epicenter_km": 0.0,
        }]

    facility_locations = []
    for facility in facilities:
        facility_locations.append({
            "location_id": facility["location_id"],
            "name": facility["name"],
            "location_type": facility["location_type"],
            "latitude": float(facility["latitude"]),
            "longitude": float(facility["longitude"]),
            "node_id": None,
            "status": facility.get("status", "operational"),
        })

    resources = build_resources_for_facilities(facilities)

    # Demand is estimated from the event and impact-zone rules, independently
    # of whether OSM returned a matching facility: finding no resource must
    # never be interpreted as zero emergency need.
    requirements: list[dict[str, Any]] = []
    if magnitude < MIN_DEMAND_MAGNITUDE:
        warnings.append(
            f"Magnitude {magnitude:g} is below {MIN_DEMAND_MAGNITUDE:g}: no emergency "
            "resource demand is generated (monitoring level)."
        )
    else:
        for zone in zones:
            distance = float(zone["distance_from_epicenter_km"])
            multiplier = _distance_multiplier(distance)
            priority = _priority(magnitude, distance)
            for resource_type, rules in (
                ("ambulance", AMBULANCE_BASE_DEMAND),
                ("rescue_team", RESCUE_TEAM_BASE_DEMAND),
            ):
                base = int(_threshold_value(magnitude, rules))
                quantity = math.ceil(base * multiplier)
                if quantity <= 0:
                    continue
                requirements.append({
                    "requirement_id": f"REQ_{event_id}_{zone['location_id']}_{resource_type.upper()}",
                    "zone_id": zone["location_id"],
                    "resource_type": resource_type,
                    "required_quantity": quantity,
                    "priority": priority,
                    "quantity_source": "rule_based_estimate",
                })

    if facility_lookup_status != "success":
        warnings.append(
            "OpenStreetMap facility lookup was unavailable; facility locations and assumed resources are omitted. "
            "Demand estimates are still generated independently."
        )
    elif not facility_locations:
        warnings.append(
            "No named OpenStreetMap hospitals or fire stations were found near the epicentre; "
            "no resources are available, so all estimated demand will be unmet."
        )
    if zone_lookup_status == "unavailable":
        warnings.append(
            "OpenStreetMap place lookup was unavailable; a single epicentre zone is used."
        )
    if zone_origin == "generated_epicentre_zone" and requirements:
        warnings.append(
            "The impact zone is the epicentre point itself, not a named place; it is snapped to the nearest road node."
        )

    if data_source == "DRILL":
        earthquake_provenance = "user-supplied scenario drill; not a real earthquake"
    else:
        earthquake_provenance = f"{data_source} event record"

    locations = zones + facility_locations
    return {
        "scenario_id": f"SCENARIO_{event_id}",
        "event": {
            "event_id": str(event_id),
            "data_source": data_source,
            "magnitude": magnitude,
            "place": get("place"),
            "latitude": latitude,
            "longitude": longitude,
            "event_time": str(get("event_time", "")),
        },
        "event_selection": event_selection,
        "impact_model": {
            "type": "documented_rule_based_heuristic",
            "impact_radius_km": radius_km,
            "min_demand_magnitude": MIN_DEMAND_MAGNITUDE,
            "priority_scale": "1 (lowest) to 5 (highest)",
            "resource_quantities": "assumed at OSM facilities; demands are estimated",
            "zone_origin": zone_origin,
        },
        "locations": locations,
        "resources": resources,
        "resource_requirements": requirements,
        "facility_lookup": {
            "status": facility_lookup_status,
            "facilities_found": len(facility_locations),
            "error": facility_lookup_error,
        },
        "zone_lookup": {
            "status": zone_lookup_status,
            "zones_used": len(zones),
            "error": zone_lookup_error,
        },
        "warnings": warnings,
        "provenance": {
            "earthquake": earthquake_provenance,
            "road_network": "OpenStreetMap drivable road network (real geographic topology)",
            "facilities": "OpenStreetMap facility locations (real geographic POIs)",
            "zones": (
                f"{zone_origin} (candidate impact areas; not confirmed ground-truth damage)"
                if zone_origin in {"osm_named_place", "generated_epicentre_zone"}
                else f"{zone_origin} (simulated drill fixture)"
            ),
            "resource_inventory": "assumed; not verified by OSM",
            "demand_and_priority": "rule_based_estimate; not an official impact assessment",
        },
    }


def build_drill_event(latitude: float, longitude: float, magnitude: float) -> dict[str, Any]:
    """Create a clearly labelled hypothetical event for a scenario drill."""
    latitude, longitude, magnitude = float(latitude), float(longitude), float(magnitude)
    if not (-90 <= latitude <= 90) or not (-180 <= longitude <= 180):
        raise ValueError("Drill coordinates are out of range")
    if not math.isfinite(magnitude) or not (0 < magnitude <= 10):
        raise ValueError("Drill magnitude must be between 0 and 10")
    return {
        "source_event_id": f"DRILL_{latitude:.4f}_{longitude:.4f}_M{magnitude:g}",
        "data_source": "DRILL",
        "magnitude": magnitude,
        "place": "Scenario drill (hypothetical event, not a real earthquake)",
        "latitude": latitude,
        "longitude": longitude,
        "event_time": "",
    }


def _select_usgs_event(
    event_id: str | None,
    near: tuple[float, float, float] | None,
) -> tuple[Any, str, list[str]]:
    """Pick one USGS event; return (event, selection_mode, warnings)."""
    from backend.app.services.earthquake_service import get_earthquakes

    earthquakes = get_earthquakes()
    if not earthquakes:
        raise ValueError("USGS returned no valid earthquake events")

    warnings: list[str] = []
    if event_id:
        selected = next((item for item in earthquakes if item.source_event_id == event_id), None)
        if selected is None:
            raise ValueError(f"USGS event {event_id!r} was not found in the current feed")
        mode = "usgs_event_id"
    else:
        pool = earthquakes
        if near is not None:
            near_lat, near_lon, near_radius_km = near
            pool = [
                item for item in earthquakes
                if haversine_km(near_lat, near_lon, item.latitude, item.longitude) <= near_radius_km
            ]
            if not pool:
                raise ValueError(
                    f"No USGS event in the current feed lies within {near_radius_km:g} km "
                    f"of ({near_lat:g}, {near_lon:g})"
                )
            mode = "usgs_highest_magnitude_near_region"
        else:
            mode = "usgs_highest_magnitude_worldwide"
            warnings.append(
                "The event was chosen as the highest-magnitude event worldwide in the USGS feed; "
                "it may be far from any road network or emergency facility. Use event_id, "
                "near_lat/near_lon, or a scenario drill to choose a specific location."
            )
        selected = max(pool, key=lambda item: item.magnitude if item.magnitude is not None else -1)

    if selected.magnitude is None:
        raise ValueError("Selected USGS event has no magnitude")
    return selected, mode, warnings


def build_latest_disaster_scenario(
    event_id: str | None = None,
    data_dir: str | Path = "data/simulated",
    facility_search_radius_m: int = DEFAULT_FACILITY_SEARCH_RADIUS_M,
    drill: dict[str, float] | None = None,
    near: tuple[float, float, float] | None = None,
) -> dict[str, Any]:
    """Build a scenario from a USGS event or a labelled drill.

    ``drill`` is ``{"latitude", "longitude", "magnitude"}``. ``near`` is
    ``(latitude, longitude, radius_km)`` and restricts the USGS choice to a
    region. Without either, the highest-magnitude worldwide event is used.
    """
    if drill is not None:
        selected = build_drill_event(drill["latitude"], drill["longitude"], drill["magnitude"])
        selection_mode, selection_warnings = "drill", []
        latitude, longitude = selected["latitude"], selected["longitude"]
        magnitude = selected["magnitude"]
    else:
        selected, selection_mode, selection_warnings = _select_usgs_event(event_id, near)
        latitude, longitude = selected.latitude, selected.longitude
        magnitude = selected.magnitude

    # Sample disaster zones from data/simulated/locations.json are used ONLY for
    # simulated drills, never for live USGS earthquake scenarios.
    if drill is not None:
        locations_path = Path(data_dir) / "locations.json"
        with locations_path.open("r", encoding="utf-8") as stream:
            known_locations = json.load(stream).get("locations", [])
    else:
        known_locations = []

    facility_lookup_status = "success"
    facility_lookup_error = None
    try:
        facilities = load_osm_facilities(
            latitude,
            longitude,
            radius_m=facility_search_radius_m,
        )
    except Exception:
        # Overpass is a public third-party service and may return 429/502/503
        # during peak load. Preserve the event scenario and demand estimates,
        # but explicitly mark facility data unavailable rather than pretending
        # that an empty result means no facilities exist.
        facilities = []
        facility_lookup_status = "unavailable"
        facility_lookup_error = "OpenStreetMap facility lookup failed."

    # Named OSM places are only needed when no known sample zone is in range.
    radius_km = impact_radius_km(float(magnitude))
    has_known_zone = any(
        row.get("location_type") == "disaster_zone"
        and row.get("status") == "operational"
        and haversine_km(latitude, longitude, float(row["latitude"]), float(row["longitude"])) <= radius_km
        for row in known_locations
    )
    osm_zones: list[dict[str, Any]] = []
    zone_lookup_status = "not_requested"
    zone_lookup_error = None
    if float(magnitude) >= MIN_DEMAND_MAGNITUDE and not has_known_zone:
        try:
            osm_zones = load_osm_impact_zones(
                latitude,
                longitude,
                radius_m=min(int(radius_km * 1000), MAX_ZONE_SEARCH_RADIUS_M, facility_search_radius_m),
            )
            zone_lookup_status = "success"
        except Exception:
            zone_lookup_status = "unavailable"
            zone_lookup_error = "OpenStreetMap place lookup failed."

    return build_disaster_scenario(
        selected,
        known_locations,
        facilities,
        facility_lookup_status=facility_lookup_status,
        facility_lookup_error=facility_lookup_error,
        osm_zones=osm_zones,
        zone_lookup_status=zone_lookup_status,
        zone_lookup_error=zone_lookup_error,
        extra_warnings=selection_warnings,
        event_selection=selection_mode,
    )
