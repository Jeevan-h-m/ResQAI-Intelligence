from fastapi import APIRouter, HTTPException
from backend.app.services.landslide.landslide_service import (
    get_landslides_from_database,
    sync_landslides_to_database
)

from backend.app.services.landslide.landslide_service import get_single_landslide

# Update this line to include .landslide:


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




@router.get("/{landslide_id}")
def read_single_landslide(landslide_id: int):
    """Return a specific landslide record by its ID."""
    landslide = get_single_landslide(landslide_id)
    
    if landslide is None:
        raise HTTPException(status_code=404, detail="Landslide not found")
        
    return landslide