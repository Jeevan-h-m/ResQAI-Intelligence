from fastapi import APIRouter, HTTPException
from backend.app.services.landslide.landslide_service import (
    get_landslides_from_database,
    sync_landslides_to_database
)
# Update this line to include .landslide:
from backend.app.agents.landslide.landslide_agent import assess_all_landslides, rank_landslides

router = APIRouter(
    prefix="/api/v1/landslides",
    tags=["Landslides"],
)

@router.get("")
def read_landslides():
    """Return validated landslide records from MySQL."""
    landslides = get_landslides_from_database()
    return {
        "count": len(landslides),
        "landslides": landslides,
    }

@router.post("/sync")
def sync_landslides():
    """Read local GeoJSON, filter Karnataka, and save to MySQL."""
    try:
        return sync_landslides_to_database()
    except FileNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Sync failed: {str(e)}")

@router.get("/assessments")
def get_landslide_assessments():
    """Return ranked landslide assessments from the Landslide Agent."""
    landslides = get_landslides_from_database(limit=2000)
    assessments = assess_all_landslides(landslides)
    ranked_assessments = rank_landslides(assessments)

    return {
        "count": len(ranked_assessments),
        "assessments": ranked_assessments,
    }