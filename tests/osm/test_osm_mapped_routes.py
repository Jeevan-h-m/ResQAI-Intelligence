import pytest

from gis.integrations.osm_loader import load_osm_road_network
from gis.integrations.location_mapper import map_locations_to_osm_nodes
from gis.routing.astar import astar_route
from gis.data_loader import load_locations


@pytest.fixture(scope="module")
def mapped_osm_network():
    locations = load_locations("data/simulated/locations.json")

    center_lat = sum(loc["latitude"] for loc in locations) / len(locations)
    center_lon = sum(loc["longitude"] for loc in locations) / len(locations)

    network = load_osm_road_network(
        latitude=center_lat,
        longitude=center_lon,
        radius_m=1500,
        network_type="drive",
    )

    mapped = map_locations_to_osm_nodes(locations, network)

    location_nodes = {
        location["location_id"]: location["node_id"]
        for location in mapped
    }

    return network, location_nodes


@pytest.mark.parametrize(
    "source_id,destination_id",
    [
        ("LOC001", "LOC002"),
        ("LOC001", "LOC003"),
        ("LOC001", "LOC004"),
    ],
)
def test_osm_mapped_route(source_id, destination_id, mapped_osm_network):
    network, location_nodes = mapped_osm_network

    result = astar_route(
        network,
        location_nodes[source_id],
        location_nodes[destination_id],
        metric="travel_time_min",
    )

    assert result.found is True
    assert len(result.path) >= 2
    assert result.total_cost >= 0
