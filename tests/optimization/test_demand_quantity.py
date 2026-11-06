from gis.optimization.allocator import allocate_resources

resources = [
    {
        "resource_id": "RES001",
        "resource_type": "ambulance",
        "location_id": "LOC001",
        "available_quantity": 10
    }
]

demands = [
    {
        "demand_id": "REQ001",
        "zone_id": "LOC002",
        "resource_type": "ambulance",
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

allocated = sum(
    item["quantity"]
    for item in result["allocations"]
)

required = demands[0]["required_quantity"]

print("\nAllocated:", allocated)
print("Required:", required)

assert allocated <= required, \
    "ERROR: Allocation exceeds demand!"

assert allocated == 3, \
    "ERROR: Expected all 3 requested units to be allocated!"

print("\nTEST PASSED: Demand quantity constraint respected.")
