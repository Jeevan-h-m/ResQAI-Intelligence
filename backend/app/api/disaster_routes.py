
from fastapi import APIRouter

from backend.app.agents.disaster_agent import (
    assess_all_earthquakes,
    rank_earthquakes,
)
from backend.app.services.earthquake_service import get_earthquakes

router = APIRouter(
    prefix="/api/v1/disaster",
    tags=["Disaster Agent"],
)


@router.get("/assessments")
def get_disaster_assessments():
    """Return ranked earthquake assessments from the Disaster Agent."""

    earthquakes = get_earthquakes()
    assessments = assess_all_earthquakes(earthquakes)
    ranked_assessments = rank_earthquakes(assessments)

    return {
        "count": len(ranked_assessments),
        "assessments": ranked_assessments,
    }
