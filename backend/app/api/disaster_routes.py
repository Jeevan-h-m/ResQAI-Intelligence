import logging

from fastapi import APIRouter, HTTPException, Query

from backend.app.agents.disaster_agent import (
    assess_all_earthquakes,
    build_integrated_assessment,
    rank_earthquakes,
)
from backend.app.integrations.usgs_client import USGSFetchError
from backend.app.services.earthquake_service import get_earthquakes
from backend.app.integrations.routing_client import create_osm_plan
from gis.scenario_builder import (
    DEFAULT_FACILITY_SEARCH_RADIUS_M,
    build_latest_disaster_scenario,
)

router = APIRouter(
    prefix="/api/v1/disaster",
    tags=["Disaster Agent"],
)

logger = logging.getLogger(__name__)


@router.get("/assessments")
def get_disaster_assessments():
    """Return ranked earthquake assessments from the Disaster Agent."""
    try:
        earthquakes = get_earthquakes()
    except USGSFetchError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    assessments = assess_all_earthquakes(earthquakes)
    ranked_assessments = rank_earthquakes(assessments)
    return {
        "count": len(ranked_assessments),
        "assessments": ranked_assessments,
    }


def _scenario_arguments(
    event_id, lat, lon, magnitude, near_lat, near_lon, near_radius_km, facility_radius_m,
) -> dict:
    """Validate the optional scenario query parameters."""
    drill_values = (lat, lon, magnitude)
    if any(v is not None for v in drill_values):
        if any(v is None for v in drill_values):
            raise ValueError("A scenario drill needs lat, lon and magnitude together")
        if event_id or near_lat is not None or near_lon is not None:
            raise ValueError("Use either a scenario drill or a USGS selection, not both")
    near_values = (near_lat, near_lon)
    if any(v is not None for v in near_values) and any(v is None for v in near_values):
        raise ValueError("near_lat and near_lon must be given together")
    if not 1_000 <= facility_radius_m <= 15_000:
        raise ValueError("facility_radius_m must be between 1000 and 15000")

    arguments = {"event_id": event_id, "facility_search_radius_m": facility_radius_m}
    if lat is not None:
        arguments["drill"] = {"latitude": lat, "longitude": lon, "magnitude": magnitude}
    if near_lat is not None:
        arguments["near"] = (near_lat, near_lon, near_radius_km)
    return arguments


@router.get("/scenario")
def get_disaster_scenario(
    event_id: str | None = None,
    lat: float | None = Query(None, ge=-90, le=90, description="Scenario drill latitude"),
    lon: float | None = Query(None, ge=-180, le=180, description="Scenario drill longitude"),
    magnitude: float | None = Query(None, gt=0, le=10, description="Scenario drill magnitude"),
    near_lat: float | None = Query(None, ge=-90, le=90),
    near_lon: float | None = Query(None, ge=-180, le=180),
    near_radius_km: float = Query(300.0, gt=0, le=2000),
    facility_radius_m: int = DEFAULT_FACILITY_SEARCH_RADIUS_M,
):
    """Build a scenario from a USGS event or a labelled drill.

    Default: highest-magnitude event in the USGS feed worldwide. Use event_id,
    near_lat/near_lon(/near_radius_km), or lat/lon/magnitude (drill) to choose.
    """
    try:
        arguments = _scenario_arguments(
            event_id, lat, lon, magnitude, near_lat, near_lon, near_radius_km, facility_radius_m,
        )
        return build_latest_disaster_scenario(**arguments)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except Exception:
        logger.exception("Scenario generation failed")
        raise HTTPException(status_code=502, detail="Scenario generation failed.") from None


@router.post("/scenario/osm-plan")
def create_disaster_scenario_osm_plan(
    event_id: str | None = None,
    lat: float | None = Query(None, ge=-90, le=90, description="Scenario drill latitude"),
    lon: float | None = Query(None, ge=-180, le=180, description="Scenario drill longitude"),
    magnitude: float | None = Query(None, gt=0, le=10, description="Scenario drill magnitude"),
    near_lat: float | None = Query(None, ge=-90, le=90),
    near_lon: float | None = Query(None, ge=-180, le=180),
    near_radius_km: float = Query(300.0, gt=0, le=2000),
    facility_radius_m: int = DEFAULT_FACILITY_SEARCH_RADIUS_M,
):
    """Build a scenario and pass it to the existing OSM GIS planner."""
    try:
        arguments = _scenario_arguments(
            event_id, lat, lon, magnitude, near_lat, near_lon, near_radius_km, facility_radius_m,
        )
        scenario = build_latest_disaster_scenario(**arguments)
        if not scenario["resource_requirements"]:
            # Nothing to allocate (for example a monitoring-level magnitude):
            # skip the expensive OSM road-network download.
            return {
                "scenario": scenario,
                "response_plan": None,
                "message": "No emergency demand was generated for this event, so no plan was calculated.",
            }
        plan = create_osm_plan(scenario)
        return {
            "scenario": scenario,
            "response_plan": plan,
        }
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except Exception:
        logger.exception("Scenario routing failed")
        raise HTTPException(status_code=502, detail="Scenario routing failed.") from None


@router.get("/assessments/integrated")
def get_integrated_disaster_assessment(
    event_id: str | None = None,
    lat: float | None = Query(None, ge=-90, le=90),
    lon: float | None = Query(None, ge=-180, le=180),
    magnitude: float | None = Query(None, gt=0, le=10),
):
    """Return a unified disaster assessment integrating scenario rules and Digital Twin inventory."""
    try:
        drill = None
        if any(v is not None for v in (lat, lon, magnitude)):
            if any(v is None for v in (lat, lon, magnitude)):
                raise ValueError("Drill assessment requires lat, lon, and magnitude together.")
            drill = {"latitude": lat, "longitude": lon, "magnitude": magnitude}
        return build_integrated_assessment(event_id=event_id, drill=drill).model_dump()
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except Exception:
        logger.exception("Integrated assessment failed")
        raise HTTPException(status_code=502, detail="Integrated assessment failed.") from None
