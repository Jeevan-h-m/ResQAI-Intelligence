ResQAI routing geometry patch

Copy the contents of this ZIP into the root of your ResQAI-Intelligence project,
allowing the three files to overwrite their existing counterparts:

- gis/routing/graph.py
- gis/routing/astar.py
- gis/resqai_planner.py

What changed:
1. A* now records the exact RoadNetwork.edges index selected for each path segment.
2. Route API dictionaries include edge_indices alongside path and total_cost.
3. OSM geometry assembly uses those exact edge indices instead of guessing among
   parallel edges by minimum travel time.
4. set_road_blocked() preserves edge geometry when changing blocked status.

Validation performed:
- py_compile passed for all three changed Python files.
- tests/routing/test_routing.py and test_astar_optimality.py: 5 passed,
  2 subtests passed.
- Targeted synthetic check passed for parallel-edge selection and geometry
  preservation across block/unblock.

Note: edge_indices are indices into the current in-memory RoadNetwork.edges list.
Do not persist and reuse them after rebuilding or reordering the graph. They are
used immediately by the planner to construct the route response.
