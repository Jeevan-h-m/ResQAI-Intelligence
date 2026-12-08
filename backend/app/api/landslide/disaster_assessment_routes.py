from fastapi import APIRouter
from backend.app.services.earthquake_service import get_earthquakes
from backend.app.agents.disaster_agent import assess_all_earthquakes, rank_earthquakes
from backend.app.services.landslide.landslide_service import get_landslides_from_database
from backend.app.agents.landslide.landslide_agent import assess_all_landslides, rank_landslides

router = APIRouter(
    prefix="/api/v1/disaster",
    tags=["Disaster Agent"], # This puts it in the "Disaster Agent" Swagger section!
)

@router.get("/assessments/earthquakes")
def get_earthquake_assessments():
    """Return ranked earthquake assessments."""
    earthquakes = get_earthquakes()
    assessments = assess_all_earthquakes(earthquakes)
    ranked_assessments = rank_earthquakes(assessments)

    return {
        "count": len(ranked_assessments),
        "assessments": ranked_assessments,
    }

@router.get("/assessments/landslides")
def get_landslide_assessments():
    """Return ranked landslide assessments."""
    landslides = get_landslides_from_database(limit=2000)
    assessments = assess_all_landslides(landslides)
    ranked_assessments = rank_landslides(assessments)

    return {
        "count": len(ranked_assessments),
        "assessments": ranked_assessments,
    }