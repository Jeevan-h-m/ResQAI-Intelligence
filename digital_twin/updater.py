from datetime import datetime, timezone

from digital_twin.builder import build_twin_state



# Stores the current Digital Twin state in memory.
_current_state = None


def initialize_state():
    """
    Build and initialize the Digital Twin state.
    """

    global _current_state

    _current_state = build_twin_state()

    return _current_state


def refresh_state():
    """
    Refresh the Digital Twin using the latest available data.

    Preserves operational changes to roads and resources.
    """

    global _current_state

    # Ensure the Digital Twin has already been initialized.
    current_state = get_current_state()

    # Build a fresh state using the latest database and JSON data.
    refreshed_state = build_twin_state()

    # Preserve the original creation timestamp.
    refreshed_state["metadata"]["created_at"] = (
        current_state["metadata"]["created_at"]
    )

    # Preserve operational resource changes.
    refreshed_state["resources"] = current_state["resources"]

    # Preserve operational road changes.
    refreshed_state["road_network"] = current_state["road_network"]

    # Update the timestamp.
    refreshed_state["metadata"]["last_updated_at"] = (
        datetime.now(timezone.utc).isoformat()
    )

    # Replace the current state.
    _current_state = refreshed_state

    return _current_state


def get_current_state():
    """
    Return the current Digital Twin state.
    """

    if _current_state is None:
        raise RuntimeError(
            "Digital Twin has not been initialized."
        )

    return _current_state


def update_timestamp():
    """
    Update the last modified timestamp.
    """

    _current_state["metadata"]["last_updated_at"] = (
        datetime.now(timezone.utc).isoformat()
    )

def update_resource(resource_id, new_quantity):
    """
    Update the available quantity of a resource.
    """

    state = get_current_state()

    if new_quantity < 0:
        raise ValueError("Resource quantity cannot be negative.")

    for resource in state["resources"]:

        if resource["resource_id"] == resource_id:

            resource["available_quantity"] = new_quantity

            if new_quantity == 0:
                resource["status"] = "unavailable"
            else:
                resource["status"] = "available"

            update_timestamp()

            return resource

    raise ValueError(f"Resource {resource_id} not found.")

def update_road_status(road_id, new_status):
    """
    Update the operational status of a road.
    """

    state = get_current_state()

    allowed_statuses = ["open", "blocked", "under_maintenance"]

    if new_status not in allowed_statuses:
        raise ValueError("Invalid road status.")

    for road in state["road_network"]["roads"]:

        if road["road_id"] == road_id:

            road["status"] = new_status

            update_timestamp()

            return road

    raise ValueError(f"Road {road_id} not found.")

def add_disaster_event(event):
    """
    Add a new disaster event to the Digital Twin.
    """

    state = get_current_state()

    required_fields = [
        "event_id",
        "event_type",
        "latitude",
        "longitude"
    ]

    # Check required fields.
    for field in required_fields:
        if field not in event:
            raise ValueError(
                f"Missing required field: {field}"
            )

    # Check for duplicate events.
    for existing_event in state["disaster_events"]:

        if existing_event["event_id"] == event["event_id"]:
            raise ValueError(
                f"Disaster event {event['event_id']} already exists."
            )

    # Validate geographic coordinates.
    if not -90 <= event["latitude"] <= 90:
        raise ValueError("Invalid latitude.")

    if not -180 <= event["longitude"] <= 180:
        raise ValueError("Invalid longitude.")

    # Add event to Digital Twin.
    state["disaster_events"].append(event)

    update_timestamp()

    return event


def update_disaster_event(event_id, updates):
    """
    Safely update an existing disaster event.
    """

    state = get_current_state()

    # Fields that are allowed to be updated.
    allowed_fields = {
        "event_type",
        "latitude",
        "longitude",
        "magnitude",
        "depth_km",
        "place",
        "source",
        "status"
    }

    if not isinstance(updates, dict) or not updates:
        raise ValueError("Updates must be a non-empty dictionary.")

    # Prevent modification of the event ID.
    if "event_id" in updates:
        raise ValueError("Event ID cannot be modified.")

    # Reject unknown fields.
    for field in updates:
        if field not in allowed_fields:
            raise ValueError(f"Field '{field}' cannot be updated.")

    # Validate geographic coordinates.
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

    # Validate magnitude.
    if "magnitude" in updates:
        magnitude = updates["magnitude"]

        if isinstance(magnitude, bool) or not isinstance(magnitude, (int, float)):
            raise ValueError("Magnitude must be a number.")

        if magnitude < 0:
            raise ValueError("Magnitude cannot be negative.")

    # Validate depth.
    if "depth_km" in updates:
        depth = updates["depth_km"]

        if isinstance(depth, bool) or not isinstance(depth, (int, float)):
            raise ValueError("Depth must be a number.")

        if depth < 0:
            raise ValueError("Depth cannot be negative.")

    # Find the existing event.
    for event in state["disaster_events"]:

        if event["event_id"] == event_id:

            event.update(updates)

            update_timestamp()

            return event

    raise ValueError(f"Disaster event {event_id} not found.")