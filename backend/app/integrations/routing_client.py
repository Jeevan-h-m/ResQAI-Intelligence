"""Backend adapter for ResQAI GIS response planning."""

import json
from math import ceil
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from backend.app.schemas.gis_planning import GenericDisasterPlanRequest
from gis.integrations.location_mapper import haversine_distance_m
from gis.integrations.osm_facilities import load_osm_facilities, load_osm_impact_zones
from gis.estimated_network import build_estimated_network
from gis.input_validation import (
    normalize_availability_status,
    normalize_location_status,
    normalize_resource_type,
)
from gis.plan_summary import summarize_plan
from gis.resqai_planner import (
    build_response_plan,
    build_osm_response_plan,
)
from gis.scenario_builder import (
    DEFAULT_FACILITY_SEARCH_RADIUS_M,
    MAX_ZONE_SEARCH_RADIUS_M,
    build_disaster_scenario,
    impact_radius_km,
)

from digital_twin.osm_closures import load_osm_closures

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent.parent
TEST_DATASETS_DIR = PROJECT_ROOT / "test_datasets"
LOCAL_LOCATIONS_PROXIMITY_M = 50_000.0

# Upper bound for the OSM download radius of a generated scenario. Larger
# areas make the Overpass download, graph conversion and A* too slow.
MAX_SCENARIO_ROUTING_RADIUS_M = 15_000

# A scenario location farther than this from the nearest road node is
# rejected instead of being silently snapped onto an unrelated road.
SCENARIO_MAX_SNAP_DISTANCE_M = 2_000.0


def _scenario_routing_radius_m(payload: dict[str, Any]) -> int:
    """Cover all scenario locations plus a 1 km road-network margin.

    OSMnx graph_from_point uses a radial distance. The default 1.5 km GIS
    radius is suitable for the original demo dataset but not for earthquake
    scenarios whose facilities/zones may be tens of kilometres apart.
    """
    locations = payload.get("locations")
    if not isinstance(locations, list) or not locations:
        raise ValueError("Scenario payload must contain non-empty locations")

    coordinates = []
    for row in locations:
        try:
            lat, lon = float(row["latitude"]), float(row["longitude"])
        except (KeyError, TypeError, ValueError):
            raise ValueError("Every scenario location needs valid coordinates") from None
        if not (-90 <= lat <= 90 and -180 <= lon <= 180):
            raise ValueError("Scenario location coordinates are out of range")
        coordinates.append((lat, lon))

    center_lat = sum(p[0] for p in coordinates) / len(coordinates)
    center_lon = sum(p[1] for p in coordinates) / len(coordinates)
    farthest_m = max(
        haversine_distance_m(center_lat, center_lon, lat, lon)
        for lat, lon in coordinates
    )
    radius_m = max(1500, ceil(farthest_m + 1000))
    if radius_m > MAX_SCENARIO_ROUTING_RADIUS_M:
        raise ValueError(
            f"Scenario locations span a {radius_m} m routing radius, above the "
            f"{MAX_SCENARIO_ROUTING_RADIUS_M} m limit. Use a smaller facility "
            "search radius or choose an event closer to emergency facilities."
        )
    return radius_m


def create_simulated_plan(
    payload: dict[str, Any] | None = None,
) -> dict[str, Any]:
    return build_response_plan(unified_payload=payload)


def _find_configured_test_dataset(event_id: str) -> tuple[Path, dict[str, Any]] | None:
    """Discover a configured test dataset under test_datasets/ or data/ matching event_id."""
    search_roots = (TEST_DATASETS_DIR, PROJECT_ROOT / "data")
    for root_dir in search_roots:
        if not root_dir.exists():
            continue
        for candidate_dir in sorted(root_dir.iterdir()):
            if not candidate_dir.is_dir():
                continue
            ctx_path = candidate_dir / "event_context.json"
            if not ctx_path.exists():
                continue
            try:
                with ctx_path.open("r", encoding="utf-8") as f:
                    ctx = json.load(f)
            except Exception:
                continue
            ctx_id = str(ctx.get("source_event_id") or ctx.get("event_id") or "").strip()
            if ctx_id == event_id:
                return candidate_dir, ctx
    return None


def _unwrap_dataset_list(raw: Any, key: str, source_path: Path) -> list[dict[str, Any]]:
    """Extract a validated list of records from either `[...]` or `{key: [...]}` JSON."""
    if isinstance(raw, dict):
        if key not in raw:
            raise ValueError(f"Test dataset {source_path.name} is missing '{key}' list")
        raw = raw[key]
    if not isinstance(raw, list):
        raise ValueError(f"Test dataset {source_path.name} '{key}' must be a list")
    for idx, item in enumerate(raw):
        if not isinstance(item, dict):
            raise ValueError(f"Test dataset {source_path.name} '{key}[{idx}]' must be an object")
    return raw


def _load_configured_test_dataset(dataset_dir: Path) -> dict[str, Any]:
    """Load synthetic facilities, resources, and demands from a configured test dataset (no synthetic roads)."""
    loc_path = dataset_dir / "locations.json"
    res_path = dataset_dir / "resources.json"
    req_path = dataset_dir / "resource_requirements.json"

    with loc_path.open("r", encoding="utf-8") as f:
        locations = _unwrap_dataset_list(json.load(f), "locations", loc_path)
    with res_path.open("r", encoding="utf-8") as f:
        raw_resources = _unwrap_dataset_list(json.load(f), "resources", res_path)
    with req_path.open("r", encoding="utf-8") as f:
        raw_demands = _unwrap_dataset_list(json.load(f), "resource_requirements", req_path)

    resources: list[dict[str, Any]] = []
    for row in raw_resources:
        item = dict(row)
        if "available_quantity" not in item and "quantity" in item:
            item["available_quantity"] = item["quantity"]
        resources.append(item)

    resource_requirements: list[dict[str, Any]] = []
    for row in raw_demands:
        item = dict(row)
        if "required_quantity" not in item and "quantity" in item:
            item["required_quantity"] = item["quantity"]
        resource_requirements.append(item)

    return {
        "locations": locations,
        "resources": resources,
        "resource_requirements": resource_requirements,
    }


def _locations_match_event_region(
    locations: list[dict[str, Any]] | None,
    ev_lat: float,
    ev_lon: float,
    max_distance_m: float = LOCAL_LOCATIONS_PROXIMITY_M,
) -> bool:
    """Return True if supplied locations are geographically near the selected event."""
    if not isinstance(locations, list) or not locations:
        return False
    for loc in locations:
        try:
            lat = float(loc["latitude"])
            lon = float(loc["longitude"])
        except (KeyError, TypeError, ValueError):
            continue
        if haversine_distance_m(ev_lat, ev_lon, lat, lon) <= max_distance_m:
            return True
    return False


def _resolve_selected_event_payload(
    payload: dict[str, Any],
    selected_event: dict[str, Any],
) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
    """Build location-independent planning inputs and planner kwargs from any selected earthquake."""
    if not isinstance(selected_event, dict):
        raise ValueError("selected_event must be an object")

    event_id = str(
        selected_event.get("source_event_id") or selected_event.get("event_id") or ""
    ).strip()
    if not event_id:
        raise ValueError("selected_event must include event_id or source_event_id")

    try:
        ev_lat = float(selected_event["latitude"])
        ev_lon = float(selected_event["longitude"])
    except (KeyError, TypeError, ValueError) as exc:
        raise ValueError("selected_event must include valid latitude and longitude") from exc

    if not (-90 <= ev_lat <= 90 and -180 <= ev_lon <= 180):
        raise ValueError("selected_event coordinates are out of range")

    event_meta = {
        "event_id": event_id,
        "source_event_id": event_id,
        "latitude": ev_lat,
        "longitude": ev_lon,
        "magnitude": selected_event.get("magnitude"),
        "place": selected_event.get("place"),
        "event_time": selected_event.get("event_time"),
        "data_source": selected_event.get("data_source") or "USGS",
    }

    # 1. Data-driven configured test dataset lookup (no hardcoded event IDs).
    matched_dataset = _find_configured_test_dataset(event_id)
    if matched_dataset is not None:
        dataset_dir, _ctx = matched_dataset
        dataset = _load_configured_test_dataset(dataset_dir)
        try:
            rel_dir = str(dataset_dir.relative_to(PROJECT_ROOT)).replace("\\", "/")
        except ValueError:
            rel_dir = dataset_dir.name
        resolved_payload = {
            **payload,
            "locations": dataset["locations"],
            "resources": dataset["resources"],
            "resource_requirements": dataset["resource_requirements"],
            "selected_event": event_meta,
        }
        try:
            dataset_radius_m = _scenario_routing_radius_m(resolved_payload)
        except ValueError:
            dataset_radius_m = MAX_SCENARIO_ROUTING_RADIUS_M
        extra_meta = {
            "selected_event": event_meta,
            "dataset_source": rel_dir,
            "provenance": {
                "earthquake_event": f"{event_meta['data_source']} event metadata ({event_id})",
                "road_network": "OpenStreetMap drivable road network",
                "facilities_and_zones": f"Configured synthetic test dataset ({rel_dir}/)",
                "resource_inventory": "Synthetic test inventory (not verified)",
                "demand": "Synthetic test demand (not official damage)",
            },
        }
        return resolved_payload, {
            "radius_m": dataset_radius_m,
            "max_snap_distance_m": SCENARIO_MAX_SNAP_DISTANCE_M,
            "mark_unreachable_out_of_range": True,
        }, extra_meta

    # 2. If this is an explicit drill/simulated event and the caller supplied locations
    #    that actually lie in the event's geographic region, reuse those drill locations.
    is_drill = str(event_meta["data_source"]).upper() in {"DRILL", "SIMULATED_DRILL"}
    if is_drill and _locations_match_event_region(payload.get("locations"), ev_lat, ev_lon):
        extra_meta = {
            "selected_event": event_meta,
            "dataset_source": "digital_twin",
            "provenance": {
                "earthquake_event": f"{event_meta['data_source']} event ({event_id})",
                "road_network": "OpenStreetMap drivable road network",
                "facilities_and_zones": "Digital Twin simulated drill locations",
                "resource_inventory": "Digital Twin simulated inventory",
                "demand": "Digital Twin / rule-based demand",
            },
        }
        return payload, {
            "max_snap_distance_m": SCENARIO_MAX_SNAP_DISTANCE_M,
            "mark_unreachable_out_of_range": True,
        }, extra_meta

    # 3. General data-driven workflow for ANY selected earthquake worldwide:
    #    Query OSM facilities & candidate places around (ev_lat, ev_lon) and route on OSM roads.
    if event_meta["magnitude"] is None:
        raise ValueError(
            f"Selected event {event_id} is missing magnitude; cannot estimate impact radius."
        )
    magnitude = float(event_meta["magnitude"])

    facility_status = "success"
    facility_error = None
    try:
        facilities = load_osm_facilities(ev_lat, ev_lon, radius_m=DEFAULT_FACILITY_SEARCH_RADIUS_M)
    except Exception as exc:
        facilities = []
        facility_status = "unavailable"
        facility_error = f"{type(exc).__name__}: {exc}"

    radius_km = impact_radius_km(magnitude)
    osm_zones: list[dict[str, Any]] = []
    zone_status = "not_requested"
    zone_error = None
    try:
        osm_zones = load_osm_impact_zones(
            ev_lat,
            ev_lon,
            radius_m=min(int(radius_km * 1000), MAX_ZONE_SEARCH_RADIUS_M, DEFAULT_FACILITY_SEARCH_RADIUS_M),
        )
        zone_status = "success"
    except Exception as exc:
        zone_status = "unavailable"
        zone_error = f"{type(exc).__name__}: {exc}"

    scenario = build_disaster_scenario(
        event=event_meta,
        known_locations=[],
        facilities=facilities,
        facility_lookup_status=facility_status,
        facility_lookup_error=facility_error,
        osm_zones=osm_zones,
        zone_lookup_status=zone_status,
        zone_lookup_error=zone_error,
        event_selection="selected_event",
    )
    resolved_payload = {
        **scenario,
        "selected_event": event_meta,
    }
    try:
        computed_radius = _scenario_routing_radius_m(scenario)
    except ValueError:
        computed_radius = MAX_SCENARIO_ROUTING_RADIUS_M

    extra_meta = {
        "selected_event": event_meta,
        "dataset_source": "osm_dynamic_scenario",
        "provenance": scenario.get("provenance"),
        "facility_lookup": scenario.get("facility_lookup"),
        "zone_lookup": scenario.get("zone_lookup"),
        "warnings": scenario.get("warnings", []),
    }
    return (
        resolved_payload,
        {
            "radius_m": computed_radius,
            "max_snap_distance_m": SCENARIO_MAX_SNAP_DISTANCE_M,
            "mark_unreachable_out_of_range": True,
        },
        extra_meta,
    )


def _validate_osm_plan_payload(payload: dict[str, Any]) -> None:
    """Validate that locations, resources, and resource_requirements match expected schemas."""
    locations = payload.get("locations")
    if not isinstance(locations, list):
        raise ValueError("'locations' must be a list")
    for idx, loc in enumerate(locations):
        if not isinstance(loc, dict):
            raise ValueError(f"'locations[{idx}]' must be an object")
        try:
            lat = float(loc["latitude"])
            lon = float(loc["longitude"])
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError(
                f"'locations[{idx}]' ({loc.get('location_id')}) must have valid latitude and longitude"
            ) from exc
        if not (-90 <= lat <= 90 and -180 <= lon <= 180):
            raise ValueError(f"'locations[{idx}]' coordinates are out of range")

    if "resources" in payload:
        resources = payload.get("resources")
        if not isinstance(resources, list):
            raise ValueError("'resources' must be a list")
        for idx, res in enumerate(resources):
            if not isinstance(res, dict):
                raise ValueError(f"'resources[{idx}]' must be an object")

    if "resource_requirements" in payload:
        requirements = payload.get("resource_requirements")
        if not isinstance(requirements, list):
            raise ValueError("'resource_requirements' must be a list")
        for idx, req in enumerate(requirements):
            if not isinstance(req, dict):
                raise ValueError(f"'resource_requirements[{idx}]' must be an object")


def _compute_dynamic_radius_m(
    locations: list[dict[str, Any]],
    fallback_m: int = 1500,
    max_radius_m: int = MAX_SCENARIO_ROUTING_RADIUS_M,
) -> int:
    """Compute an OSM network download radius covering the supplied locations."""
    if not locations:
        return fallback_m
    coords = [(float(loc["latitude"]), float(loc["longitude"])) for loc in locations]
    c_lat = sum(p[0] for p in coords) / len(coords)
    c_lon = sum(p[1] for p in coords) / len(coords)
    farthest_m = max(haversine_distance_m(c_lat, c_lon, lat, lon) for lat, lon in coords)
    return min(max_radius_m, max(fallback_m, ceil(farthest_m + 1000)))


def _resolve_generic_disaster_plan_request(
    payload: dict[str, Any],
) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
    """Normalize a GenericDisasterPlanRequest into canonical GIS planner inputs."""
    try:
        req = GenericDisasterPlanRequest.model_validate(payload)
    except ValidationError as exc:
        raise ValueError(f"Invalid disaster planning input: {exc}") from exc

    locations: list[dict[str, Any]] = []
    requirements: list[dict[str, Any]] = []
    resources: list[dict[str, Any]] = []
    warnings: list[str] = []

    for zone in req.affected_zones:
        locations.append({
            "location_id": zone.zone_id,
            "name": zone.name or zone.zone_id,
            "location_type": "disaster_zone",
            "latitude": zone.latitude,
            "longitude": zone.longitude,
            "node_id": None,
            "status": normalize_location_status(zone.status),
            "priority": zone.priority,
            "affected_population": zone.affected_population,
        })
        for idx, req_item in enumerate(zone.resource_requirements):
            if req_item.required_quantity <= 0:
                continue
            requirements.append({
                "requirement_id": req_item.requirement_id or f"REQ_{zone.zone_id}_{idx}_{req_item.resource_type.upper()}",
                "zone_id": zone.zone_id,
                "resource_type": normalize_resource_type(req_item.resource_type),
                "required_quantity": req_item.required_quantity,
                "priority": req_item.priority if req_item.priority is not None else zone.priority,
            })

    facility_provenance = "none_supplied"
    if req.facilities:
        facility_provenance = "user_supplied"
        for fac in req.facilities:
            locations.append({
                "location_id": fac.facility_id,
                "name": fac.name or fac.facility_id,
                "location_type": fac.facility_type,
                "latitude": fac.latitude,
                "longitude": fac.longitude,
                "node_id": None,
                "status": normalize_location_status(fac.operational_status),
            })
            for res in fac.available_resources:
                resources.append({
                    "resource_id": res.resource_id,
                    "resource_type": normalize_resource_type(res.resource_type),
                    "location_id": res.facility_id or fac.facility_id,
                    "available_quantity": res.quantity,
                    "status": normalize_availability_status(res.availability_status),
                    "capacity": res.capacity,
                    "operational_constraints": res.operational_constraints,
                })
    elif req.use_osm_facility_discovery:
        try:
            discovered = load_osm_facilities(
                req.disaster.latitude,
                req.disaster.longitude,
                radius_m=DEFAULT_FACILITY_SEARCH_RADIUS_M,
            )
            locations.extend(discovered)
            facility_provenance = "osm_discovered (locations only; inventory not verified by OSM)"
            warnings.append(
                "OSM facility discovery returned geographic locations only; no verified real-world resource inventory was supplied."
            )
        except Exception as exc:
            facility_provenance = "unavailable"
            warnings.append(f"OSM facility lookup failed: {type(exc).__name__}: {exc}")

    for res in req.resources:
        if not res.facility_id:
            raise ValueError(f"Resource {res.resource_id} must specify facility_id or location_id")
        resources.append({
            "resource_id": res.resource_id,
            "resource_type": normalize_resource_type(res.resource_type),
            "location_id": res.facility_id,
            "available_quantity": res.quantity,
            "status": normalize_availability_status(res.availability_status),
            "capacity": res.capacity,
            "operational_constraints": res.operational_constraints,
        })

    if not resources:
        warnings.append(
            "No available resource inventory was supplied; operational resource allocation cannot be completed."
        )

    radius_m = req.radius_m if req.radius_m is not None else _compute_dynamic_radius_m(locations)
    max_snap = req.max_snap_distance_m if req.max_snap_distance_m is not None else SCENARIO_MAX_SNAP_DISTANCE_M

    normalized_payload = {
        "locations": locations,
        "resources": resources,
        "resource_requirements": requirements,
    }
    extra_meta = {
        "disaster": req.disaster.model_dump(),
        "affected_zones": [z.model_dump() for z in req.affected_zones],
        "dataset_source": "generic_input_driven",
        "warnings": warnings,
        "provenance": {
            "disaster_context": f"{req.disaster.data_source} ({req.disaster.disaster_type}: {req.disaster.disaster_id})",
            "road_network": "OpenStreetMap drivable road network",
            "facilities": facility_provenance,
            "resource_inventory": "user_supplied" if resources else "unavailable (no verified inventory supplied)",
            "demand": "user_supplied",
        },
    }
    return (
        normalized_payload,
        {
            "radius_m": radius_m,
            "max_snap_distance_m": max_snap,
            "mark_unreachable_out_of_range": True,
            "routing_mode": req.routing_mode,
            "estimated_speed_kmh": req.estimated_speed_kmh,
            "estimated_detour_factor": req.estimated_detour_factor,
        },
        extra_meta,
    )


def create_osm_plan(
    payload: dict[str, Any],
) -> dict[str, Any]:
    if not isinstance(payload, dict):
        raise ValueError("Payload must be a JSON object")

    # Load the latest persisted Digital Twin road closures.
    closure_state = load_osm_closures()

    extra_meta: dict[str, Any] = {}
    planner_kwargs: dict[str, Any] = {}
    working_payload = payload

    if "disaster" in payload and "affected_zones" in payload:
        working_payload, planner_kwargs, extra_meta = _resolve_generic_disaster_plan_request(payload)
    elif payload.get("selected_event") is not None:
        working_payload, planner_kwargs, extra_meta = _resolve_selected_event_payload(
            payload, payload["selected_event"]
        )

    _validate_osm_plan_payload(working_payload)

    # Merge closures into the submitted planning payload.
    unified_payload = {
        **working_payload,
        "osm_road_closures": closure_state,
    }

    planner_kwargs["unified_payload"] = unified_payload
    if working_payload.get("scenario_id") and "radius_m" not in planner_kwargs:
        planner_kwargs["radius_m"] = _scenario_routing_radius_m(working_payload)
        planner_kwargs["max_snap_distance_m"] = SCENARIO_MAX_SNAP_DISTANCE_M

    # Routing-mode options only exist for the generic (user-input) workflow.
    routing_mode = planner_kwargs.pop("routing_mode", "osm")
    speed_kmh = planner_kwargs.pop("estimated_speed_kmh", 30.0)
    detour = planner_kwargs.pop("estimated_detour_factor", 1.35)

    def _estimated_plan() -> dict[str, Any]:
        return build_osm_response_plan(
            unified_payload=unified_payload,
            network_override=build_estimated_network(
                working_payload["locations"], detour_factor=detour, speed_kmh=speed_kmh
            ),
            routing_source_label="estimated_straight_line",
        )

    fallback_reason: str | None = None
    if routing_mode == "estimated":
        plan = _estimated_plan()
    elif routing_mode == "auto":
        try:
            plan = build_osm_response_plan(**planner_kwargs)
        except RuntimeError as exc:  # OSM download failed (offline, Overpass down, no roads)
            fallback_reason = str(exc)
            plan = _estimated_plan()
    else:
        plan = build_osm_response_plan(**planner_kwargs)

    if extra_meta:
        plan.update(extra_meta)
    if fallback_reason is not None:
        plan.setdefault("warnings", []).append(
            "OpenStreetMap was unreachable, so travel times use an estimated straight-line "
            f"network (x{detour} detour, {speed_kmh:g} km/h). Reason: {fallback_reason}"
        )
        plan["routing_fallback"] = {"used": True, "reason": fallback_reason}

    if extra_meta.get("dataset_source") == "generic_input_driven":
        plan["summary"] = summarize_plan(
            plan,
            working_payload["locations"],
            working_payload["resource_requirements"],
        )
    return plan
