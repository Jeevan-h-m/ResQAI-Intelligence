
"""Test priority-based allocation across reachable disaster zones."""

from gis.routing.graph import RoadEdge, RoadNetwork, RoadNode
from gis.resqai_planner import build_osm_response_plan


def test_higher_priority_zone_gets_resources(monkeypatch):

    # 1. Create synthetic road network
    network = RoadNetwork()

    network.add_node(RoadNode("BASE", 13.0000, 77.0000))
    network.add_node(RoadNode("ZONE_A", 13.0010, 77.0000))
    network.add_node(RoadNode("ZONE_B", 13.0020, 77.0000))

    # Zone A is closer (1 minute)
    network.add_edge(
        RoadEdge(
            "BASE", "ZONE_A",
            1.0, 1.0,
            is_bidirectional=True,
        )
    )

    # Zone B is farther (5 minutes)
    network.add_edge(
        RoadEdge(
            "BASE", "ZONE_B",
            5.0, 5.0,
            is_bidirectional=True,
        )
    )

    # 2. Mock external OSM network loading
    monkeypatch.setattr(
        "gis.resqai_planner.load_osm_road_network",
        lambda **kwargs: network,
    )

    # 3. Prepare test data
    payload = {
        "locations": [
            {
                "location_id": "BASE",
                "latitude": 13.0000,
                "longitude": 77.0000,
                "status": "operational",
            },
            {
                "location_id": "ZONE_A",
                "latitude": 13.0010,
                "longitude": 77.0000,
                "status": "operational",
            },
            {
                "location_id": "ZONE_B",
                "latitude": 13.0020,
                "longitude": 77.0000,
                "status": "operational",
            },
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
                "priority": 3,
            },
            {
                "requirement_id": "REQ002",
                "zone_id": "ZONE_B",
                "resource_type": "ambulance",
                "required_quantity": 3,
                "priority": 5,
            },
        ],

        "osm_road_closures": {
            "blocked_segment_ids": []
        },
    }

    # 4. Generate response plan
    result = build_osm_response_plan(
        unified_payload=payload,
        radius_m=1500,
        cache_dir=None,
    )

    routes = result["routes_checked"]
    allocation = result["allocation"]

    # 5. Verify both zones are reachable
    assert routes["BASE->ZONE_A"]["found"] is True
    assert routes["BASE->ZONE_B"]["found"] is True

    # 6. Verify optimizer result
    assert allocation["status"] == "optimal"

    allocations = allocation["allocations"]

    zone_b_quantity = sum(
        row["quantity"]
        for row in allocations
        if row["zone_id"] == "ZONE_B"
    )

    zone_a_quantity = sum(
        row["quantity"]
        for row in allocations
        if row["zone_id"] == "ZONE_A"
    )

    # Higher-priority Zone B receives all resources
    assert zone_b_quantity == 3

    # Lower-priority Zone A receives none
    assert zone_a_quantity == 0

    # 7. Verify unmet demand
    unmet = allocation["unmet_demands"]

    zone_a_unmet = next(
        row for row in unmet
        if row["zone_id"] == "ZONE_A"
    )

    assert zone_a_unmet["unmet_quantity"] == 2

    print("\nPriority allocation test passed!")
    print("Zone A: Priority 3, 0 ambulances allocated.")
    print("Zone B: Priority 5, 3 ambulances allocated.")
    print("Zone A unmet demand: 2 ambulances.")
