from digital_twin.builder import build_twin_state


def validate_twin_state(state):
    """
    Validate the consistency of the combined Digital Twin state.

    Returns:
        errors: Critical data consistency problems.
        warnings: Non-critical operational conditions.
    """

    errors = []
    warnings = []

    # --------------------------------------------------
    # 1. Validate earthquake events.
    # --------------------------------------------------

    event_ids = set()

    for event in state["disaster_events"]:

        event_id = event.get("event_id")

        if not event_id:
            errors.append("Earthquake event is missing event_id.")

        elif event_id in event_ids:
            errors.append(f"Duplicate earthquake event ID: {event_id}")

        else:
            event_ids.add(event_id)

        latitude = event.get("latitude")
        longitude = event.get("longitude")

        if latitude is None or not -90 <= latitude <= 90:
            errors.append(f"{event_id}: invalid latitude.")

        if longitude is None or not -180 <= longitude <= 180:
            errors.append(f"{event_id}: invalid longitude.")

        magnitude = event.get("magnitude")

        if magnitude is not None and not -2 <= magnitude <= 10:
            errors.append(
                f"{event_id}: magnitude outside expected range."
            )

        event_type = event.get("event_type")
        if event_type not in ["earthquake", "landslide"]:
            errors.append(f"{event_id}: unexpected event type.")

    # --------------------------------------------------
    # 2. Validate road network nodes.
    # --------------------------------------------------

    road_network = state["road_network"]

    nodes = road_network["nodes"]
    roads = road_network["roads"]

    node_ids = [node["node_id"] for node in nodes]

    if len(node_ids) != len(set(node_ids)):
        errors.append("Duplicate road node IDs found.")

    valid_node_ids = set(node_ids)

    # Validate node coordinates.

    for node in nodes:

        node_id = node["node_id"]

        latitude = node.get("latitude")
        longitude = node.get("longitude")

        if latitude is None or not -90 <= latitude <= 90:
            errors.append(f"{node_id}: invalid latitude.")

        if longitude is None or not -180 <= longitude <= 180:
            errors.append(f"{node_id}: invalid longitude.")

    # --------------------------------------------------
    # 3. Validate road connections and properties.
    # --------------------------------------------------

    road_ids = [road["road_id"] for road in roads]

    if len(road_ids) != len(set(road_ids)):
        errors.append("Duplicate road IDs found.")

    for road in roads:

        road_id = road["road_id"]

        if road["from_node"] not in valid_node_ids:
            errors.append(f"{road_id}: invalid from_node.")

        if road["to_node"] not in valid_node_ids:
            errors.append(f"{road_id}: invalid to_node.")

        if road["status"] not in {"open", "blocked"}:
            errors.append(f"{road_id}: invalid road status.")

        if road["distance_km"] <= 0:
            errors.append(f"{road_id}: invalid distance.")

        if road["travel_time_min"] <= 0:
            errors.append(f"{road_id}: invalid travel time.")

        if road["status"] == "blocked":
            warnings.append(
                f"{road_id}: road is blocked and should not "
                f"be used for normal rescue routing."
            )

    # --------------------------------------------------
    # 4. Validate locations.
    # --------------------------------------------------

    locations = state["locations"]

    location_ids = [
        location["location_id"]
        for location in locations
    ]

    if len(location_ids) != len(set(location_ids)):
        errors.append("Duplicate location IDs found.")

    valid_location_ids = set(location_ids)

    location_lookup = {
        location["location_id"]: location
        for location in locations
    }

    for location in locations:

        location_id = location["location_id"]

        if location["node_id"] not in valid_node_ids:
            errors.append(f"{location_id}: invalid node_id.")

        latitude = location.get("latitude")
        longitude = location.get("longitude")

        if latitude is None or not -90 <= latitude <= 90:
            errors.append(f"{location_id}: invalid latitude.")

        if longitude is None or not -180 <= longitude <= 180:
            errors.append(f"{location_id}: invalid longitude.")

        # Check whether location coordinates match its road node.

        matching_node = next(
            (
                node for node in nodes
                if node["node_id"] == location["node_id"]
            ),
            None
        )

        if matching_node is not None:

            if (
                latitude != matching_node["latitude"]
                or longitude != matching_node["longitude"]
            ):
                errors.append(
                    f"{location_id}: coordinates do not match "
                    f"its connected road node."
                )

    # --------------------------------------------------
    # 5. Validate resources.
    # --------------------------------------------------

    resources = state["resources"]

    resource_ids = [
        resource["resource_id"]
        for resource in resources
    ]

    if len(resource_ids) != len(set(resource_ids)):
        errors.append("Duplicate resource IDs found.")

    valid_resource_types = {
        "ambulance",
        "rescue_team"
    }

    valid_units = {
        "vehicle",
        "team"
    }

    valid_resource_statuses = {
        "available",
        "deployed",
        "unavailable"
    }

    for resource in resources:

        resource_id = resource["resource_id"]

        if resource["location_id"] not in valid_location_ids:
            errors.append(f"{resource_id}: invalid location_id.")

        if resource["resource_type"] not in valid_resource_types:
            errors.append(f"{resource_id}: invalid resource type.")

        if resource["unit"] not in valid_units:
            errors.append(f"{resource_id}: invalid resource unit.")

        if resource["available_quantity"] < 0:
            errors.append(f"{resource_id}: negative quantity.")

        if resource["status"] not in valid_resource_statuses:
            errors.append(f"{resource_id}: invalid resource status.")

    # --------------------------------------------------
    # 6. Validate resource requirements.
    # --------------------------------------------------

    requirements = state["resource_requirements"]

    requirement_ids = [
        requirement["requirement_id"]
        for requirement in requirements
    ]

    if len(requirement_ids) != len(set(requirement_ids)):
        errors.append("Duplicate requirement IDs found.")

    for requirement in requirements:

        requirement_id = requirement["requirement_id"]
        zone_id = requirement["zone_id"]

        zone = location_lookup.get(zone_id)

        if zone is None:
            errors.append(f"{requirement_id}: invalid zone_id.")

        elif zone["location_type"] != "disaster_zone":
            errors.append(
                f"{requirement_id}: zone is not a disaster zone."
            )

        if requirement["resource_type"] not in valid_resource_types:
            errors.append(
                f"{requirement_id}: invalid required resource type."
            )

        if requirement["required_quantity"] <= 0:
            errors.append(
                f"{requirement_id}: invalid required quantity."
            )

        if not 1 <= requirement["priority"] <= 5:
            errors.append(f"{requirement_id}: invalid priority.")

    # --------------------------------------------------
    # 7. Check resource availability against requirements.
    # --------------------------------------------------

    available_resources = {}

    for resource in resources:

        if resource["status"] == "available":

            resource_type = resource["resource_type"]

            available_resources[resource_type] = (
                available_resources.get(resource_type, 0)
                + resource["available_quantity"]
            )

    required_resources = {}

    for requirement in requirements:

        resource_type = requirement["resource_type"]

        required_resources[resource_type] = (
            required_resources.get(resource_type, 0)
            + requirement["required_quantity"]
        )

    for resource_type, required_quantity in required_resources.items():

        available_quantity = available_resources.get(
            resource_type, 0
        )

        if required_quantity > available_quantity:

            warnings.append(
                f"Insufficient {resource_type}: "
                f"{required_quantity} required, "
                f"but only {available_quantity} available."
            )

    return errors, warnings


# --------------------------------------------------
# Main execution.
# --------------------------------------------------

if __name__ == "__main__":

    state = build_twin_state()

    errors, warnings = validate_twin_state(state)

    print("\nDigital Twin Validation")
    print("=======================")

    print(f"Earthquake events: {len(state['disaster_events'])}")
    print(f"Road nodes: {len(state['road_network']['nodes'])}")
    print(f"Roads: {len(state['road_network']['roads'])}")
    print(f"Locations: {len(state['locations'])}")
    print(f"Resources: {len(state['resources'])}")
    print(f"Requirements: {len(state['resource_requirements'])}")

    print("\nValidation Results")
    print("------------------")

    if errors:

        print(f"\nErrors: {len(errors)}")

        for error in errors:
            print(f"[ERROR] {error}")

    else:
        print("\nErrors: 0")

    if warnings:

        print(f"\nWarnings: {len(warnings)}")

        for warning in warnings:
            print(f"[WARNING] {warning}")

    else:
        print("Warnings: 0")

    if errors:
        print("\nDigital Twin validation FAILED.")

    else:
        print("\nDigital Twin validation PASSED.")