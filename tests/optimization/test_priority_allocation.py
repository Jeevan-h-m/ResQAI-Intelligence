from gis.optimization.allocator import allocate_resources


def test_priority_based_allocation():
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
            "required_quantity": 5,
            "priority": 5,
        },
        {
            "demand_id": "REQ002",
            "zone_id": "LOC003",
            "resource_type": "ambulance",
            "required_quantity": 5,
            "priority": 2,
        },
    ]

    travel_costs = {
        ("LOC001", "LOC002"): 5,
        ("LOC001", "LOC003"): 5,
    }

    result = allocate_resources(resources, demands, travel_costs)

    allocated_by_zone = {
        item["zone_id"]: item["quantity"]
        for item in result["allocations"]
    }

    high_priority = allocated_by_zone.get("LOC002", 0)
    low_priority = allocated_by_zone.get("LOC003", 0)

    assert high_priority == 5, "ERROR: Higher-priority demand was not fully satisfied!"
    assert low_priority == 0, "ERROR: Lower-priority demand received resources unexpectedly!"


if __name__ == "__main__":
    test_priority_based_allocation()
    print("TEST PASSED: Priority-based allocation verified.")
