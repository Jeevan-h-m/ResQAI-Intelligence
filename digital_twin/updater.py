"""In-memory and persisted state updaters for the ResQAI Digital Twin."""
from __future__ import annotations

from datetime import datetime, timezone

from backend.app.services.runtime_store import save_twin_overrides
from digital_twin.builder import build_twin_state
from digital_twin.osm_closures import set_osm_segment_blocked

_current_state = None


def _persist_state(state: dict) -> None:
    """Persist operational Digital Twin sections atomically for offline mode."""
    save_twin_overrides({
        "created_at": state["metadata"]["created_at"],
        "last_updated_at": state["metadata"]["last_updated_at"],
        "section_timestamps": state["metadata"].get("section_timestamps", {}),
        "resources": state["resources"],
        "locations": state["locations"],
        "road_network": state["road_network"],
        "disaster_events": state["disaster_events"],
    })


def initialize_state(persist: bool = False):
    """Build and initialize the Digital Twin state."""
    global _current_state
    _current_state = build_twin_state()
    if persist:
        _persist_state(_current_state)
    return _current_state


def refresh_state():
    """Refresh the Digital Twin while preserving operational changes to roads, locations, and resources."""
    global _current_state
    current_state = get_current_state()
    refreshed_state = build_twin_state()
    refreshed_state["metadata"]["created_at"] = current_state["metadata"]["created_at"]
    refreshed_state["resources"] = current_state["resources"]
    refreshed_state["locations"] = current_state["locations"]
    refreshed_state["road_network"] = current_state["road_network"]
    now = datetime.now(timezone.utc).isoformat()
    refreshed_state["metadata"]["last_updated_at"] = now
    refreshed_state["metadata"].setdefault("section_timestamps", {})["disaster_events"] = now
    _current_state = refreshed_state
    _persist_state(_current_state)
    return _current_state


def get_current_state():
    """Return the current Digital Twin state."""
    if _current_state is None:
        raise RuntimeError("Digital Twin has not been initialized.")
    return _current_state


def ensure_state_initialized():
    """Return current state, initializing from disk/DB if not yet loaded."""
    if _current_state is None:
        return initialize_state()
    return _current_state


def update_timestamp(section: str | None = None):
    """Update last_updated_at and optional per-section timestamp."""
    now = datetime.now(timezone.utc).isoformat()
    _current_state["metadata"]["last_updated_at"] = now
    if section:
        _current_state["metadata"].setdefault("section_timestamps", {})[section] = now


def update_resource(resource_id: str, new_quantity: int, persist: bool = True):
    """Update the available quantity of a resource."""
    state = get_current_state()
    if new_quantity < 0:
        raise ValueError("Resource quantity cannot be negative.")

    for resource in state["resources"]:
        if resource["resource_id"] == resource_id:
            resource["available_quantity"] = new_quantity
            resource["status"] = "unavailable" if new_quantity == 0 else "available"
            update_timestamp("resources")
            if persist:
                _persist_state(state)
            return resource

    raise ValueError(f"Resource {resource_id} not found.")


def update_location_status(location_id: str, new_status: str, persist: bool = True):
    """Update the operational status of a Digital Twin location."""
    state = get_current_state()
    allowed_statuses = {"operational", "damaged", "unreachable", "closed"}
    if new_status not in allowed_statuses:
        raise ValueError(f"Invalid location status. Must be one of {sorted(allowed_statuses)}.")

    for location in state["locations"]:
        if location["location_id"] == location_id:
            location["status"] = new_status
            update_timestamp("locations")
            if persist:
                _persist_state(state)
            return location

    raise ValueError(f"Location {location_id} not found.")


def update_road_status(road_id: str, new_status: str, persist: bool = True):
    """Update the operational status of a simulated road."""
    state = get_current_state()
    allowed_statuses = ["open", "blocked", "under_maintenance"]
    if new_status not in allowed_statuses:
        raise ValueError("Invalid road status.")

    for road in state["road_network"]["roads"]:
        if road["road_id"] == road_id:
            road["status"] = new_status
            update_timestamp("road_network")
            if persist:
                _persist_state(state)
            return road

    raise ValueError(f"Road {road_id} not found.")


def update_osm_closure(segment_id: str, blocked: bool):
    """Update and persist an OSM road-segment closure and reflect it in Digital Twin state."""
    state = ensure_state_initialized()
    closure_state = set_osm_segment_blocked(segment_id, blocked)
    state["osm_road_closures"] = closure_state
    update_timestamp("osm_road_closures")
    return closure_state


def add_disaster_event(event: dict, persist: bool = True):
    """Add a new disaster event to the Digital Twin."""
    state = get_current_state()
    required_fields = ["event_id", "event_type", "latitude", "longitude"]
    for field in required_fields:
        if field not in event:
            raise ValueError(f"Missing required field: {field}")

    for existing_event in state["disaster_events"]:
        if existing_event["event_id"] == event["event_id"]:
            raise ValueError(f"Disaster event {event['event_id']} already exists.")

    if not -90 <= event["latitude"] <= 90:
        raise ValueError("Invalid latitude.")
    if not -180 <= event["longitude"] <= 180:
        raise ValueError("Invalid longitude.")

    state["disaster_events"].append(event)
    update_timestamp("disaster_events")
    if persist:
        _persist_state(state)
    return event


def update_disaster_event(event_id: str, updates: dict, persist: bool = True):
    """Safely update an existing disaster event."""
    state = get_current_state()
    allowed_fields = {
        "event_type", "latitude", "longitude", "magnitude",
        "depth_km", "place", "source", "status",
    }

    if not isinstance(updates, dict) or not updates:
        raise ValueError("Updates must be a non-empty dictionary.")
    if "event_id" in updates:
        raise ValueError("Event ID cannot be modified.")

    for field in updates:
        if field not in allowed_fields:
            raise ValueError(f"Field '{field}' cannot be updated.")

    if "latitude" in updates:
        latitude = updates["latitude"]
        if isinstance(latitude, bool) or not isinstance(latitude, (int, float)):
            raise ValueError("Latitude must be a number.")
        if not -90 <= latitude <= 90:
            raise ValueError("Invalid latitude.")

    if "longitude" in updates:
        longitude = updates["longitude"]
        if isinstance(longitude, bool) or not isinstance(longitude, (int, float)):
            raise ValueError("Longitude must be a number.")
        if not -180 <= longitude <= 180:
            raise ValueError("Invalid longitude.")

    if "magnitude" in updates:
        magnitude = updates["magnitude"]
        if isinstance(magnitude, bool) or not isinstance(magnitude, (int, float)):
            raise ValueError("Magnitude must be a number.")
        if magnitude < 0:
            raise ValueError("Magnitude cannot be negative.")

    if "depth_km" in updates:
        depth = updates["depth_km"]
        if isinstance(depth, bool) or not isinstance(depth, (int, float)):
            raise ValueError("Depth must be a number.")
        if depth < 0:
            raise ValueError("Depth cannot be negative.")

    for event in state["disaster_events"]:
        if event["event_id"] == event_id:
            event.update(updates)
            update_timestamp("disaster_events")
            if persist:
                _persist_state(state)
            return event

    raise ValueError(f"Disaster event {event_id} not found.")
