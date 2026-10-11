
from fastapi import APIRouter

from backend.app.services.earthquake_service import (
    get_earthquakes_from_database,
    sync_earthquakes_to_database,
)

router = APIRouter(
    prefix="/api/v1/earthquakes",
    tags=["Earthquakes"],
)


@router.get("")
def read_earthquakes():
    """Return validated earthquake records from USGS."""
    earthquakes = get_earthquakes_from_database()
    return {
        "count": len(earthquakes),
        "earthquakes": earthquakes,
    }

@router.post("/sync")
def sync_earthquakes():
    """Fetch USGS earthquakes and save them to MySQL."""
    return sync_earthquakes_to_database()