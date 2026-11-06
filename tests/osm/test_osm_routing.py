from gis.integrations.osm_loader import load_osm_road_network
from gis.routing.astar import astar_route

# Yelahanka, Bengaluru
network = load_osm_road_network(
    latitude=13.1007,
    longitude=77.5963,
    radius_m=2000,
    network_type="drive"
)

# Test nodes
start = "17327420"
goal = "14335147486"

print("Testing A* on OSM road network...")

result = astar_route(
    network,
    start,
    goal,
    metric="travel_time_min"
)

print("\nRoute Result")
print("------------")

print("Route found:", result.found)
print("Message:", result.message)
print("Total travel time:", result.total_cost)
print("Number of nodes:", len(result.path))

if result.found:
    print("\nRoute path:")
    print(" -> ".join(result.path))

assert result.found, "ERROR: A* failed to find a route!"

print("\nTEST PASSED: A* routing works on OSM network.")