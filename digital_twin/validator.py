def validate_twin_state(state):
    """
    Validate the relationships between Digital Twin entities.

    Returns:
        list: A list of validation errors.
              An empty list means all implemented checks passed.
    """

    errors = []

    road_network = state["road_network"]

    # 1. Collect all valid road node IDs.
    node_ids = {
        node["node_id"]
        for node in road_network["nodes"]
    }

    # 2. Collect all valid road IDs.
    road_ids = [
        road["road_id"]
        for road in road_network["roads"]
    ]

    if len(road_ids) != len(set(road_ids)):
        errors.append("Duplicate road IDs found.")

    if len(node_ids) != len(road_network["nodes"]):
        errors.append("Duplicate road node IDs found.")

    # 3. Validate road connections.
    for road in road_network["roads"]:
        if road["from_node"] not in node_ids:
            errors.append(
                f"{road['road_id']}: invalid from_node "
                f"{road['from_node']}"
            )

        if road["to_node"] not in node_ids:
            errors.append(
                f"{road['road_id']}: invalid to_node "
                f"{road['to_node']}"
            )

        if road["status"] not in {"open", "blocked"}:
            errors.append(
                f"{road['road_id']}: invalid road status."
            )

    # 4. Validate locations.
    location_ids = [
        location["location_id"]
        for location in state["locations"]
    ]

    if len(location_ids) != len(set(location_ids)):
        errors.append("Duplicate location IDs found.")

    valid_location_ids = set(location_ids)

    for location in state["locations"]:
        if location["node_id"] not in node_ids:
            errors.append(
                f"{location['location_id']}: invalid node_id "
                f"{location['node_id']}"
            )

    # 5. Validate resources.
    resource_ids = [
        resource["resource_id"]
        for resource in state["resources"]
    ]

    if len(resource_ids) != len(set(resource_ids)):
        errors.append("Duplicate resource IDs found.")

    for resource in state["resources"]:
        if resource["location_id"] not in valid_location_ids:
            errors.append(
                f"{resource['resource_id']}: invalid location_id "
                f"{resource['location_id']}"
            )

        if resource["available_quantity"] < 0:
            errors.append(
                f"{resource['resource_id']}: negative quantity."
            )

    # 6. Validate resource requirements.
    requirement_ids = [
        requirement["requirement_id"]
        for requirement in state["resource_requirements"]
    ]

    if len(requirement_ids) != len(set(requirement_ids)):
        errors.append("Duplicate requirement IDs found.")

    for requirement in state["resource_requirements"]:
        zone_id = requirement["zone_id"]

        if zone_id not in valid_location_ids:
            errors.append(
                f"{requirement['requirement_id']}: "
                f"invalid zone_id {zone_id}"
            )
        else:
            zone = next(
                location
                for location in state["locations"]
                if location["location_id"] == zone_id
            )

            if zone["location_type"] != "disaster_zone":
                errors.append(
                    f"{requirement['requirement_id']}: "
                    f"{zone_id} is not a disaster zone."
                )

        if requirement["required_quantity"] < 0:
            errors.append(
                f"{requirement['requirement_id']}: "
                "negative required quantity."
            )

        if not 1 <= requirement["priority"] <= 5:
            errors.append(
                f"{requirement['requirement_id']}: "
                "priority must be between 1 and 5."
            )

    return errors

if __name__ == "__main__":
    from builder import build_twin_state

    state = build_twin_state()
    errors = validate_twin_state(state)

    if errors:
        print("Digital Twin validation failed:")

        for error in errors:
            print(f"- {error}")
    else:
        print("Digital Twin validation successful!")
        print("All implemented consistency checks passed.")