"""Generalization tests (A-H) for input-driven, zone-agnostic GIS routing and optimization."""
from __future__ import annotations

from fastapi.testclient import TestClient

import backend.app.integrations.routing_client as routing_client
import gis.resqai_planner as planner
from backend.app.main import app
from gis.routing.graph import RoadEdge, RoadNetwork, RoadNode

client = TestClient(app)


def _grid_network(base_lat: float, base_lon: float, points: dict[str, tuple[float, float]]) -> RoadNetwork:
    """Build a small connected OSM-shaped RoadNetwork connecting the given named points."""
    net = RoadNetwork()
    names = list(points.keys())
    for name, (lat, lon) in points.items():
        net.add_node(RoadNode(name, lat, lon))
    # Connect hub (first node) to all other nodes bidirectionally.
    hub = names[0]
    for idx, other in enumerate(names[1:], start=1):
        net.add_edge(
            RoadEdge(
                hub,
                other,
                distance_km=0.8 * idx,
                travel_time_min=1.5 * idx,
                road_id=f"osm:{1000 + idx}:{hub}:{other}",
                is_bidirectional=True,
                geometry=(points[hub], points[other]),
            )
        )
    return net


def _mock_osm(monkeypatch, net: RoadNetwork, captured: dict | None = None):
    def fake_loader(**kwargs):
        if captured is not None:
            captured.update(kwargs)
        return net

    monkeypatch.setattr(planner, "load_osm_road_network", fake_loader)
    monkeypatch.setattr(routing_client, "load_osm_closures", lambda: {"blocked_segment_ids": []})


def test_a_two_arbitrary_zones(monkeypatch):
    pts = {
        "HUB": (47.3769, 8.5417),
        "ALPHA": (47.3800, 8.5450),
        "BETA": (47.3730, 8.5380),
    }
    _mock_osm(monkeypatch, _grid_network(47.3769, 8.5417, pts))

    payload = {
        "disaster": {
            "disaster_id": "DIS-ZRH-01",
            "disaster_type": "earthquake",
            "disaster_name": "Zurich Drill",
            "latitude": 47.3769,
            "longitude": 8.5417,
            "severity": 5.4,
            "data_source": "user_supplied",
        },
        "affected_zones": [
            {
                "zone_id": "SECTOR_ALPHA",
                "latitude": 47.3800,
                "longitude": 8.5450,
                "priority": 4,
                "resource_requirements": [{"resource_type": "ambulance", "required_quantity": 1}],
            },
            {
                "zone_id": "SECTOR_BETA",
                "latitude": 47.3730,
                "longitude": 8.5380,
                "priority": 3,
                "resource_requirements": [{"resource_type": "ambulance", "required_quantity": 1}],
            },
        ],
        "facilities": [
            {
                "facility_id": "FAC_ZRH_1",
                "facility_type": "hospital",
                "latitude": 47.3769,
                "longitude": 8.5417,
                "available_resources": [
                    {"resource_id": "R_AMB_1", "resource_type": "ambulance", "quantity": 3}
                ],
            }
        ],
    }

    resp = client.post("/api/v1/gis/plan-generic", json=payload)
    assert resp.status_code == 200, resp.text
    plan = resp.json()
    assert "FAC_ZRH_1->SECTOR_ALPHA" in plan["routes_checked"]
    assert "FAC_ZRH_1->SECTOR_BETA" in plan["routes_checked"]
    allocated_zones = {a["zone_id"] for a in plan["allocation"]["allocations"]}
    assert allocated_zones == {"SECTOR_ALPHA", "SECTOR_BETA"}


def test_b_five_zones_with_varied_priorities_and_demands(monkeypatch):
    pts = {
        "DEPOT": (48.8566, 2.3522),
        "Z1": (48.8600, 2.3550),
        "Z2": (48.8530, 2.3490),
        "Z3": (48.8620, 2.3450),
        "Z4": (48.8500, 2.3600),
        "Z5": (48.8580, 2.3620),
    }
    _mock_osm(monkeypatch, _grid_network(48.8566, 2.3522, pts))

    zone_defs = [
        ("Z_NORTH", 48.8600, 2.3550, 5, "ambulance", 1),
        ("Z_EAST", 48.8530, 2.3490, 4, "rescue_team", 1),
        ("Z_SOUTH", 48.8620, 2.3450, 3, "ambulance", 1),
        ("Z_WEST", 48.8500, 2.3600, 2, "medical_kit", 5),
        ("Z_CENTER", 48.8580, 2.3620, 1, "medical_kit", 5),
    ]
    payload = {
        "disaster": {
            "disaster_id": "DIS-PAR-05",
            "disaster_type": "earthquake",
            "latitude": 48.8566,
            "longitude": 2.3522,
        },
        "affected_zones": [
            {
                "zone_id": zid,
                "latitude": lat,
                "longitude": lon,
                "priority": prio,
                "resource_requirements": [{"resource_type": rtype, "required_quantity": qty}],
            }
            for zid, lat, lon, prio, rtype, qty in zone_defs
        ],
        "facilities": [
            {
                "facility_id": "FAC_PAR_HUB",
                "facility_type": "resource_station",
                "latitude": 48.8566,
                "longitude": 2.3522,
                "available_resources": [
                    {"resource_id": "R1", "resource_type": "ambulance", "quantity": 3},
                    {"resource_id": "R2", "resource_type": "rescue_team", "quantity": 2},
                    {"resource_id": "R3", "resource_type": "medical_kit", "quantity": 15},
                ],
            }
        ],
    }

    resp = client.post("/api/v1/gis/osm-plan", json=payload)
    assert resp.status_code == 200, resp.text
    plan = resp.json()
    for zid, *_ in zone_defs:
        assert f"FAC_PAR_HUB->{zid}" in plan["routes_checked"]
        assert plan["routes_checked"][f"FAC_PAR_HUB->{zid}"]["found"] is True
    assert {a["zone_id"] for a in plan["allocation"]["allocations"]} == {z[0] for z in zone_defs}


def test_c_arbitrary_renamed_zone_ids(monkeypatch):
    pts = {"BASE_X": (41.9028, 12.4964), "WARD_9": (41.9060, 12.5000), "VALLEY_Q": (41.9000, 12.4920)}
    _mock_osm(monkeypatch, _grid_network(41.9028, 12.4964, pts))

    payload = {
        "disaster": {"disaster_id": "ROM-99", "disaster_type": "earthquake", "latitude": 41.9028, "longitude": 12.4964},
        "affected_zones": [
            {
                "zone_id": "FOO_WARD_9",
                "latitude": 41.9060,
                "longitude": 12.5000,
                "priority": 5,
                "resource_requirements": [{"resource_type": "water_tanker", "required_quantity": 2}],
            },
            {
                "zone_id": "BAR_VALLEY_X",
                "latitude": 41.9000,
                "longitude": 12.4920,
                "priority": 2,
                "resource_requirements": [{"resource_type": "water_tanker", "required_quantity": 1}],
            },
        ],
        "facilities": [
            {
                "facility_id": "STAGING_OMEGA",
                "facility_type": "supply_depot",
                "latitude": 41.9028,
                "longitude": 12.4964,
                "available_resources": [{"resource_id": "WT1", "resource_type": "water_tanker", "quantity": 4}],
            }
        ],
    }

    resp = client.post("/api/v1/gis/plan-generic", json=payload)
    assert resp.status_code == 200, resp.text
    allocs = resp.json()["allocation"]["allocations"]
    assert {a["zone_id"] for a in allocs} == {"FOO_WARD_9", "BAR_VALLEY_X"}


def test_d_coordinates_changed_switches_osm_region(monkeypatch):
    # First Lisbon (38.7223, -9.1393), then Nairobi (-1.2921, 36.8219)
    captured_lisbon = {}
    _mock_osm(
        monkeypatch,
        _grid_network(38.7223, -9.1393, {"H": (38.7223, -9.1393), "Z": (38.7250, -9.1420)}),
        captured_lisbon,
    )
    resp1 = client.post(
        "/api/v1/gis/plan-generic",
        json={
            "disaster": {"disaster_id": "LIS-1", "disaster_type": "earthquake", "latitude": 38.7223, "longitude": -9.1393},
            "affected_zones": [{"zone_id": "Z_LIS", "latitude": 38.7250, "longitude": -9.1420, "priority": 3}],
            "facilities": [{"facility_id": "F_LIS", "latitude": 38.7223, "longitude": -9.1393}],
        },
    )
    assert resp1.status_code == 200
    assert 38.0 <= captured_lisbon["latitude"] <= 39.5
    assert -10.0 <= captured_lisbon["longitude"] <= -8.5

    captured_nairobi = {}
    _mock_osm(
        monkeypatch,
        _grid_network(-1.2921, 36.8219, {"H": (-1.2921, 36.8219), "Z": (-1.2950, 36.8250)}),
        captured_nairobi,
    )
    resp2 = client.post(
        "/api/v1/gis/plan-generic",
        json={
            "disaster": {"disaster_id": "NBO-1", "disaster_type": "earthquake", "latitude": -1.2921, "longitude": 36.8219},
            "affected_zones": [{"zone_id": "Z_NBO", "latitude": -1.2950, "longitude": 36.8250, "priority": 3}],
            "facilities": [{"facility_id": "F_NBO", "latitude": -1.2921, "longitude": 36.8219}],
        },
    )
    assert resp2.status_code == 200
    assert -2.0 <= captured_nairobi["latitude"] <= -0.5
    assert 36.0 <= captured_nairobi["longitude"] <= 37.5


def test_e_resource_shortage_reports_unmet_demand_and_reason(monkeypatch):
    pts = {"H": (52.5200, 13.4050), "Z1": (52.5220, 13.4080), "Z2": (52.5180, 13.4020)}
    _mock_osm(monkeypatch, _grid_network(52.5200, 13.4050, pts))

    resp = client.post(
        "/api/v1/gis/plan-generic",
        json={
            "disaster": {"disaster_id": "BER-SHORT", "disaster_type": "earthquake", "latitude": 52.5200, "longitude": 13.4050},
            "affected_zones": [
                {
                    "zone_id": "Z_HIGH",
                    "latitude": 52.5220,
                    "longitude": 13.4080,
                    "priority": 5,
                    "resource_requirements": [{"resource_type": "ambulance", "required_quantity": 3}],
                },
                {
                    "zone_id": "Z_LOW",
                    "latitude": 52.5180,
                    "longitude": 13.4020,
                    "priority": 1,
                    "resource_requirements": [{"resource_type": "ambulance", "required_quantity": 3}],
                },
            ],
            "facilities": [
                {
                    "facility_id": "F_BER",
                    "latitude": 52.5200,
                    "longitude": 13.4050,
                    "available_resources": [{"resource_id": "AMB_1", "resource_type": "ambulance", "quantity": 4}],
                }
            ],
        },
    )
    assert resp.status_code == 200, resp.text
    alloc = resp.json()["allocation"]
    assert alloc["allocation_outcome"] == "partially_allocated"
    total_allocated = sum(a["quantity"] for a in alloc["allocations"])
    assert total_allocated == 4
    assert len(alloc["unmet_demands"]) == 1
    assert alloc["unmet_demands"][0]["zone_id"] == "Z_LOW"
    assert alloc["unmet_demands"][0]["unmet_quantity"] == 2
    assert alloc["unmet_demands"][0]["reason"] == "insufficient_available_inventory"


def test_f_unreachable_zone_excluded_from_allocation(monkeypatch):
    # Z_FAR is > 2000m from any node in the network
    pts = {"H": (37.7749, -122.4194), "Z_NEAR": (37.7760, -122.4180)}
    _mock_osm(monkeypatch, _grid_network(37.7749, -122.4194, pts))

    resp = client.post(
        "/api/v1/gis/plan-generic",
        json={
            "disaster": {"disaster_id": "SFO-UNREACH", "disaster_type": "earthquake", "latitude": 37.7749, "longitude": -122.4194},
            "affected_zones": [
                {
                    "zone_id": "Z_NEAR",
                    "latitude": 37.7760,
                    "longitude": -122.4180,
                    "priority": 3,
                    "resource_requirements": [{"resource_type": "ambulance", "required_quantity": 1}],
                },
                {
                    "zone_id": "Z_FAR",
                    "latitude": 37.9000,
                    "longitude": -122.6000,
                    "priority": 5,
                    "resource_requirements": [{"resource_type": "ambulance", "required_quantity": 2}],
                },
            ],
            "facilities": [
                {
                    "facility_id": "F_SFO",
                    "latitude": 37.7749,
                    "longitude": -122.4194,
                    "available_resources": [{"resource_id": "AMB_SF", "resource_type": "ambulance", "quantity": 5}],
                }
            ],
            "max_snap_distance_m": 2000.0,
        },
    )
    assert resp.status_code == 200, resp.text
    plan = resp.json()
    assert "Z_FAR" in plan["out_of_network_locations"]
    assert plan["routes_checked"]["F_SFO->Z_FAR"]["found"] is False
    assert all(a["zone_id"] != "Z_FAR" for a in plan["allocation"]["allocations"])
    assert any(u["zone_id"] == "Z_FAR" for u in plan["allocation"]["unmet_demands"])


def test_g_non_earthquake_disaster_types_flood_and_wildfire(monkeypatch):
    pts = {"H": (29.7604, -95.3698), "Z": (29.7630, -95.3720)}
    _mock_osm(monkeypatch, _grid_network(29.7604, -95.3698, pts))

    for dtype in ("flood", "wildfire"):
        resp = client.post(
            "/api/v1/gis/plan-generic",
            json={
                "disaster": {
                    "disaster_id": f"HOU-{dtype.upper()}",
                    "disaster_type": dtype,
                    "disaster_name": f"Houston {dtype}",
                    "latitude": 29.7604,
                    "longitude": -95.3698,
                    "severity": "high",
                },
                "affected_zones": [
                    {
                        "zone_id": "BAYOU_ZONE",
                        "latitude": 29.7630,
                        "longitude": -95.3720,
                        "priority": 4,
                        "resource_requirements": [{"resource_type": "rescue_boat", "required_quantity": 2}],
                    }
                ],
                "facilities": [
                    {
                        "facility_id": "STAGING_HOU",
                        "latitude": 29.7604,
                        "longitude": -95.3698,
                        "available_resources": [{"resource_id": "BOAT_1", "resource_type": "rescue_boat", "quantity": 2}],
                    }
                ],
            },
        )
        assert resp.status_code == 200, resp.text
        plan = resp.json()
        assert plan["disaster"]["disaster_type"] == dtype
        assert plan["allocation"]["allocations"][0]["quantity"] == 2


def test_h_dynamic_road_block_recalculates_route_and_allocation(monkeypatch):
    # Triangle network: H -> Z direct (1.0 min, osm:1:H:Z) and H -> M -> Z detour (5.0 min)
    net = RoadNetwork()
    net.add_node(RoadNode("H", 34.0522, -118.2437))
    net.add_node(RoadNode("M", 34.0540, -118.2400))
    net.add_node(RoadNode("Z", 34.0550, -118.2437))
    net.add_edge(RoadEdge("H", "Z", 0.5, 1.0, road_id="osm:1:H:Z", is_bidirectional=True))
    net.add_edge(RoadEdge("H", "M", 1.5, 2.5, road_id="osm:2:H:M", is_bidirectional=True))
    net.add_edge(RoadEdge("M", "Z", 1.5, 2.5, road_id="osm:3:M:Z", is_bidirectional=True))

    monkeypatch.setattr(planner, "load_osm_road_network", lambda **kwargs: net)

    payload = {
        "disaster": {"disaster_id": "LAX-DYN", "disaster_type": "earthquake", "latitude": 34.0522, "longitude": -118.2437},
        "affected_zones": [
            {
                "zone_id": "Z_LA",
                "latitude": 34.0550,
                "longitude": -118.2437,
                "priority": 4,
                "resource_requirements": [{"resource_type": "ambulance", "required_quantity": 1}],
            }
        ],
        "facilities": [
            {
                "facility_id": "F_LA",
                "latitude": 34.0522,
                "longitude": -118.2437,
                "available_resources": [{"resource_id": "AMB_LA", "resource_type": "ambulance", "quantity": 1}],
            }
        ],
    }

    monkeypatch.setattr(routing_client, "load_osm_closures", lambda: {"blocked_segment_ids": []})
    r1 = client.post("/api/v1/gis/plan-generic", json=payload)
    assert r1.status_code == 200
    assert r1.json()["routes_checked"]["F_LA->Z_LA"]["path"] == ["H", "Z"]
    assert r1.json()["allocation"]["allocations"][0]["travel_cost"] == 60

    # Rebuild network (or block direct edge via closure state)
    net2 = RoadNetwork()
    net2.add_node(RoadNode("H", 34.0522, -118.2437))
    net2.add_node(RoadNode("M", 34.0540, -118.2400))
    net2.add_node(RoadNode("Z", 34.0550, -118.2437))
    net2.add_edge(RoadEdge("H", "Z", 0.5, 1.0, road_id="osm:1:H:Z", is_bidirectional=True))
    net2.add_edge(RoadEdge("H", "M", 1.5, 2.5, road_id="osm:2:H:M", is_bidirectional=True))
    net2.add_edge(RoadEdge("M", "Z", 1.5, 2.5, road_id="osm:3:M:Z", is_bidirectional=True))
    monkeypatch.setattr(planner, "load_osm_road_network", lambda **kwargs: net2)
    monkeypatch.setattr(routing_client, "load_osm_closures", lambda: {"blocked_segment_ids": ["osm:1:H:Z"]})

    r2 = client.post("/api/v1/gis/plan-generic", json=payload)
    assert r2.status_code == 200
    assert r2.json()["routes_checked"]["F_LA->Z_LA"]["path"] == ["H", "M", "Z"]
    assert r2.json()["allocation"]["allocations"][0]["travel_cost"] == 300
