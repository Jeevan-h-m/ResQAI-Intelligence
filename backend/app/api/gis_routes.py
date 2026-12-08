"""GIS routing, optimization, and dynamic rerouting endpoints."""
from __future__ import annotations

import logging
from typing import Any

from fastapi import APIRouter, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from backend.app.integrations.routing_client import (
    create_osm_plan,
    create_simulated_plan,
)
from backend.app.schemas.gis_planning import GenericDisasterPlanRequest
from digital_twin.builder import build_twin_state
from gis.input_validation import validate_generic_input
from gis.integrations.osm_loader import OSMUnavailableError

router = APIRouter(
    prefix="/api/v1/gis",
    tags=["GIS Routing and Resource Optimization"],
)

logger = logging.getLogger(__name__)


class RecalculateRequest(BaseModel):
    mode: str = "simulated"
    payload: dict[str, Any] | None = None
    baseline_plan: dict[str, Any] | None = None


def _route_cost_seconds(route: dict[str, Any] | None) -> float | None:
    """Normalise a routes_checked entry's total_cost (in minutes) to seconds."""
    if not isinstance(route, dict) or not route.get("found", False):
        return None
    total_cost = route.get("total_cost")
    if total_cost is None:
        return None
    # Route-level total_cost is in minutes (travel_time_min) in both simulated and OSM modes.
    return round(float(total_cost) * 60.0, 2)


def _compute_route_changes(
    baseline_plan: dict[str, Any],
    new_plan: dict[str, Any],
) -> list[dict[str, Any]]:
    """Compare routes_checked between baseline_plan and new_plan."""
    baseline_routes = baseline_plan.get("routes_checked") or {}
    new_routes = new_plan.get("routes_checked") or {}
    changes: list[dict[str, Any]] = []

    for route_key, new_route in new_routes.items():
        prev_route = baseline_routes.get(route_key) if isinstance(baseline_routes, dict) else None
        prev_found = bool(prev_route.get("found", False)) if isinstance(prev_route, dict) else False
        new_found = bool(new_route.get("found", False)) if isinstance(new_route, dict) else False

        prev_sec = _route_cost_seconds(prev_route)
        new_sec = _route_cost_seconds(new_route)
        delta_sec = (
            round(new_sec - prev_sec, 2)
            if (prev_sec is not None and new_sec is not None)
            else None
        )

        if not new_found:
            status = "unreachable"
        elif not prev_found:
            status = "newly_reachable"
        elif isinstance(prev_route, dict) and isinstance(new_route, dict) and prev_route.get("path") != new_route.get("path"):
            status = "rerouted"
        elif delta_sec is not None and delta_sec > 0.01:
            status = "slower"
        else:
            status = "unchanged"

        changes.append({
            "route": route_key,
            "previous_seconds": prev_sec,
            "new_seconds": new_sec,
            "delta_seconds": delta_sec,
            "status": status,
        })

    return changes


@router.get("/plan")
def get_gis_response_plan():
    """Generate a disaster response plan using local GIS data."""
    try:
        return create_simulated_plan()
    except (FileNotFoundError, ValueError) as exc:
        raise HTTPException(
            status_code=500,
            detail=f"GIS response plan failed: {exc}",
        ) from exc


@router.post("/plan")
def create_gis_response_plan(payload: dict[str, Any]):
    """Generate a disaster response plan using simulated GIS data."""
    try:
        return create_simulated_plan(payload)
    except (FileNotFoundError, ValueError, KeyError, TypeError) as exc:
        raise HTTPException(
            status_code=422,
            detail=f"Invalid GIS input payload: {exc}",
        ) from exc


def _osm_unavailable_response() -> JSONResponse:
    """Return a structured, retryable HTTP 503 response when OSM providers fail."""
    return JSONResponse(
        status_code=503,
        content={
            "error_code": "OSM_PROVIDER_UNAVAILABLE",
            "retryable": True,
            "message": (
                "OpenStreetMap road network data could not be retrieved from the "
                "configured providers. Please retry shortly."
            ),
            "detail": "Configured OpenStreetMap providers are unavailable.",
        },
    )


@router.post("/osm-plan")
def create_osm_response_plan(payload: dict[str, Any]):
    """Generate a disaster response plan using OpenStreetMap routing."""
    try:
        return create_osm_plan(payload)
    except OSMUnavailableError:
        return _osm_unavailable_response()
    except (FileNotFoundError, ValueError, KeyError, TypeError) as exc:
        logger.warning("OSM GIS input rejected error_type=%s", type(exc).__name__)
        raise HTTPException(
            status_code=422,
            detail="Invalid OSM GIS input payload.",
        ) from None
    except Exception:
        logger.exception("OSM GIS planning failed")
        raise HTTPException(
            status_code=500,
            detail="OSM GIS planning failed.",
        ) from None


SAMPLE_GENERIC_INPUT: dict[str, Any] = {
    "disaster": {
        "disaster_id": "SAMPLE-FLOOD-01", "disaster_type": "flood", "disaster_name": "Sample flood drill",
        "latitude": 12.9716, "longitude": 77.5946, "severity": "high", "data_source": "user_supplied",
    },
    "affected_zones": [
        {"zone_id": "ZONE_A", "name": "Riverside Colony", "latitude": 12.9800, "longitude": 77.6050,
         "priority": 3, "affected_population": 4200,
         "resource_requirements": [{"resource_type": "water", "required_quantity": 60},
                                   {"resource_type": "medical_kit", "required_quantity": 20}]},
        {"zone_id": "ZONE_B", "name": "Lakeside Ward", "latitude": 12.9600, "longitude": 77.5800,
         "priority": 2, "affected_population": 1800,
         "resource_requirements": [{"resource_type": "water", "required_quantity": 40}]},
    ],
    "facilities": [
        {"facility_id": "DEPOT_1", "name": "Central Depot", "facility_type": "resource_station",
         "latitude": 12.9650, "longitude": 77.5900,
         "available_resources": [{"resource_id": "R_WATER_1", "resource_type": "water", "quantity": 80},
                                 {"resource_id": "R_MED_1", "resource_type": "medical_kit", "quantity": 15}]},
        {"facility_id": "DEPOT_2", "name": "North Depot", "facility_type": "resource_station",
         "latitude": 12.9900, "longitude": 77.6000,
         "available_resources": [{"resource_id": "R_WATER_2", "resource_type": "water", "quantity": 30}]},
    ],
    "routing_mode": "auto",
}


@router.get("/plan-generic/sample")
def get_generic_plan_sample():
    """Return a ready-to-edit example of the custom-zone input format."""
    return SAMPLE_GENERIC_INPUT


@router.post("/plan-generic/validate")
def validate_generic_plan_input(payload: dict[str, Any]):
    """Check custom zone/facility input without running the planner."""
    return validate_generic_input(payload)


@router.post("/plan-generic")
def create_generic_disaster_plan(request: GenericDisasterPlanRequest):
    """Generate a location-independent GIS response plan for any disaster type and arbitrary zones.

    The request is cross-checked first (unknown facility ids, duplicate ids, ...); any
    blocking problem is returned as a 422 listing every issue, not just the first.
    With routing_mode="osm", an unreachable OpenStreetMap still yields the structured 503.
    """
    report = validate_generic_input(request.model_dump())
    if not report["valid"]:
        raise HTTPException(status_code=422, detail={"message": "Invalid disaster planning input", **report})
    try:
        plan = create_osm_plan(request.model_dump())
        plan["input_validation"] = report
        return plan
    except OSMUnavailableError:
        return _osm_unavailable_response()
    except (FileNotFoundError, ValueError, KeyError, TypeError) as exc:
        logger.warning("Generic GIS input rejected error_type=%s", type(exc).__name__)
        raise HTTPException(
            status_code=422,
            detail="Invalid disaster planning payload.",
        ) from None
    except Exception:
        logger.exception("Generic GIS planning failed")
        raise HTTPException(
            status_code=500,
            detail="Generic GIS planning failed.",
        ) from None


@router.post("/recalculate")
def recalculate_gis_plan(request: RecalculateRequest | None = None):
    """Recalculate routes and resource allocation using current Digital Twin state & closures."""
    req = request or RecalculateRequest()
    try:
        if req.mode == "osm":
            if not req.payload:
                raise ValueError("OSM recalculation requires a location/resource payload.")
            plan = create_osm_plan(req.payload)
        else:
            state = build_twin_state()
            payload = req.payload or {
                "road_network": state["road_network"],
                "locations": state["locations"],
                "resources": state["resources"],
                "resource_requirements": state["resource_requirements"],
            }
            plan = create_simulated_plan(payload)

        routes_checked = plan.get("routes_checked", {})
        unreachable = [
            key for key, route in routes_checked.items()
            if isinstance(route, dict) and not route.get("found", True)
        ]
        response: dict[str, Any] = {
            "mode": req.mode,
            "unreachable_routes": unreachable,
            "plan": plan,
        }
        if req.baseline_plan is not None:
            response["route_changes"] = _compute_route_changes(req.baseline_plan, plan)
        return response
    except OSMUnavailableError:
        return _osm_unavailable_response()
    except (FileNotFoundError, ValueError, KeyError, TypeError) as exc:
        logger.warning("GIS plan recalculation rejected error_type=%s", type(exc).__name__)
        raise HTTPException(
            status_code=422,
            detail="Recalculation failed due to invalid input.",
        ) from None
    except Exception:
        logger.exception("GIS plan recalculation failed")
        raise HTTPException(status_code=500, detail="Recalculation failed.") from None
