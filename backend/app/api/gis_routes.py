from fastapi import APIRouter, HTTPException

from gis.resqai_planner import build_response_plan

router = APIRouter(
    prefix="/api/v1/gis",
    tags=["GIS Routing and Resource Optimization"]
)


@router.get("/plan")
def get_gis_response_plan():
    """Generate a disaster response plan using the GIS planner."""
    try:
        return build_response_plan()
    except (FileNotFoundError, ValueError) as exc:
        raise HTTPException(
            status_code=500,
            detail=f"GIS response plan failed: {exc}"
        ) from exc