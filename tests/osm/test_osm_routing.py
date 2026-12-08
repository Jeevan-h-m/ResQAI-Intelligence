
import pytest

from gis.integrations.osm_loader import load_osm_road_network
from gis.routing.astar import astar_route


@pytest.mark.network
def test_osm_routing():
    """Verify A* routing on a real OpenStreetMap road network."""

    # Yelahanka, Bengaluru
    network = load_osm_road_network(
        latitude=13.1007,
        longitude=77.5963,
        radius_m=2000,
        network_type="drive"
    )

    start = "17327420"
    goal = "14335147486"

    result = astar_route(
        network,
        start,
        goal,
        metric="travel_time_min"
    )

    assert result.found, f"A* failed to find a route: {result.message}"
    assert len(result.path) >= 2
    assert result.total_cost >= 0
