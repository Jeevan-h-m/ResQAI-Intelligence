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
        "required_quantity": 4,
        "priority": 5
    },
    {
        "demand_id": "REQ002",
        "zone_id": "LOC003",
        "resource_type": "ambulance",
        "required_quantity": 4,
        "priority": 3
    }
]

travel_costs = {
    ("LOC001", "LOC002"): 5,
    ("LOC001", "LOC003"): 8
}

result = allocate_resources(
    resources,
    demands,
    travel_costs
)

print("Allocation Result:")
print(result)

total_allocated = sum(
    item["quantity"]
    for item in result["allocations"]
)

available = sum(
    resource["available_quantity"]
    for resource in resources
)

print("\nTotal allocated:", total_allocated)
print("Total available:", available)

assert total_allocated <= available, \
    "ERROR: Allocated resources exceed availability!"

print("\nTEST PASSED: Resource availability constraint respected.")