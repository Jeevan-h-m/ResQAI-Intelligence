from gis.optimization.allocator import allocate_resources

resources = [
    {
        "resource_id": "RES001",
        "resource_type": "ambulance",
        "location_id": "LOC001",
        "available_quantity": 5
    }
]

demands = [
    {
        "demand_id": "REQ001",
        "zone_id": "LOC002",
        "resource_type": "ambulance",
        "required_quantity": 5,
        "priority": 4
    },
    {
        "demand_id": "REQ002",
        "zone_id": "LOC003",
        "resource_type": "ambulance",
        "required_quantity": 5,
        "priority": 4
    }
]

travel_costs = {
    ("LOC001", "LOC002"): 3,
    ("LOC001", "LOC003"): 10
}

result = allocate_resources(resources, demands, travel_costs)

print("Allocation Result:")
print(result)

allocated_by_zone = {
    item["zone_id"]: item["quantity"]
    for item in result["allocations"]
}

low_cost_allocation = allocated_by_zone.get("LOC002", 0)
high_cost_allocation = allocated_by_zone.get("LOC003", 0)

print("\nLow-cost route allocation:", low_cost_allocation)
print("High-cost route allocation:", high_cost_allocation)

assert low_cost_allocation == 5, \
    "ERROR: Optimizer did not prefer the lower-cost route!"

assert high_cost_allocation == 0, \
    "ERROR: Unexpected allocation to higher-cost route!"

print("\nTEST PASSED: Minimum travel-cost allocation verified.")