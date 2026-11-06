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
        "resource_type": "fire_truck",
        "required_quantity": 3,
        "priority": 5
    }
]

travel_costs = {
    ("LOC001", "LOC002"): 5
}

result = allocate_resources(resources, demands, travel_costs)

print("Allocation Result:")
print(result)

assert result["allocations"] == [], \
    "ERROR: Incompatible resource was allocated!"

assert result["unmet_demands"][0]["unmet_quantity"] == 3, \
    "ERROR: Expected all 3 units to remain unmet!"

print("\nTEST PASSED: Resource type compatibility respected.")