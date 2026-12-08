from fastapi import APIRouter, HTTPException

from backend.app.integrations.usgs_client import USGSFetchError
from backend.app.services.earthquake_service import (
    DatabaseUnavailableError,
    get_earthquakes_from_database,
    get_usgs_sync_status,
    sync_earthquakes_to_database,
)

router = APIRouter(
    prefix="/api/v1/earthquakes",
    tags=["Earthquakes"],
)


@router.get("")
def read_earthquakes():
    """Return validated earthquake records from DB or offline drill fixtures."""
    try:
        earthquakes = get_earthquakes_from_database()
        return {
            "count": len(earthquakes),
            "earthquakes": earthquakes,
        }
    except DatabaseUnavailableError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@router.get("/sync/status")
def read_sync_status():
    """Return actual USGS synchronization status and history."""
    return get_usgs_sync_status()


@router.post("/sync")
def sync_earthquakes():
    """Fetch USGS earthquakes and save them to MySQL."""
    try:
        return sync_earthquakes_to_database()
    except USGSFetchError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    except DatabaseUnavailableError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@router.get("/sync/status")
def read_sync_status():
    """Return actual USGS synchronization status and history."""
    return get_usgs_sync_status()
