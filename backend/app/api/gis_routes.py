from fastapi import APIRouter, HTTPException
from typing import Any

from backend.app.integrations.routing_client import (
    create_simulated_plan,
    create_osm_plan,
)

router = APIRouter(
    prefix="/api/v1/gis",
    tags=["GIS Routing and Resource Optimization"]
)


@router.get("/plan")
def get_gis_response_plan():
    """Generate a disaster response plan using local GIS data."""
    try:
        return create_simulated_plan()
    except (FileNotFoundError, ValueError) as exc:
        raise HTTPException(
            status_code=500,
            detail=f"GIS response plan failed: {exc}"
        ) from exc


@router.post("/plan")
def create_gis_response_plan(payload: dict[str, Any]):
    """Generate a disaster response plan using simulated GIS data."""
    try:
        return create_simulated_plan(payload)
    except (FileNotFoundError, ValueError, KeyError, TypeError) as exc:
        raise HTTPException(
            status_code=422,
            detail=f"Invalid GIS input payload: {exc}"
        ) from exc


@router.post("/osm-plan")
def create_osm_response_plan(payload: dict[str, Any]):
    """Generate a disaster response plan using OpenStreetMap routing."""
    try:
        return create_osm_plan(payload)

    except (FileNotFoundError, ValueError, KeyError, TypeError) as exc:
        raise HTTPException(
            status_code=422,
            detail=f"Invalid OSM GIS input payload: {exc}"
        ) from exc

    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"OSM GIS planning failed: {exc}"
        ) from exc