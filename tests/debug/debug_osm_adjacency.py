from gis.integrations.osm_loader import load_osm_road_network
from gis.routing.astar import astar_route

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

adjacency = network.adjacency("travel_time_min")

print("Route found:", result.found)
print("Path length:", len(result.path))

print("\nAdjacency structure:")
print("Type:", type(adjacency))

print("\nFirst adjacency entry:")

first_key = next(iter(adjacency))
print("Node:", first_key)
print("Value:", adjacency[first_key])
print("Value type:", type(adjacency[first_key]))

print("\nFirst route connection:")

current = result.path[0]
next_node = result.path[1]

print("Current:", current)
print("Next:", next_node)
print("Current in adjacency:", current in adjacency)
print("Current adjacency value:", adjacency.get(current))

print("\nNetwork edge sample:")

for edge in network.edges[:3]:
    print(edge)
    