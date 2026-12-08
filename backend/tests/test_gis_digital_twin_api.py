from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.api import gis_routes, digital_twin_routes

client = TestClient(app)

OSM_SEGMENT_ID = "osm:362206700:11854384388:263155937"

REALISTIC_OSM_PAYLOAD = {
    "radius_m": 1500,
    "fallback_speed_kmh": 30.0,
    "locations": [
        {
            "location_id": "LOC001",
            "name": "Ambulance Station A",
            "location_type": "resource_station",
            "latitude": 12.9716,
            "longitude": 77.5946,
            "status": "operational",
        },
        {
            "location_id": "LOC002",
            "name": "Disaster Zone A",
            "location_type": "disaster_zone",
            "latitude": 12.98,
            "longitude": 77.595,
            "status": "operational",
        },
        {
            "location_id": "LOC003",
            "name": "Disaster Zone B",
            "location_type": "disaster_zone",
            "latitude": 12.985,
            "longitude": 77.605,
            "status": "operational",
        },
        {
            "location_id": "LOC004",
            "name": "Hospital A",
            "location_type": "hospital",
            "latitude": 12.975,
            "longitude": 77.6,
            "status": "operational",
        },
    ],
    "resources": [
        {
            "resource_id": "RES001",
            "resource_type": "ambulance",
            "location_id": "LOC001",
            "available_quantity": 3,
            "status": "available",
            "unit": "vehicle",
        },
        {
            "resource_id": "RES002",
            "resource_type": "rescue_team",
            "location_id": "LOC001",
            "available_quantity": 2,
            "status": "available",
            "unit": "team",
        },
    ],
    "resource_requirements": [
        {
            "requirement_id": "REQ001",
            "zone_id": "LOC002",
            "resource_type": "ambulance",
            "required_quantity": 2,
            "priority": 5,
        },
        {
            "requirement_id": "REQ002",
            "zone_id": "LOC003",
            "resource_type": "ambulance",
            "required_quantity": 2,
            "priority": 4,
        },
    ],
}


# Digital Twin API tests

def test_get_digital_twin_state_success(monkeypatch):
    fake_state = {
        "metadata": {"twin_id": "RESQAI-TWIN-001"},
        "disaster_events": [],
        "warnings": ["Database unavailable"],
        "road_network": {"nodes": [], "roads": []},
        "osm_road_closures": [],
        "locations": [],
        "resources": [],
        "resource_requirements": [],
    }

    monkeypatch.setattr(
        digital_twin_routes,
        "build_twin_state",
        lambda: fake_state,
    )

    monkeypatch.setattr(
        digital_twin_routes,
        "validate_twin_state",
        lambda state: ([], []),
    )

    response = client.get("/api/v1/digital-twin/state")

    assert response.status_code == 200, response.text
    assert response.json()["metadata"]["twin_id"] == "RESQAI-TWIN-001"
    assert response.json()["disaster_events"] == []


def test_block_osm_road_success(monkeypatch):
    monkeypatch.setattr(
        digital_twin_routes,
        "set_osm_segment_blocked",
        lambda segment_id, blocked: {
            "blocked_osm_segments": [segment_id],
        },
    )

    response = client.post(
        "/api/v1/digital-twin/roads/block",
        json={"segment_id": OSM_SEGMENT_ID},
    )

    assert response.status_code == 200
    assert response.json()["status"] == "blocked"
    assert response.json()["segment_id"] == OSM_SEGMENT_ID


def test_unblock_osm_road_success(monkeypatch):
    monkeypatch.setattr(
        digital_twin_routes,
        "set_osm_segment_blocked",
        lambda segment_id, blocked: {
            "blocked_osm_segments": [],
        },
    )

    response = client.post(
        "/api/v1/digital-twin/roads/unblock",
        json={"segment_id": OSM_SEGMENT_ID},
    )

    assert response.status_code == 200
    assert response.json()["status"] == "open"
    assert response.json()["segment_id"] == OSM_SEGMENT_ID


def test_block_invalid_osm_road(monkeypatch):
    def invalid_segment(segment_id, blocked):
        raise ValueError("Invalid OSM segment ID")

    monkeypatch.setattr(
        digital_twin_routes,
        "set_osm_segment_blocked",
        invalid_segment,
    )

    response = client.post(
        "/api/v1/digital-twin/roads/block",
        json={"segment_id": "INVALID"},
    )

    assert response.status_code == 422


# GIS OSM planning API tests

def test_osm_plan_success(monkeypatch):
    fake_plan = {
        "routing_source": "OpenStreetMap",
        "routing_metric": "travel_time_min",
        "travel_cost_unit": "seconds",
        "blocked_osm_segments": [],
        "skipped_osm_segments": [],
        "routes_checked": {},
        "allocation": {},
    }

    monkeypatch.setattr(
        gis_routes,
        "create_osm_plan",
        lambda payload: fake_plan,
    )

    response = client.post(
        "/api/v1/gis/osm-plan",
        json=REALISTIC_OSM_PAYLOAD,
    )

    assert response.status_code == 200
    assert response.json()["routing_source"] == "OpenStreetMap"
    assert response.json()["skipped_osm_segments"] == []


def test_osm_plan_invalid_payload(monkeypatch):
    def invalid_payload(payload):
        raise ValueError("Invalid OSM planning input")

    monkeypatch.setattr(
        gis_routes,
        "create_osm_plan",
        invalid_payload,
    )

    response = client.post(
        "/api/v1/gis/osm-plan",
        json={},
    )

    assert response.status_code == 422


def test_osm_plan_internal_error(monkeypatch):
    def internal_error(payload):
        raise RuntimeError("Simulated OSM service failure")

    monkeypatch.setattr(
        gis_routes,
        "create_osm_plan",
        internal_error,
    )

    response = client.post(
        "/api/v1/gis/osm-plan",
        json=REALISTIC_OSM_PAYLOAD,
    )

    assert response.status_code == 500


# GIS Recalculate & Route Changes tests


def test_recalculate_simulated_lists_unreachable_routes():
    response = client.post("/api/v1/gis/recalculate", json={"mode": "simulated"})

    assert response.status_code == 200, response.text
    data = response.json()
    routes_checked = data["plan"]["routes_checked"]
    expected_unreachable = {
        key for key, route in routes_checked.items() if not route.get("found", True)
    }

    assert set(data["unreachable_routes"]) == expected_unreachable
    assert len(data["unreachable_routes"]) > 0
    assert "LOC001->LOC003" in data["unreachable_routes"]


def test_recalculate_with_synthetic_baseline_returns_route_changes(monkeypatch):
    synthetic_baseline = {
        "travel_cost_unit": "seconds",
        "routes_checked": {
            "LOC001->LOC002": {
                "found": True,
                "path": ["NODE001", "NODE003"],
                "total_cost": 4.5333,
                "metric": "travel_time_min",
            },
            "LOC001->LOC003": {
                "found": True,
                "path": ["NODE001", "NODE002"],
                "total_cost": 3.0,
                "metric": "travel_time_min",
            },
            "LOC001->LOC004": {
                "found": False,
                "path": [],
                "total_cost": None,
                "metric": "travel_time_min",
            },
            "LOC001->LOC005": {
                "found": True,
                "path": ["NODE001", "NODE005"],
                "total_cost": 5.0,
                "metric": "travel_time_min",
            },
            "LOC001->LOC006": {
                "found": True,
                "path": ["NODE001", "NODE006"],
                "total_cost": 2.0,
                "metric": "travel_time_min",
            },
        },
    }

    new_plan = {
        "travel_cost_unit": "seconds",
        "routes_checked": {
            "LOC001->LOC002": {
                "found": True,
                "path": ["NODE001", "NODE004", "NODE003"],
                "total_cost": 4.5833,
                "metric": "travel_time_min",
            },
            "LOC001->LOC003": {
                "found": False,
                "path": [],
                "total_cost": None,
                "metric": "travel_time_min",
            },
            "LOC001->LOC004": {
                "found": True,
                "path": ["NODE001", "NODE004"],
                "total_cost": 4.0,
                "metric": "travel_time_min",
            },
            "LOC001->LOC005": {
                "found": True,
                "path": ["NODE001", "NODE005"],
                "total_cost": 6.0,
                "metric": "travel_time_min",
            },
            "LOC001->LOC006": {
                "found": True,
                "path": ["NODE001", "NODE006"],
                "total_cost": 2.0,
                "metric": "travel_time_min",
            },
        },
        "allocation": {"allocations": [], "unmet_demands": []},
    }

    monkeypatch.setattr(gis_routes, "create_simulated_plan", lambda payload: new_plan)

    response = client.post(
        "/api/v1/gis/recalculate",
        json={"mode": "simulated", "baseline_plan": synthetic_baseline},
    )

    assert response.status_code == 200, response.text
    data = response.json()
    changes = {c["route"]: c for c in data["route_changes"]}

    assert changes["LOC001->LOC002"]["status"] == "rerouted"
    assert changes["LOC001->LOC002"]["previous_seconds"] == 272.0
    assert changes["LOC001->LOC002"]["new_seconds"] == 275.0
    assert changes["LOC001->LOC002"]["delta_seconds"] == 3.0

    assert changes["LOC001->LOC003"]["status"] == "unreachable"
    assert changes["LOC001->LOC003"]["new_seconds"] is None

    assert changes["LOC001->LOC004"]["status"] == "newly_reachable"
    assert changes["LOC001->LOC004"]["previous_seconds"] is None
    assert changes["LOC001->LOC004"]["new_seconds"] == 240.0

    assert changes["LOC001->LOC005"]["status"] == "slower"
    assert changes["LOC001->LOC005"]["delta_seconds"] == 60.0

    assert changes["LOC001->LOC006"]["status"] == "unchanged"
    assert changes["LOC001->LOC006"]["delta_seconds"] == 0.0


def test_osm_plan_selected_pearsall_event_uses_pearsall_dataset_and_osm_network(monkeypatch):
    import gis.resqai_planner as planner
    import backend.app.integrations.routing_client as routing_client
    from gis.routing.graph import RoadEdge, RoadNetwork, RoadNode

    # Build a synthetic OSM-shaped RoadNetwork located in Pearsall, Texas (NOT Bengaluru).
    pearsall_net = RoadNetwork()
    pearsall_net.add_node(RoadNode("TX_OSM_EMS", 28.895, -99.088))
    pearsall_net.add_node(RoadNode("TX_OSM_EPI", 28.876, -98.938))
    pearsall_net.add_edge(RoadEdge(
        "TX_OSM_EMS",
        "TX_OSM_EPI",
        15.0,
        12.0,
        road_id="osm:999001:TX_OSM_EMS:TX_OSM_EPI",
        is_bidirectional=True,
        geometry=((28.895, -99.088), (28.876, -98.938)),
    ))

    captured_osm_call = {}

    def fake_load_osm_road_network(**kwargs):
        captured_osm_call.update(kwargs)
        return pearsall_net

    monkeypatch.setattr(planner, "load_osm_road_network", fake_load_osm_road_network)
    monkeypatch.setattr(routing_client, "load_osm_closures", lambda: {"blocked_segment_ids": []})

    # Even if the caller passes Bengaluru Digital Twin locations, selecting Pearsall
    # must switch to test_datasets/pearsall_texas/ and Pearsall coordinates.
    payload = {
        "locations": [
            {
                "location_id": "LOC001",
                "name": "Bengaluru Station",
                "location_type": "resource_station",
                "latitude": 12.9716,
                "longitude": 77.5946,
                "status": "operational",
            }
        ],
        "resources": [],
        "resource_requirements": [],
        "selected_event": {
            "event_id": "tx2026waxmhq",
            "source_event_id": "tx2026waxmhq",
            "latitude": 28.876,
            "longitude": -98.938,
            "magnitude": 2.8,
            "place": "15 km E of Pearsall, Texas",
            "event_time": "2026-11-09T02:28:10Z",
            "data_source": "USGS",
        },
    }

    response = client.post("/api/v1/gis/osm-plan", json=payload)

    assert response.status_code == 200, response.text
    plan = response.json()

    # Must query OSM near Pearsall, Texas (~28.88, -98.98), not Bengaluru (~12.97, 77.59).
    assert 28.0 <= captured_osm_call["latitude"] <= 29.5
    assert -100.0 <= captured_osm_call["longitude"] <= -98.0

    mapped_ids = {loc["location_id"] for loc in plan["mapped_locations"]}
    assert "LOC001" not in mapped_ids
    assert "LOC_TX_PEA_EMS" in mapped_ids
    assert "ZONE_TX_EPICENTER" in mapped_ids

    assert plan["dataset_source"] == "test_datasets/pearsall_texas"
    assert plan["selected_event"]["event_id"] == "tx2026waxmhq"
    assert plan["provenance"]["road_network"] == "OpenStreetMap drivable road network"
    assert "LOC_TX_PEA_EMS->ZONE_TX_EPICENTER" in plan["routes_checked"]
    assert plan["routes_checked"]["LOC_TX_PEA_EMS->ZONE_TX_EPICENTER"]["found"] is True

    # Out-of-network facilities (Cotulla ~56 km, Lytle ~41 km) and unreachable zones (Dilley ~32 km)
    # must be marked unreachable and excluded from resource allocation.
    mapped_by_id = {loc["location_id"]: loc for loc in plan["mapped_locations"]}
    assert mapped_by_id["LOC_TX_COT_HOSP"]["osm_reachable"] is False
    assert mapped_by_id["LOC_TX_LYT_HOSP"]["osm_reachable"] is False
    assert mapped_by_id["ZONE_TX_DILLEY"]["osm_reachable"] is False
    assert "LOC_TX_COT_HOSP" in plan["out_of_network_locations"]
    assert "LOC_TX_LYT_HOSP" in plan["out_of_network_locations"]
    assert "ZONE_TX_DILLEY" in plan["out_of_network_locations"]

    assert plan["routes_checked"]["LOC_TX_COT_HOSP->ZONE_TX_EPICENTER"]["found"] is False
    assert plan["routes_checked"]["LOC_TX_PEA_EMS->ZONE_TX_DILLEY"]["found"] is False

    allocations = plan["allocation"]["allocations"]
    assert all(a["from_location_id"] not in {"LOC_TX_COT_HOSP", "LOC_TX_LYT_HOSP"} for a in allocations)
    assert all(a["zone_id"] != "ZONE_TX_DILLEY" for a in allocations)


def test_osm_plan_rejects_invalid_selected_event():
    response = client.post(
        "/api/v1/gis/osm-plan",
        json={
            "locations": [],
            "resources": [],
            "resource_requirements": [],
            "selected_event": {"event_id": "tx2026waxmhq"},
        },
    )

    assert response.status_code == 422


def test_frontend_api_timeout_and_cancellation_behavior():
    import json
    import shutil
    import subprocess
    from pathlib import Path

    node = shutil.which("node")
    assert node is not None, "Node.js is required to test Frontend/js/api.js"

    api_js = Path(__file__).resolve().parents[2] / "Frontend" / "js" / "api.js"
    script = f"""
const assert = require('assert');
const {{ API_CONFIG, ResQAPI }} = require({json.dumps(str(api_js))});

(async () => {{
  assert(API_CONFIG.gisTimeoutMs >= 120000, 'gisTimeoutMs should be at least 120000 ms');

  // 1. Timeout aborts with a clear TimeoutError (not "signal is aborted without reason").
  global.fetch = (url, opts) => new Promise((resolve, reject) => {{
    opts.signal.addEventListener('abort', () => reject(opts.signal.reason));
  }});
  await assert.rejects(
    () => ResQAPI.getOSMGISPlan({{ locations: [] }}, {{ timeoutMs: 20 }}),
    err => err.code === 'TIMEOUT' && err.name === 'TimeoutError' && /timed out/i.test(err.message)
  );

  // 2. External cancellation is distinguished from timeout.
  const ext = new AbortController();
  setTimeout(() => ext.abort(), 10);
  await assert.rejects(
    () => ResQAPI.getOSMGISPlan({{ locations: [] }}, {{ timeoutMs: 5000, signal: ext.signal }}),
    err => err.code === 'CANCELLED' && err.name === 'AbortError'
  );

  // 3. Genuine HTTP 500 failure is not misreported as abort/timeout.
  global.fetch = async () => ({{ ok: false, status: 500, text: async () => 'boom' }});
  await assert.rejects(
    () => ResQAPI.getOSMGISPlan({{ locations: [] }}),
    err => !err.code && /HTTP 500 - boom/.test(err.message)
  );
}})().catch(err => {{ console.error(err); process.exit(1); }});
"""
    result = subprocess.run([node, "-e", script], capture_output=True, text=True, check=False)
    assert result.returncode == 0, f"Node test failed:\n{result.stderr}\n{result.stdout}"


def test_osm_plan_selected_pearsall_end_to_end_cached():
    payload = {
        "locations": [],
        "resources": [],
        "resource_requirements": [],
        "selected_event": {
            "event_id": "tx2026waxmhq",
            "source_event_id": "tx2026waxmhq",
            "latitude": 28.876,
            "longitude": -98.938,
            "magnitude": 2.8,
            "place": "15 km E of Pearsall, Texas",
            "event_time": "2026-11-09T02:28:10Z",
            "data_source": "USGS",
        },
    }

    response = client.post("/api/v1/gis/osm-plan", json=payload)

    assert response.status_code == 200, response.text
    plan = response.json()
    assert plan["routing_source"] == "OpenStreetMap"
    assert plan["dataset_source"] == "test_datasets/pearsall_texas"
    assert plan["network"]["node_count"] > 100
    assert 28.0 <= plan["network"]["center"]["latitude"] <= 29.5
    assert -100.0 <= plan["network"]["center"]["longitude"] <= -98.0
    assert plan["routes_checked"]["LOC_TX_PEA_EMS->ZONE_TX_EPICENTER"]["found"] is True
    assert len(plan["allocation"]["allocations"]) > 0
    assert "LOC_TX_COT_HOSP" in plan["out_of_network_locations"]


def test_osm_plan_uyuni_bolivia_uses_dynamic_osm_workflow(monkeypatch):
    import gis.resqai_planner as planner
    import backend.app.integrations.routing_client as routing_client
    from gis.routing.graph import RoadEdge, RoadNetwork, RoadNode

    # Build a synthetic OSM-shaped RoadNetwork located near Uyuni, Bolivia (-21.1752, -67.2144).
    uyuni_net = RoadNetwork()
    uyuni_net.add_node(RoadNode("UY_EMS", -21.191416, -67.193145))
    uyuni_net.add_node(RoadNode("UY_EPI", -21.1752, -67.2144))
    uyuni_net.add_edge(RoadEdge(
        "UY_EMS",
        "UY_EPI",
        2.5,
        3.0,
        road_id="osm:777001:UY_EMS:UY_EPI",
        is_bidirectional=True,
        geometry=((-21.191416, -67.193145), (-21.1752, -67.2144)),
    ))

    captured = {}

    def fake_load_osm_road_network(**kwargs):
        captured.update(kwargs)
        return uyuni_net

    monkeypatch.setattr(planner, "load_osm_road_network", fake_load_osm_road_network)
    monkeypatch.setattr(routing_client, "load_osm_closures", lambda: {"blocked_segment_ids": []})

    response = client.post(
        "/api/v1/gis/osm-plan",
        json={
            "locations": [
                {
                    "location_id": "LOC001",
                    "name": "Bengaluru Station",
                    "location_type": "resource_station",
                    "latitude": 12.9716,
                    "longitude": 77.5946,
                    "status": "operational",
                }
            ],
            "resources": [],
            "resource_requirements": [],
            "selected_event": {
                "event_id": "us6000u30x",
                "source_event_id": "us6000u30x",
                "latitude": -21.1752,
                "longitude": -67.2144,
                "magnitude": 4.6,
                "place": "88 km SSW of Uyuni, Bolivia",
                "event_time": "2026-10-17T16:52:45Z",
                "data_source": "USGS",
            },
        },
    )

    assert response.status_code == 200, response.text
    plan = response.json()
    assert -22.0 <= captured["latitude"] <= -20.5
    assert -68.0 <= captured["longitude"] <= -66.5

    mapped_ids = {loc["location_id"] for loc in plan["mapped_locations"]}
    assert "LOC001" not in mapped_ids
    assert "LOC_TX_PEA_EMS" not in mapped_ids
    assert "LOC_BO_UYU_EMS" in mapped_ids
    assert "ZONE_BO_UYU_EPICENTER" in mapped_ids
    assert plan["dataset_source"] == "test_datasets/uyuni_bolivia"
    assert plan["routes_checked"]["LOC_BO_UYU_EMS->ZONE_BO_UYU_EPICENTER"]["found"] is True
    assert len(plan["allocation"]["allocations"]) > 0


def test_osm_plan_arbitrary_coordinates_and_unavailable_facilities(monkeypatch):
    import gis.resqai_planner as planner
    import backend.app.integrations.routing_client as routing_client
    from gis.routing.graph import RoadEdge, RoadNetwork, RoadNode

    # Arbitrary coordinate near Tokyo (35.6762, 139.6503) with unavailable OSM facilities
    tokyo_net = RoadNetwork()
    tokyo_net.add_node(RoadNode("TYO_1", 35.6762, 139.6503))
    tokyo_net.add_node(RoadNode("TYO_2", 35.6770, 139.6510))
    tokyo_net.add_edge(RoadEdge("TYO_1", "TYO_2", 0.1, 0.5, road_id="osm:888:TYO_1:TYO_2"))

    monkeypatch.setattr(
        routing_client,
        "load_osm_facilities",
        lambda *args, **kwargs: (_ for _ in ()).throw(RuntimeError("Overpass timeout")),
    )
    monkeypatch.setattr(
        routing_client,
        "load_osm_impact_zones",
        lambda *args, **kwargs: [],
    )
    monkeypatch.setattr(planner, "load_osm_road_network", lambda **kwargs: tokyo_net)
    monkeypatch.setattr(routing_client, "load_osm_closures", lambda: {"blocked_segment_ids": []})

    response = client.post(
        "/api/v1/gis/osm-plan",
        json={
            "locations": [],
            "resources": [],
            "resource_requirements": [],
            "selected_event": {
                "event_id": "us-arbitrary-tyo-001",
                "source_event_id": "us-arbitrary-tyo-001",
                "latitude": 35.6762,
                "longitude": 139.6503,
                "magnitude": 6.1,
                "place": "Tokyo test coordinate",
                "event_time": "2026-11-30T00:00:00Z",
                "data_source": "USGS",
            },
        },
    )

    assert response.status_code == 200, response.text
    plan = response.json()
    assert plan["dataset_source"] == "osm_dynamic_scenario"
    assert plan["facility_lookup"]["status"] == "unavailable"
    assert plan["allocation"]["allocations"] == []
    assert len(plan["allocation"]["unmet_demands"]) > 0


def test_osm_loader_rejects_mismatched_geographic_cache(monkeypatch):
    import networkx as nx
    import osmnx as ox
    import pytest
    from gis.integrations.osm_loader import load_osm_road_network

    # Graph with nodes in Bengaluru (~12.97, 77.59) returned when querying Bolivia (-20.46, -66.82)
    wrong_graph = nx.MultiDiGraph()
    wrong_graph.add_node(1, y=12.9716, x=77.5946)
    wrong_graph.add_node(2, y=12.9720, x=77.5950)
    wrong_graph.add_edge(1, 2, key=0, length=100.0, travel_time=10.0, osmid=123)

    monkeypatch.setattr(ox, "graph_from_point", lambda *args, **kwargs: wrong_graph)
    monkeypatch.setattr(ox, "add_edge_speeds", lambda g, **kwargs: g)
    monkeypatch.setattr(ox, "add_edge_travel_times", lambda g: g)

    with pytest.raises(ValueError, match="does not cover"):
        load_osm_road_network(latitude=-20.459, longitude=-66.825, radius_m=5000, cache_dir=None)


def test_osm_plan_uyuni_m46_regression_and_schema_validation(monkeypatch):
    import gis.resqai_planner as planner
    import backend.app.integrations.routing_client as routing_client
    from gis.routing.graph import RoadEdge, RoadNetwork, RoadNode

    # 1. Reproduces the 422 validation error when locations is not a list (without selected_event).
    bad_resp = client.post(
        "/api/v1/gis/osm-plan",
        json={"locations": {"locations": []}, "resources": [], "resource_requirements": []},
    )
    assert bad_resp.status_code == 422
    assert "'locations' must be a" in bad_resp.json()["detail"]

    # 2. With selected_event for Uyuni (M4.6, -21.1752, -67.2144), even if outer locations is missing,
    #    the dynamic workflow builds a valid locations list around Uyuni and succeeds on OSM data.
    uyuni_net = RoadNetwork()
    uyuni_net.add_node(RoadNode("UY_N1", -21.1752, -67.2144))
    uyuni_net.add_node(RoadNode("UY_N2", -21.1760, -67.2150))
    uyuni_net.add_edge(RoadEdge("UY_N1", "UY_N2", 0.1, 0.5, road_id="osm:555:UY_N1:UY_N2"))

    captured = {}

    monkeypatch.setattr(routing_client, "load_osm_facilities", lambda *a, **kw: [])
    monkeypatch.setattr(routing_client, "load_osm_impact_zones", lambda *a, **kw: [])

    def fake_net(**kwargs):
        captured.update(kwargs)
        return uyuni_net

    monkeypatch.setattr(planner, "load_osm_road_network", fake_net)
    monkeypatch.setattr(routing_client, "load_osm_closures", lambda: {"blocked_segment_ids": []})

    ok_resp = client.post(
        "/api/v1/gis/osm-plan",
        json={
            "selected_event": {
                "event_id": "us6000u30x",
                "source_event_id": "us6000u30x",
                "latitude": -21.1752,
                "longitude": -67.2144,
                "magnitude": 4.6,
                "place": "88 km SSW of Uyuni, Bolivia",
                "event_time": "2026-11-30T00:00:00Z",
                "data_source": "USGS",
            }
        },
    )
    assert ok_resp.status_code == 200, ok_resp.text
    plan = ok_resp.json()
    assert -22.0 <= captured["latitude"] <= -20.5
    assert -68.0 <= captured["longitude"] <= -66.5
    assert isinstance(plan["mapped_locations"], list) and len(plan["mapped_locations"]) >= 1
    assert "LOC001" not in {loc["location_id"] for loc in plan["mapped_locations"]}
    assert plan["dataset_source"] == "test_datasets/uyuni_bolivia"


def test_osm_plan_rejects_malformed_location_entries():
    resp = client.post(
        "/api/v1/gis/osm-plan",
        json={
            "locations": [{"name": "Missing ID and coordinates"}],
            "resources": [],
            "resource_requirements": [],
        },
    )
    assert resp.status_code == 422
    assert "latitude and longitude" in resp.json()["detail"]