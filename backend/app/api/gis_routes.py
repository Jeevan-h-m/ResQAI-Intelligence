
from fastapi import APIRouter, HTTPException
from typing import Any

from gis.resqai_planner import build_response_plan
router = APIRouter(
    prefix="/api/v1/gis",
    tags=["GIS Routing and Resource Optimization"]
)


@router.get("/plan")
def get_gis_response_plan():
    """Generate a disaster response plan using local GIS data."""
    try:
        return build_response_plan()
    except (FileNotFoundError, ValueError) as exc:
        raise HTTPException(
            status_code=500,
            detail=f"GIS response plan failed: {exc}"
        ) from exc



@router.post("/plan")
def create_gis_response_plan(payload: dict[str, Any]):
    """Generate a disaster response plan from a unified JSON payload."""
    try:
        return build_response_plan(unified_payload=payload)
    except (FileNotFoundError, ValueError, KeyError, TypeError) as exc:
        raise HTTPException(
            status_code=422,
            detail=f"Invalid GIS input payload: {exc}"
        ) from exc