
from datetime import datetime, timezone

from backend.app.agents.disaster_agent import (
    assess_earthquake,
    assess_all_earthquakes,
    rank_earthquakes,
)
from backend.app.schemas.earthquake import Earthquake


def make_earthquake(
    event_id: str,
    magnitude: float | None,
) -> Earthquake:
    """Create a sample validated earthquake without calling USGS."""
    return Earthquake(
        source_event_id=event_id,
        magnitude=magnitude,
        place="Test location",
        latitude=12.0,
        longitude=77.0,
        depth_km=10.0,
        event_time=datetime.now(timezone.utc),
        source_updated_at=None,
        event_status="reviewed",
        source_url="https://earthquake.usgs.gov/",
        data_source="TEST",
    )


def test_high_magnitude_assessment():
    earthquake = make_earthquake("test-1", 7.5)

    result = assess_earthquake(earthquake)

    assert result.assessment == "High-priority review"


def test_medium_magnitude_assessment():
    earthquake = make_earthquake("test-2", 5.5)

    result = assess_earthquake(earthquake)

    assert result.assessment == "Further impact assessment needed"


def test_low_magnitude_assessment():
    earthquake = make_earthquake("test-3", 3.0)

    result = assess_earthquake(earthquake)

    assert result.assessment == "Continue monitoring"


def test_missing_magnitude_assessment():
    earthquake = make_earthquake("test-4", None)

    result = assess_earthquake(earthquake)

    assert result.assessment == "Insufficient data"


def test_assess_all_earthquakes():
    earthquakes = [
        make_earthquake("test-1", 7.5),
        make_earthquake("test-2", 3.0),
    ]

    results = assess_all_earthquakes(earthquakes)

    assert len(results) == 2
    assert results[0].assessment == "High-priority review"
    assert results[1].assessment == "Continue monitoring"


def test_rank_earthquakes_highest_first():
    earthquakes = [
        make_earthquake("test-1", 3.0),
        make_earthquake("test-2", 7.5),
        make_earthquake("test-3", 5.5),
        make_earthquake("test-4", None),
    ]

    assessments = assess_all_earthquakes(earthquakes)
    ranked = rank_earthquakes(assessments)

    assert [item.event_id for item in ranked] == [
        "test-2",
        "test-3",
        "test-1",
        "test-4",
    ]

def test_magnitude_exactly_5():
    earthquake = make_earthquake("test-boundary-5", 5.0)

    result = assess_earthquake(earthquake)

    assert result.assessment == "Further impact assessment needed"


def test_magnitude_exactly_7():
    earthquake = make_earthquake("test-boundary-7", 7.0)

    result = assess_earthquake(earthquake)

    assert result.assessment == "High-priority review"
