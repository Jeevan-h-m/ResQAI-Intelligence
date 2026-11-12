
import pytest

from gis.integrations.osm_loader import load_osm_road_network
from gis.integrations.location_mapper import map_locations_to_osm_nodes
from gis.data_loader import load_locations


@pytest.fixture(scope="module")
def osm_mapping():
    locations = load_locations("data/simulated/locations.json")

    center_lat = sum(loc["latitude"] for loc in locations) / len(locations)
    center_lon = sum(loc["longitude"] for loc in locations) / len(locations)

    network = load_osm_road_network(
        latitude=center_lat,
        longitude=center_lon,
        radius_m=2000,
        network_type="drive",
    )

    return locations, network


def test_all_locations_map_to_osm_nodes(osm_mapping):
    locations, network = osm_mapping

    mapped = map_locations_to_osm_nodes(locations, network)

    assert len(mapped) == len(locations)

    for location in mapped:
        assert location["node_id"] in network.nodes
        assert location["osm_snap_distance_m"] >= 0
