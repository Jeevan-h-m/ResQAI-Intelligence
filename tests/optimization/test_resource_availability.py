from gis.optimization.allocator import allocate_resources


def test_resource_availability_constraint():
    resources = [
        {
            "resource_id": "RES001",
            "resource_type": "ambulance",
            "location_id": "LOC001",
            "available_quantity": 5,
        }
    ]

    demands = [
        {
            "demand_id": "REQ001",
            "zone_id": "LOC002",
            "resource_type": "ambulance",
            "required_quantity": 4,
            "priority": 5,
        },
        {
            "demand_id": "REQ002",
            "zone_id": "LOC003",
            "resource_type": "ambulance",
            "required_quantity": 4,
            "priority": 3,
        },
    ]

    travel_costs = {
        ("LOC001", "LOC002"): 5,
        ("LOC001", "LOC003"): 8,
    }

    result = allocate_resources(
        resources,
        demands,
        travel_costs,
    )

    total_allocated = sum(
        item["quantity"]
        for item in result["allocations"]
    )
    available = sum(
        resource["available_quantity"]
        for resource in resources
    )

    assert total_allocated <= available, "ERROR: Allocated resources exceed availability!"


if __name__ == "__main__":
    test_resource_availability_constraint()
    print("TEST PASSED: Resource availability constraint respected.")
