from gis.integrations.osm_loader import load_osm_road_network


def main():
    # Yelahanka, Bengaluru
    latitude = 13.1007
    longitude = 77.5963

    print("Loading OSM road network...")

    network = load_osm_road_network(
        latitude=latitude,
        longitude=longitude,
        radius_m=2000,
        network_type="drive",
    )

    print("\nOSM Network Summary")
    print("-------------------")

    print("Total nodes:", len(network.nodes))
    print("Total edges:", len(network.edges))

    print("\nSample nodes:")

    for node_id, node in list(network.nodes.items())[:5]:
        print(node_id, node.latitude, node.longitude)

    print("\nSample edges:")

    for edge in network.edges[:5]:
        print(
            edge.from_node,
            "->",
            edge.to_node,
            "| Distance:",
            edge.distance_km,
            "km | Travel time:",
            edge.travel_time_min,
            "minutes",
        )

    assert len(network.nodes) > 0, "No OSM nodes loaded!"
    assert len(network.edges) > 0, "No OSM edges loaded!"

    print("\nTEST PASSED: OSM road network loaded successfully.")


if __name__ == "__main__":
    main()
