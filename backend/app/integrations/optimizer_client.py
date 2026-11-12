"""Backend adapter for ResQAI resource optimization."""

from gis.optimization.service import allocate_resources


def optimize_resources(resources, demands, travel_costs):
    return allocate_resources(
        resources,
        demands,
        travel_costs,
    )