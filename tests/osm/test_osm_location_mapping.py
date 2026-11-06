import json

from gis.integrations.osm_loader import load_osm_road_network


# 1. Load simulated locations
with open("data/simulated/locations.json", "r", encoding="utf-8") as file:
    locations = json.load(file)["locations"]


# 2. Calculate centre coordinates
center_lat = sum(loc["latitude"] for loc in locations) / len(locations)
center_lon = sum(loc["longitude"] for loc in locations) / len(locations)

print("OSM Download Centre")
print("Latitude:", center_lat)
print("Longitude:", center_lon)


# 3. Load OSM road network
network = load_osm_road_network(
    latitude=center_lat,
    longitude=center_lon,
    radius_m=2000,
    network_type="drive",
)

print("\nOSM Network Loaded")
print("Nodes:", len(network.nodes))
print("Edges:", len(network.edges))


# 4. Find nearest OSM node for each location
def haversine_distance(lat1, lon1, lat2, lon2):
    from math import radians, sin, cos, sqrt, atan2

    earth_radius_km = 6371.0

    dlat = radians(lat2 - lat1)
    dlon = radians(lon2 - lon1)

    a = (
        sin(dlat / 2) ** 2
        + cos(radians(lat1))
        * cos(radians(lat2))
        * sin(dlon / 2) ** 2
    )

    return 2 * earth_radius_km * atan2(sqrt(a), sqrt(1 - a))


print("\nLocation to OSM Node Mapping")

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

    distance = haversine_distance(
        location["latitude"],
        location["longitude"],
        nearest_node.latitude,
        nearest_node.longitude,
    )

    print(f"\nLocation: {location['name']}")
    print(f"Location ID: {location['location_id']}")
    print(f"Nearest OSM Node: {nearest_node.node_id}")
    print(f"Distance: {distance * 1000:.2f} metres")