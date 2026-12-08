"""Integration test for mixed reachable and unreachable disaster zones."""

from gis.routing.graph import RoadEdge, RoadNetwork, RoadNode
from gis.resqai_planner import build_osm_response_plan


def test_mixed_reachability_resource_allocation(monkeypatch):
    # --------------------------------------------------
    # 1. Create a synthetic road network
    # --------------------------------------------------

    network = RoadNetwork()

    network.add_node(
        RoadNode("BASE_NODE", 13.0000, 77.0000)
    )

    network.add_node(
        RoadNode("ZONE_A_NODE", 13.0010, 77.0010)
    )

    network.add_node(
        RoadNode("ZONE_B_NODE", 13.0020, 77.0020)
    )

    # Only Zone A is connected to the resource base.
    # Zone B is intentionally disconnected.

    network.add_edge(
        RoadEdge(
            from_node="BASE_NODE",
            to_node="ZONE_A_NODE",
            distance_km=1.0,
            travel_time_min=2.0,
            is_bidirectional=True,
        )
    )

    # --------------------------------------------------
    # 2. Replace real OSM loading with our test network
    # --------------------------------------------------

    monkeypatch.setattr(
        "gis.resqai_planner.load_osm_road_network",
        lambda **kwargs: network,
    )

    # --------------------------------------------------
    # 3. Prepare locations, resources and demands
    # --------------------------------------------------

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
                "longitude": 77.0010,
                "status": "operational",
            },
            {
                "location_id": "ZONE_B",
                "latitude": 13.0020,
                "longitude": 77.0020,
                "status": "operational",
            },
        ],

        "resources": [
            {
                "resource_id": "AMB001",
                "resource_type": "ambulance",
                "location_id": "BASE",
                "available_quantity": 2,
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

        "osm_road_closures": {
            "blocked_segment_ids": []
        },
    }

    # --------------------------------------------------
    # 4. Build the complete OSM response plan
    # --------------------------------------------------

    result = build_osm_response_plan(
        unified_payload=payload,
        radius_m=1500,
        cache_dir=None,
    )

    routes = result["routes_checked"]
    allocation = result["allocation"]

    # --------------------------------------------------
    # 5. Verify routing results
    # --------------------------------------------------

    assert routes["BASE->ZONE_A"]["found"] is True

    assert routes["BASE->ZONE_B"]["found"] is False

    # --------------------------------------------------
    # 6. Verify resource allocation
    # --------------------------------------------------

    assert allocation["status"] == "optimal"

    allocations = allocation["allocations"]

    # Zone A must receive resources.
    assert any(
        row["zone_id"] == "ZONE_A"
        for row in allocations
    )

    # Zone B must not receive resources.
    assert not any(
        row["zone_id"] == "ZONE_B"
        for row in allocations
    )

    # All available resources should go to Zone A.
    zone_a_quantity = sum(
        row["quantity"]
        for row in allocations
        if row["zone_id"] == "ZONE_A"
    )

    assert zone_a_quantity == 2

    # --------------------------------------------------
    # 7. Verify unmet demand
    # --------------------------------------------------

    unmet = allocation["unmet_demands"]

    zone_b_unmet = next(
        row for row in unmet
        if row["zone_id"] == "ZONE_B"
    )

    assert zone_b_unmet["unmet_quantity"] == 2

    print("\nMixed reachability integration test passed!")
    print("Zone A: Reachable and allocated 2 ambulances.")
    print("Zone B: Unreachable and 2 ambulances remain unmet.")
def test_planner_returns_skipped_osm_segments(monkeypatch):
    """Planner should report unknown Digital Twin OSM closures."""

    network = RoadNetwork()

    network.add_node(
        RoadNode("BASE_NODE", 13.0000, 77.0000)
    )

    network.add_node(
        RoadNode("ZONE_NODE", 13.0010, 77.0010)
    )

    valid_segment = "osm:12345:100:200"
    stale_segment = "osm:99999:300:400"

    network.add_edge(
        RoadEdge(
            from_node="BASE_NODE",
            to_node="ZONE_NODE",
            distance_km=1.0,
            travel_time_min=2.0,
            road_id=valid_segment,
            is_bidirectional=True,
        )
    )

    monkeypatch.setattr(
        "gis.resqai_planner.load_osm_road_network",
        lambda **kwargs: network,
    )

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
                "longitude": 77.0010,
                "status": "operational",
            },
        ],
        "resources": [
            {
                "resource_id": "AMB001",
                "resource_type": "ambulance",
                "location_id": "BASE",
                "available_quantity": 2,
                "status": "available",
            }
        ],
        "resource_requirements": [
            {
                "requirement_id": "REQ001",
                "zone_id": "ZONE_A",
                "resource_type": "ambulance",
                "required_quantity": 1,
                "priority": 5,
            }
        ],
        "osm_road_closures": {
            "blocked_segment_ids": [
                valid_segment,
                stale_segment,
            ]
        },
    }

    result = build_osm_response_plan(
        unified_payload=payload,
        radius_m=1500,
        cache_dir=None,
    )

    assert result["blocked_osm_segments"] == [valid_segment]
    assert result["skipped_osm_segments"] == [stale_segment]
    assert network.edges[0].blocked is True
