import json

from gis.integrations.osm_loader import load_osm_road_network
from gis.integrations.location_mapper import map_locations_to_osm_nodes


def main():
    with open("data/simulated/locations.json", "r", encoding="utf-8") as file:
        locations = json.load(file)["locations"]

    latitude = sum(float(loc["latitude"]) for loc in locations) / len(locations)
    longitude = sum(float(loc["longitude"]) for loc in locations) / len(locations)

    network = load_osm_road_network(
        latitude=latitude,
        longitude=longitude,
        radius_m=1500,
        network_type="drive",
    )

    mapped_locations = map_locations_to_osm_nodes(locations, network)

    print("\n========== LOCATION MAPPING RESULTS ==========")

    for location in mapped_locations:
        print(f"\nLocation: {location['name']}")
        print(f"Original Node: {location['simulated_node_id']}")
        print(f"OSM Node: {location['node_id']}")
        print(f"Snap Distance: {location['osm_snap_distance_m']} metres")

    assert len(mapped_locations) == len(locations)
    assert all(loc["node_id"] in network.nodes for loc in mapped_locations)

    print("\nPASS: All locations mapped to valid OSM nodes.")


if __name__ == "__main__":
    main()
