"""Validation and normalisation for user-supplied disaster-zone planning input.

``validate_generic_input`` never raises: it returns a report with ``errors``
(the plan cannot run) and ``warnings`` (the plan runs but something looks
wrong, e.g. demand for a resource nobody stocks).
"""
from __future__ import annotations

import re
from math import ceil
from typing import Any

from pydantic import ValidationError

from gis.integrations.location_mapper import haversine_distance_m

OPERATIONAL_STATUSES = {"operational", "active", "open", "ok", "online", "functional"}
AVAILABLE_STATUSES = {"available", "active", "ready", "in_stock", "operational", "ok"}
MAX_ROUTING_RADIUS_M = 15_000  # keep in sync with routing_client.MAX_SCENARIO_ROUTING_RADIUS_M


def normalize_resource_type(value: Any) -> str:
    """'Water Tanker ' / 'water-tanker' -> 'water_tanker' so supply and demand match."""
    return re.sub(r"[^a-z0-9]+", "_", str(value).strip().lower()).strip("_")


def normalize_location_status(value: Any) -> str:
    text = str(value or "operational").strip().lower()
    return "operational" if text in OPERATIONAL_STATUSES else text


def normalize_availability_status(value: Any) -> str:
    text = str(value or "available").strip().lower()
    return "available" if text in AVAILABLE_STATUSES else text


def _issue(code: str, message: str, path: str = "") -> dict[str, str]:
    return {"code": code, "path": path, "message": message}


def validate_generic_input(payload: Any) -> dict[str, Any]:
    """Return {valid, errors, warnings, stats} for a GenericDisasterPlanRequest-shaped dict."""
    from backend.app.schemas.gis_planning import GenericDisasterPlanRequest

    errors: list[dict[str, str]] = []
    warnings: list[dict[str, str]] = []

    if not isinstance(payload, dict):
        return {"valid": False, "errors": [_issue("bad_payload", "Input must be a JSON object")],
                "warnings": [], "stats": {}}

    try:
        req = GenericDisasterPlanRequest.model_validate(payload)
    except ValidationError as exc:
        for err in exc.errors():
            path = ".".join(str(p) for p in err["loc"])
            errors.append(_issue("schema", err["msg"], path))
        return {"valid": False, "errors": errors, "warnings": warnings, "stats": {}}

    zone_ids = [z.zone_id for z in req.affected_zones]
    facility_ids = [f.facility_id for f in req.facilities]
    for label, ids in (("zone_id", zone_ids), ("facility_id", facility_ids)):
        for dup in sorted({i for i in ids if ids.count(i) > 1}):
            errors.append(_issue("duplicate_id", f"Duplicate {label} '{dup}'", label))
    for clash in sorted(set(zone_ids) & set(facility_ids)):
        errors.append(_issue("id_clash", f"'{clash}' is used as both a zone and a facility id; ids must be unique", clash))

    resources = [(r, f.facility_id) for f in req.facilities for r in f.available_resources]
    for r in req.resources:
        if not r.facility_id:
            errors.append(_issue("resource_no_facility", f"Resource '{r.resource_id}' needs facility_id", r.resource_id))
        elif r.facility_id not in facility_ids:
            errors.append(_issue("unknown_facility",
                                 f"Resource '{r.resource_id}' references unknown facility '{r.facility_id}'", r.resource_id))
        resources.append((r, r.facility_id))
    rids = [r.resource_id for r, _ in resources]
    for dup in sorted({i for i in rids if rids.count(i) > 1}):
        errors.append(_issue("duplicate_id", f"Duplicate resource_id '{dup}'", dup))

    if not req.facilities and not req.use_osm_facility_discovery:
        errors.append(_issue("no_facilities",
                             "No facilities supplied. Add at least one facility with stock, or enable OSM facility discovery."))

    # Status vocabulary
    for z in req.affected_zones:
        s = normalize_location_status(z.status)
        if s != "operational":
            warnings.append(_issue("zone_not_operational", f"Zone '{z.zone_id}' has status '{z.status}' and will be skipped", z.zone_id))
    for f in req.facilities:
        s = normalize_location_status(f.operational_status)
        if s != "operational":
            warnings.append(_issue("facility_not_operational",
                                   f"Facility '{f.facility_id}' has status '{f.operational_status}'; its stock will not be used", f.facility_id))
    for r, fid in resources:
        if normalize_availability_status(r.availability_status) != "available":
            warnings.append(_issue("resource_unavailable",
                                   f"Resource '{r.resource_id}' status '{r.availability_status}' - it will not be allocated", r.resource_id))

    # Supply vs demand per resource type
    supply: dict[str, int] = {}
    for r, _ in resources:
        if normalize_availability_status(r.availability_status) == "available":
            t = normalize_resource_type(r.resource_type)
            supply[t] = supply.get(t, 0) + r.quantity
    demand: dict[str, int] = {}
    for z in req.affected_zones:
        if not z.resource_requirements:
            warnings.append(_issue("zone_no_requirements", f"Zone '{z.zone_id}' has no resource requirements", z.zone_id))
        for q in z.resource_requirements:
            t = normalize_resource_type(q.resource_type)
            demand[t] = demand.get(t, 0) + q.required_quantity
    for t, need in sorted(demand.items()):
        have = supply.get(t, 0)
        if have == 0 and need > 0:
            warnings.append(_issue("no_supply", f"Demand for '{t}' ({need}) but no facility stocks it", t))
        elif have < need:
            warnings.append(_issue("shortfall", f"Demand for '{t}' is {need} but only {have} available; {need - have} will be unmet", t))
    for t in sorted(set(supply) - set(demand)):
        warnings.append(_issue("unused_supply", f"Facilities stock '{t}' but no zone requests it", t))

    # Geography
    coords = [(z.zone_id, z.latitude, z.longitude) for z in req.affected_zones] + \
             [(f.facility_id, f.latitude, f.longitude) for f in req.facilities]
    for ident, lat, lon in coords:
        if lat == 0 and lon == 0:
            warnings.append(_issue("null_island", f"'{ident}' is at (0, 0) - missing coordinates?", ident))
    if coords:
        c_lat = sum(c[1] for c in coords) / len(coords)
        c_lon = sum(c[2] for c in coords) / len(coords)
        far = max(haversine_distance_m(c_lat, c_lon, c[1], c[2]) for c in coords)
        if ceil(far + 1000) > MAX_ROUTING_RADIUS_M and req.radius_m is None:
            warnings.append(_issue("wide_area",
                                   f"Locations span ~{far / 1000:.0f} km from their centre; OSM routing is capped at "
                                   f"{MAX_ROUTING_RADIUS_M / 1000:.0f} km so distant places may be unreachable "
                                   "(use routing_mode 'estimated' for wide areas)."))

    stats = {
        "zones": len(zone_ids),
        "facilities": len(facility_ids),
        "resource_rows": len(resources),
        "total_demand": sum(demand.values()),
        "total_supply": sum(supply.values()),
    }
    return {"valid": not errors, "errors": errors, "warnings": warnings, "stats": stats}
