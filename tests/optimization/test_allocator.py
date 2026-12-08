import unittest

from gis.optimization.allocator import allocate_resources


class AllocatorTests(unittest.TestCase):

    def test_empty_resource_inventory_is_not_reported_as_deployment_success(self):
        demands = [
            {
                "demand_id": "REQ001",
                "zone_id": "ZONE001",
                "resource_type": "ambulance",
                "required_quantity": 2,
                "priority": 5,
            }
        ]

        result = allocate_resources([], demands, {})

        self.assertEqual(result["status"], "not_run")
        self.assertEqual(result["allocation_outcome"], "no_resources_available")
        self.assertEqual(result["allocations"], [])
        self.assertEqual(result["unmet_demands"][0]["unmet_quantity"], 2)

    def test_resources_without_compatible_route_are_reported(self):
        resources = [
            {
                "resource_id": "AMB001",
                "resource_type": "ambulance",
                "location_id": "LOC001",
                "available_quantity": 1,
            }
        ]
        demands = [
            {
                "demand_id": "REQ001",
                "zone_id": "ZONE001",
                "resource_type": "ambulance",
                "required_quantity": 1,
                "priority": 5,
            }
        ]

        result = allocate_resources(resources, demands, {})

        self.assertEqual(result["status"], "not_run")
        self.assertEqual(result["allocation_outcome"], "no_eligible_routes")
        self.assertEqual(result["allocations"], [])
        self.assertEqual(result["unmet_demands"][0]["unmet_quantity"], 1)

    def test_resource_quantity_limit_is_respected(self):
        resources = [
            {
                "resource_id": "AMB001",
                "resource_type": "ambulance",
                "location_id": "LOC001",
                "available_quantity": 2,
            }
        ]

        demands = [
            {
                "demand_id": "REQ001",
                "zone_id": "ZONE001",
                "resource_type": "ambulance",
                "required_quantity": 5,
                "priority": 5,
            }
        ]

        result = allocate_resources(
            resources, demands, {("LOC001", "ZONE001"): 10}
        )

        allocated = sum(
            row["quantity"] for row in result["allocations"]
        )

        self.assertEqual(allocated, 2)
        self.assertEqual(
            result["unmet_demands"][0]["unmet_quantity"], 3
        )

    def test_missing_travel_cost_prevents_allocation(self):
        resources = [
            {
                "resource_id": "AMB001",
                "resource_type": "ambulance",
                "location_id": "LOC001",
                "available_quantity": 2,
            }
        ]

        demands = [
            {
                "demand_id": "REQ001",
                "zone_id": "ZONE_UNREACHABLE",
                "resource_type": "ambulance",
                "required_quantity": 1,
                "priority": 5,
            }
        ]

        result = allocate_resources(resources, demands, {})

        self.assertEqual(result["allocations"], [])
        self.assertEqual(
            result["unmet_demands"][0]["unmet_quantity"], 1
        )

    def test_resource_types_must_match(self):
        resources = [
            {
                "resource_id": "WATER001",
                "resource_type": "water",
                "location_id": "LOC001",
                "available_quantity": 10,
            }
        ]

        demands = [
            {
                "demand_id": "REQ001",
                "zone_id": "ZONE001",
                "resource_type": "medical_kit",
                "required_quantity": 3,
                "priority": 5,
            }
        ]

        result = allocate_resources(
            resources, demands, {("LOC001", "ZONE001"): 1}
        )

        self.assertEqual(result["allocations"], [])
        self.assertEqual(
            result["unmet_demands"][0]["unmet_quantity"], 3
        )

    def test_higher_priority_demand_is_favored(self):
        resources = [
            {
                "resource_id": "AMB001",
                "resource_type": "ambulance",
                "location_id": "LOC001",
                "available_quantity": 5,
            }
        ]

        demands = [
            {
                "demand_id": "REQ_HIGH",
                "zone_id": "ZONE_HIGH",
                "resource_type": "ambulance",
                "required_quantity": 4,
                "priority": 5,
            },
            {
                "demand_id": "REQ_LOW",
                "zone_id": "ZONE_LOW",
                "resource_type": "ambulance",
                "required_quantity": 4,
                "priority": 2,
            },
        ]

        travel_costs = {
            ("LOC001", "ZONE_HIGH"): 10,
            ("LOC001", "ZONE_LOW"): 10,
        }

        result = allocate_resources(
            resources, demands, travel_costs
        )

        allocated = {
            row["zone_id"]: row["quantity"]
            for row in result["allocations"]
        }

        self.assertEqual(allocated.get("ZONE_HIGH", 0), 4)
        self.assertEqual(allocated.get("ZONE_LOW", 0), 1)
    def test_multiple_locations_and_zones(self):
        resources = [
            {
                "resource_id": "AMB_A",
                "resource_type": "ambulance",
                "location_id": "LOC_A",
                "available_quantity": 3,
            },
            {
                "resource_id": "AMB_B",
                "resource_type": "ambulance",
                "location_id": "LOC_B",
                "available_quantity": 2,
            },
        ]

        demands = [
            {
                "demand_id": "REQ_X",
                "zone_id": "ZONE_X",
                "resource_type": "ambulance",
                "required_quantity": 3,
                "priority": 5,
            },
            {
                "demand_id": "REQ_Y",
                "zone_id": "ZONE_Y",
                "resource_type": "ambulance",
                "required_quantity": 2,
                "priority": 3,
            },
        ]

        travel_costs = {
            ("LOC_A", "ZONE_X"): 2,
            ("LOC_A", "ZONE_Y"): 8,
            ("LOC_B", "ZONE_X"): 7,
            ("LOC_B", "ZONE_Y"): 1,
        }

        result = allocate_resources(
            resources, demands, travel_costs
        )

        self.assertIn(result["status"], {"optimal", "feasible"})

        total_allocated = sum(
            row["quantity"] for row in result["allocations"]
        )
        self.assertEqual(total_allocated, 5)

        allocated_by_zone = {}
        for row in result["allocations"]:
            zone = row["zone_id"]
            allocated_by_zone[zone] = (
                allocated_by_zone.get(zone, 0) + row["quantity"]
            )

        self.assertEqual(allocated_by_zone.get("ZONE_X", 0), 3)
        self.assertEqual(allocated_by_zone.get("ZONE_Y", 0), 2)

        allocated_by_resource = {}
        for row in result["allocations"]:
            resource = row["resource_id"]
            allocated_by_resource[resource] = (
                allocated_by_resource.get(resource, 0)
                + row["quantity"]
            )

        self.assertLessEqual(allocated_by_resource.get("AMB_A", 0), 3)
        self.assertLessEqual(allocated_by_resource.get("AMB_B", 0), 2)

if __name__ == "__main__":
    unittest.main()