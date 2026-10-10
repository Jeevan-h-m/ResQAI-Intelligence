
from fastapi import APIRouter

from backend.app.services.earthquake_service import get_earthquakes

router = APIRouter(
    prefix="/api/v1/earthquakes",
    tags=["Earthquakes"],
)


@router.get("")
def read_earthquakes():
    """Return validated earthquake records from USGS."""
    earthquakes = get_earthquakes()
    return {
        "count": len(earthquakes),
        "earthquakes": earthquakes,
    }
