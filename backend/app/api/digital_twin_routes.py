"""Digital Twin FastAPI routes."""
from __future__ import annotations

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from digital_twin.builder import build_twin_state
from digital_twin.osm_closures import load_osm_closures, set_osm_segment_blocked
from digital_twin.updater import (
    ensure_state_initialized,
    update_location_status,
    update_resource,
    update_road_status,
)
from digital_twin.validator import validate_twin_state

router = APIRouter(
    prefix="/api/v1/digital-twin",
    tags=["Digital Twin"],
)


class ResourceQuantityUpdate(BaseModel):
    available_quantity: int


class LocationStatusUpdate(BaseModel):
    status: str


class SimulatedRoadUpdate(BaseModel):
    road_id: str


@router.get("/state")
def get_digital_twin_state():
    """Build, validate, and return the current Digital Twin state."""
    try:
        state = build_twin_state()
        errors, validation_warnings = validate_twin_state(state)
        if errors:
            raise HTTPException(
                status_code=500,
                detail={
                    "message": "Digital Twin validation failed",
                    "errors": errors,
                },
            )
        state.setdefault("warnings", []).extend(validation_warnings)
        return state
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"Unable to build Digital Twin state: {type(exc).__name__}: {exc}",
        ) from exc


@router.get("/locations")
def get_digital_twin_locations():
    """Return current Digital Twin locations."""
    state = build_twin_state()
    return {"count": len(state["locations"]), "locations": state["locations"]}


@router.patch("/locations/{location_id}")
def patch_digital_twin_location(location_id: str, payload: LocationStatusUpdate):
    """Update and persist the operational status of a Digital Twin location."""
    ensure_state_initialized()
    try:
        updated = update_location_status(location_id, payload.status)
        return {"status": "updated", "location": updated}
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.get("/resources")
def get_digital_twin_resources():
    """Return current Digital Twin resources and requirements."""
    state = build_twin_state()
    return {
        "count": len(state["resources"]),
        "resources": state["resources"],
        "resource_requirements": state["resource_requirements"],
    }


@router.patch("/resources/{resource_id}")
def patch_digital_twin_resource(resource_id: str, payload: ResourceQuantityUpdate):
    """Update and persist the available quantity of a Digital Twin resource."""
    ensure_state_initialized()
    try:
        updated = update_resource(resource_id, payload.available_quantity)
        return {"status": "updated", "resource": updated}
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.get("/roads/closures")
def get_road_closures():
    """Return persisted OSM road closures and simulated road statuses."""
    osm_closures = load_osm_closures()
    state = build_twin_state()
    simulated_blocked = [
        road for road in state["road_network"]["roads"] if road["status"] != "open"
    ]
    return {
        "osm_road_closures": osm_closures,
        "simulated_roads": state["road_network"]["roads"],
        "simulated_blocked_count": len(simulated_blocked),
    }


@router.post("/roads/block")
def block_osm_road(payload: dict):
    """Mark one exact OSM road segment as blocked in the Digital Twin."""
    segment_id = payload.get("segment_id") if isinstance(payload, dict) else None
    try:
        state = set_osm_segment_blocked(segment_id, True)
        return {"status": "blocked", "segment_id": segment_id, **state}
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@router.post("/roads/unblock")
def unblock_osm_road(payload: dict):
    """Remove one exact OSM road-segment closure from the Digital Twin."""
    segment_id = payload.get("segment_id") if isinstance(payload, dict) else None
    try:
        state = set_osm_segment_blocked(segment_id, False)
        return {"status": "open", "segment_id": segment_id, **state}
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@router.post("/roads/simulated/block")
def block_simulated_road(payload: SimulatedRoadUpdate):
    """Mark a simulated road segment as blocked in the Digital Twin."""
    ensure_state_initialized()
    try:
        road = update_road_status(payload.road_id, "blocked")
        return {"status": "blocked", "road": road}
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/roads/simulated/unblock")
def unblock_simulated_road(payload: SimulatedRoadUpdate):
    """Reopen a simulated road segment in the Digital Twin."""
    ensure_state_initialized()
    try:
        road = update_road_status(payload.road_id, "open")
        return {"status": "open", "road": road}
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
