import pytest
from copy import deepcopy
from unittest.mock import patch

from digital_twin import updater

from digital_twin.updater import (
    initialize_state,
    get_current_state
)
from digital_twin.updater import update_resource
from digital_twin.updater import update_road_status
from digital_twin.updater import add_disaster_event
from digital_twin.updater import update_disaster_event
from digital_twin.updater import refresh_state

@pytest.fixture(autouse=True)
def isolated_digital_twin():
    """Provide a fresh in-memory Digital Twin for every test."""

    test_state = {
        "metadata": {
            "twin_id": "RESQAI-TWIN-001",
            "created_at": "2026-01-01T00:00:00+00:00",
            "last_updated_at": "2026-01-01T00:00:00+00:00",
            "data_mode": "test"
        },
        "disaster_events": [
            {
                "event_id": "TEST-EVENT-001",
                "event_type": "earthquake",
                "latitude": 15.50,
                "longitude": 75.20,
                "magnitude": 4.5,
                "depth_km": 10.0,
                "place": "Test Location",
                "source": "SIMULATED",
                "status": "reviewed"
            }
        ],
        "warnings": [],
        "road_network": {
            "nodes": [],
            "roads": [
                {
                    "road_id": "ROAD004",
                    "status": "blocked",
                    "from_node": "NODE001",
                    "to_node": "NODE002",
                    "distance_km": 1.0,
                    "travel_time_min": 2.0
                }
            ]
        },
        "osm_road_closures": [],
        "locations": [],
        "resources": [
            {
                "resource_id": "RES001",
                "resource_type": "ambulance",
                "location_id": "LOC001",
                "available_quantity": 3,
                "status": "available"
            }
        ],
        "resource_requirements": []
    }

    with patch.object(
        updater,
        "build_twin_state",
        side_effect=lambda: deepcopy(test_state)
    ):
        updater._current_state = None
        updater.initialize_state()

        yield

        updater._current_state = None

def test_initialization():

    print("Initializing Digital Twin...")

    state = initialize_state()

    assert state is not None
    assert state["metadata"]["twin_id"] == "RESQAI-TWIN-001"

    print("Digital Twin initialized successfully!")


def test_get_current_state():

    print("\nRetrieving current Digital Twin state...")

    state = get_current_state()

    assert state is not None
    assert len(state["disaster_events"]) > 0

    print("Current state retrieved successfully!")
    print("Earthquake events:", len(state["disaster_events"]))
    print("Resources:", len(state["resources"]))

def test_resource_update():

    print("\nTesting resource update...")

    resource = update_resource("RES001", 2)

    assert resource["available_quantity"] == 2
    assert resource["status"] == "available"

    print("Resource updated successfully!")
    print("Updated resource:", resource)

def test_road_update():

    print("\nTesting road status update...")

    road = update_road_status("ROAD004", "open")

    assert road["status"] == "open"

    print("Road updated successfully!")
    print("Updated road:", road)

def test_invalid_resource_quantity():

    print("\nTesting negative resource quantity...")

    try:
        update_resource("RES001", -5)
        assert False, "Negative quantity should not be accepted."

    except ValueError as error:
        print("Correctly rejected:", error)


def test_nonexistent_resource():

    print("\nTesting nonexistent resource...")

    try:
        update_resource("RES999", 5)
        assert False, "Nonexistent resource should not be accepted."

    except ValueError as error:
        print("Correctly rejected:", error)


def test_invalid_road_status():

    print("\nTesting invalid road status...")

    try:
        update_road_status("ROAD004", "flying")
        assert False, "Invalid road status should not be accepted."

    except ValueError as error:
        print("Correctly rejected:", error)

def test_add_disaster_event():

    print("\nTesting disaster event addition...")

    new_event = {
        "event_id": "TEST-EVENT-002",
        "event_type": "earthquake",
        "latitude": 15.50,
        "longitude": 75.20,
        "magnitude": 4.5,
        "depth_km": 10.0,
        "place": "Test Location",
        "source": "SIMULATED"
    }

    event = add_disaster_event(new_event)

    assert event["event_id"] == "TEST-EVENT-002"

    print("Disaster event added successfully!")
    print("Total events:", len(get_current_state()["disaster_events"]))

def test_duplicate_disaster_event():

    print("\nTesting duplicate disaster event...")

    duplicate_event = {
        "event_id": "TEST-EVENT-001",
        "event_type": "earthquake",
        "latitude": 15.50,
        "longitude": 75.20,
        "magnitude": 4.5,
        "depth_km": 10.0,
        "place": "Test Location",
        "source": "SIMULATED"
    }

    try:
        add_disaster_event(duplicate_event)

        assert False, "Duplicate event should not be accepted."

    except ValueError as error:
        print("Duplicate correctly rejected:", error)

def test_update_disaster_event():

    print("\nTesting disaster event update...")

    updated_event = update_disaster_event(
        "TEST-EVENT-001",
        {
            "magnitude": 4.8,
            "status": "reviewed"
        }
    )

    assert updated_event["magnitude"] == 4.8
    assert updated_event["status"] == "reviewed"
    assert updated_event["event_id"] == "TEST-EVENT-001"

    print("Disaster event updated successfully!")
    print("Updated event:", updated_event)

def test_invalid_event_latitude():

    print("\nTesting invalid event latitude...")

    try:
        update_disaster_event(
            "TEST-EVENT-001",
            {"latitude": 500}
        )
        assert False, "Invalid latitude should not be accepted."

    except ValueError as error:
        print("Correctly rejected:", error)


def test_invalid_event_longitude():

    print("\nTesting invalid event longitude...")

    try:
        update_disaster_event(
            "TEST-EVENT-001",
            {"longitude": 200}
        )
        assert False, "Invalid longitude should not be accepted."

    except ValueError as error:
        print("Correctly rejected:", error)


def test_invalid_event_magnitude():

    print("\nTesting negative event magnitude...")

    try:
        update_disaster_event(
            "TEST-EVENT-001",
            {"magnitude": -5}
        )
        assert False, "Negative magnitude should not be accepted."

    except ValueError as error:
        print("Correctly rejected:", error)


def test_unknown_event_field():

    print("\nTesting unknown event field...")

    try:
        update_disaster_event(
            "TEST-EVENT-001",
            {"unknown_field": "test"}
        )
        assert False, "Unknown field should not be accepted."

    except ValueError as error:
        print("Correctly rejected:", error)

def test_refresh_state():

    print("\nTesting Digital Twin refresh...")

    # Capture current operational state.
    old_state = get_current_state()

    old_resource_quantity = (
        old_state["resources"][0]["available_quantity"]
    )

    old_road_status = (
        old_state["road_network"]["roads"][0]["status"]
    )

    old_created_at = old_state["metadata"]["created_at"]

    # Refresh the Digital Twin.
    refreshed_state = refresh_state()

    # Verify the refreshed state.
    assert refreshed_state is not None

    assert (
        refreshed_state["metadata"]["created_at"]
        == old_created_at
    )

    assert (
        refreshed_state["resources"][0]["available_quantity"]
        == old_resource_quantity
    )

    assert (
        refreshed_state["road_network"]["roads"][0]["status"]
        == old_road_status
    )

    print("Digital Twin refreshed successfully!")
    print(
        "Earthquake events:",
        len(refreshed_state["disaster_events"])
    )

    print("Operational resource data preserved!")
    print("Operational road data preserved!")


if __name__ == "__main__":

    test_initialization()
    test_get_current_state()
    test_resource_update()
    test_road_update()
    test_invalid_resource_quantity()
    test_nonexistent_resource()
    test_invalid_road_status()
    test_add_disaster_event()
    test_duplicate_disaster_event()
    test_update_disaster_event()
    test_invalid_event_latitude()
    test_invalid_event_longitude()
    test_invalid_event_magnitude()
    test_unknown_event_field()
    test_refresh_state()

