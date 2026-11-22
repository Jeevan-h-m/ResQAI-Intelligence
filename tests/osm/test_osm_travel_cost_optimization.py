from gis.routing.graph import RoadEdge, RoadNetwork, RoadNode
from gis.resqai_planner import build_osm_response_plan


def test_lower_travel_cost_is_preferred(monkeypatch):

    # Create network
    network = RoadNetwork()

    network.add_node(RoadNode("BASE", 13.0000, 77.0000))
    network.add_node(RoadNode("ZONE_A", 13.0010, 77.0000))
    network.add_node(RoadNode("ZONE_B", 13.0020, 77.0000))

    # Zone A: 1 minute
    network.add_edge(
        RoadEdge("BASE", "ZONE_A", 1.0, 1.0,
                 is_bidirectional=True)
    )

    # Zone B: 5 minutes
    network.add_edge(
        RoadEdge("BASE", "ZONE_B", 5.0, 5.0,
                 is_bidirectional=True)
    )

    monkeypatch.setattr(
        "gis.resqai_planner.load_osm_road_network",
        lambda **kwargs: network,
    )

    payload = {
        "locations": [
            {"location_id": "BASE", "latitude": 13.0000,
             "longitude": 77.0000, "status": "operational"},
            {"location_id": "ZONE_A", "latitude": 13.0010,
             "longitude": 77.0000, "status": "operational"},
            {"location_id": "ZONE_B", "latitude": 13.0020,
             "longitude": 77.0000, "status": "operational"},
        ],
        "resources": [
            {
                "resource_id": "AMB001",
                "resource_type": "ambulance",
                "location_id": "BASE",
                "available_quantity": 3,
                "status": "available",
            }
        ],
        "resource_requirements": [
            {
                "requirement_id": "REQ001",
                "zone_id": "ZONE_A",
                "resource_type": "ambulance",
                "required_quantity": 2,
                "priority": 5,
            },
            {
                "requirement_id": "REQ002",
                "zone_id": "ZONE_B",
                "resource_type": "ambulance",
                "required_quantity": 2,
                "priority": 5,
            },
        ],
        "osm_road_closures": {"blocked_segment_ids": []},
    }

    result = build_osm_response_plan(
        unified_payload=payload,
        radius_m=1500,
        cache_dir=None,
    )

    routes = result["routes_checked"]
    allocation = result["allocation"]

    # Both routes must be reachable
    assert routes["BASE->ZONE_A"]["found"]
    assert routes["BASE->ZONE_B"]["found"]

    assert allocation["status"] == "optimal"

    allocations = allocation["allocations"]

    zone_a_quantity = sum(
        x["quantity"] for x in allocations
        if x["zone_id"] == "ZONE_A"
    )

    zone_b_quantity = sum(
        x["quantity"] for x in allocations
        if x["zone_id"] == "ZONE_B"
    )

    # Equal priority: closer zone gets preference
    assert zone_a_quantity == 2
    assert zone_b_quantity == 1

    print("\nTravel-cost optimization test passed!")
    print("Zone A: 2 ambulances (1-minute route).")
    print("Zone B: 1 ambulance (5-minute route).")