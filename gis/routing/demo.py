"""Run from repository root: python -m gis.routing.demo"""
from .graph import RoadEdge, RoadNetwork, RoadNode
from .routing_service import RoutingService


def build_demo_network() -> RoadNetwork:
    network = RoadNetwork(bidirectional=True)
    sample_nodes = [
        RoadNode("station", 12.9716, 77.5946, "Rescue Station"),
        RoadNode("junction_a", 12.9740, 77.5970, "Junction A"),
        RoadNode("junction_b", 12.9720, 77.5990, "Junction B"),
        RoadNode("disaster_zone", 12.9750, 77.6000, "Disaster Zone"),
    ]
    for node in sample_nodes:
        network.add_node(node)

    network.add_edge(RoadEdge("station", "junction_a", 0.55, 2.0, road_id="R1"))
    network.add_edge(RoadEdge("station", "junction_b", 0.48, 1.8, road_id="R2"))
    network.add_edge(RoadEdge("junction_a", "disaster_zone", 0.42, 1.4, road_id="R3"))
    network.add_edge(RoadEdge("junction_b", "disaster_zone", 0.70, 2.2, road_id="R4"))
    network.add_edge(RoadEdge("junction_a", "junction_b", 0.35, 1.1, road_id="R5"))
    return network


if __name__ == "__main__":
    roads = build_demo_network()
    service = RoutingService(roads)
    print("NORMAL ROUTE")
    print(service.get_route("station", "disaster_zone"))

    print("\\nAFTER ROAD R3 IS BLOCKED")
    roads.set_road_blocked("R3", True)
    print(service.get_route("station", "disaster_zone"))
