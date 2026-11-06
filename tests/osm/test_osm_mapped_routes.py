import json

from math import radians, sin, cos, sqrt, atan2

from gis.integrations.osm_loader import load_osm_road_network
from gis.routing.astar import astar_route


# --------------------------------------------------
# 1. Load simulated locations
# --------------------------------------------------

with open("data/simulated/locations.json", "r", encoding="utf-8") as file:
    locations = json.load(file)["locations"]


# --------------------------------------------------
# 2. Calculate OSM download centre
# --------------------------------------------------

center_lat = sum(loc["latitude"] for loc in locations) / len(locations)
center_lon = sum(loc["longitude"] for loc in locations) / len(locations)

print("OSM Download Centre")
print("Latitude:", center_lat)
print("Longitude:", center_lon)


# --------------------------------------------------
# 3. Load OSM road network
# --------------------------------------------------

network = load_osm_road_network(
    latitude=center_lat,
    longitude=center_lon,
    radius_m=1500,
    network_type="drive",
)

print("\nOSM Network Loaded")
print("Nodes:", len(network.nodes))
print("Edges:", len(network.edges))


# --------------------------------------------------
# 4. Haversine distance
# --------------------------------------------------

def haversine_distance(lat1, lon1, lat2, lon2):

    earth_radius_km = 6371.0

    dlat = radians(lat2 - lat1)
    dlon = radians(lon2 - lon1)

    a = (
        sin(dlat / 2) ** 2
        + cos(radians(lat1))
        * cos(radians(lat2))
        * sin(dlon / 2) ** 2
    )

    return 2 * earth_radius_km * atan2(
        sqrt(a),
        sqrt(1 - a)
    )


# --------------------------------------------------
# 5. Map locations to nearest OSM nodes
# --------------------------------------------------

location_nodes = {}

for location in locations:

    nearest_node = min(
        network.nodes.values(),
        key=lambda node: haversine_distance(
            location["latitude"],
            location["longitude"],
            node.latitude,
            node.longitude,
        ),
    )

    location_nodes[location["location_id"]] = nearest_node.node_id


# --------------------------------------------------
# 6. Define routing tests
# --------------------------------------------------

route_tests = [
    ("LOC001", "LOC002", "Ambulance Station A -> Disaster Zone A"),
    ("LOC001", "LOC003", "Ambulance Station A -> Disaster Zone B"),
    ("LOC001", "LOC004", "Ambulance Station A -> Hospital A"),
]


# --------------------------------------------------
# 7. Execute A* routing
# --------------------------------------------------

print("\n========== OSM MAPPED ROUTE VALIDATION ==========")

for source_id, destination_id, description in route_tests:

    start_node = location_nodes[source_id]
    goal_node = location_nodes[destination_id]

    result = astar_route(
        network,
        start_node,
        goal_node,
        metric="travel_time_min",
    )

    print(f"\nRoute: {description}")
    print("Start OSM Node:", start_node)
    print("Goal OSM Node:", goal_node)

    if result.found:

        print("Route Found: YES")
        print("Number of Nodes:", len(result.path))
        print("Total Travel Time:", round(result.total_cost, 3), "minutes")

        distance_result = astar_route(
            network,
            start_node,
            goal_node,
            metric="distance_km",
        )

        if distance_result.found:
            print(
                "Total Distance:",
                round(distance_result.total_cost, 3),
                "km"
            )

    else:

        print("Route Found: NO")
        print("Reason:", result.message)


print("\n========== VALIDATION COMPLETED ==========")