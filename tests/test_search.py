"""Unit tests for BFS, UCS, Greedy Best-First, and A* search."""

from __future__ import annotations

import math

from a03_evacuation.campus import CampusGraph
from a03_evacuation.search import (
    astar_search,
    compare_search_algorithms,
    make_dynamic_edge_cost,
    ucs_search,
)


def test_heuristic_admissibility_and_consistency(umt_campus: CampusGraph) -> None:
    """Verify h(u) <= cost(u, v) + h(v) (consistency) and h(u) <= true shortest cost (admissibility)."""
    exits = umt_campus.exit_ids
    for edge in umt_campus.scenario.edges:
        hu = umt_campus.min_time_heuristic(edge.u, exits)
        hv = umt_campus.min_time_heuristic(edge.v, exits)
        assert hu <= edge.base_travel_time + hv + 1e-6
        assert hv <= edge.base_travel_time + hu + 1e-6

    for nid in umt_campus.nodes_by_id:
        h = umt_campus.min_time_heuristic(nid, exits)
        best_true = min(
            umt_campus.nx_shortest_path_cost(nid, eid) or math.inf for eid in exits
        )
        assert h <= best_true + 1e-6


def test_astar_matches_ucs_and_networkx_dijkstra_optimality(umt_campus: CampusGraph) -> None:
    for start in ["AI_LAB", "LIBRARY", "AUDITORIUM", "CAFE", "ENG_LAB", "QUAD"]:
        for goal in umt_campus.exit_ids:
            a_res = astar_search(umt_campus, start, [goal])
            u_res = ucs_search(umt_campus, start, [goal])
            nx_cost = umt_campus.nx_shortest_path_cost(start, goal)
            assert a_res.found and u_res.found and nx_cost is not None
            assert math.isclose(a_res.cost, u_res.cost, rel_tol=1e-6)
            assert math.isclose(a_res.cost, nx_cost, rel_tol=1e-6)
            # A* should never expand more nodes than UCS with a consistent heuristic
            assert a_res.nodes_expanded <= u_res.nodes_expanded


def test_search_handles_blockages_and_unreachable_goals(umt_campus: CampusGraph) -> None:
    # Block all approaches to EXIT_E
    blocked = {"E_E_EXIT", "E_BPNE_E", "E_BPSE_E"}
    res_to_e = astar_search(umt_campus, "AUDITORIUM", ["EXIT_E"], blocked_edges=blocked)
    assert not res_to_e.found
    assert res_to_e.path == []

    # Still finds an alternative exit
    res_any = astar_search(umt_campus, "AUDITORIUM", umt_campus.exit_ids, blocked_edges=blocked)
    assert res_any.found
    assert res_any.path[-1] in {"EXIT_N", "EXIT_S", "EXIT_W"}


def test_compare_search_and_dynamic_cost(umt_campus: CampusGraph) -> None:
    results = compare_search_algorithms(umt_campus, "AI_LAB", ["EXIT_S"])
    assert [r.algorithm for r in results] == ["BFS", "UCS", "Greedy", "A*"]
    assert all(r.found for r in results)

    # Dynamic cost penalizes high belief & high load
    cost_fn = make_dynamic_edge_cost(
        edge_beliefs={"E_AI_BPNW": 0.95},
        edge_loads={"E_AI_BPNW": 10},
    )
    e = umt_campus.edges_by_id["E_AI_BPNW"]
    assert cost_fn(e) > e.base_travel_time + 30.0
