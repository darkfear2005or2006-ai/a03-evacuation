"""Unit tests for Custom AC-3/Backtracking CSP and Google OR-Tools CP-SAT."""

from __future__ import annotations

from a03_evacuation.campus import CampusGraph, load_scenario
from a03_evacuation.csp import solve_exit_allocation_csp
from a03_evacuation.csp_ortools import compare_csp_solvers, solve_exit_allocation_ortools


def _agent_positions(campus: CampusGraph) -> dict[str, str]:
    pos: dict[str, str] = {}
    idx = 0
    for g in campus.scenario.agent_groups:
        for _ in range(g.count):
            pos[f"A{idx:03d}"] = g.start_node
            idx += 1
    return pos


def test_csp_solvers_satisfy_exit_capacities_on_over_capacity_scenario(over_cap_campus: CampusGraph) -> None:
    positions = _agent_positions(over_cap_campus)
    custom, ort = compare_csp_solvers(over_cap_campus, positions)

    for res in (custom, ort):
        assert res.feasible
        assert res.capacity_violations == 0
        assert len(res.assignments) == len(positions)
        for eid, load in res.exit_loads.items():
            assert load <= over_cap_campus.nodes_by_id[eid].exit_capacity


def test_csp_graceful_relaxation_when_total_agents_exceed_total_capacity(over_cap_campus: CampusGraph) -> None:
    # Shrink exit capacities by 0.25 -> total capacity < 36 agents
    positions = _agent_positions(over_cap_campus)
    custom = solve_exit_allocation_csp(over_cap_campus, positions, capacity_multiplier=0.25)
    ort = solve_exit_allocation_ortools(over_cap_campus, positions, capacity_multiplier=0.25)

    # Both must still assign every reachable agent gracefully without crashing
    assert len(custom.assignments) == len(positions)
    assert len(ort.assignments) == len(positions)
    assert custom.capacity_violations > 0
    assert ort.capacity_violations > 0


def test_csp_ignores_unreachable_agents_gracefully() -> None:
    cg = CampusGraph(load_scenario("edge_disconnected_trapped"))
    positions = _agent_positions(cg)
    blocked = {"D_BL_BR"}
    res = solve_exit_allocation_csp(cg, positions, blocked_edges=blocked)
    assert res.feasible
    assert len(res.assignments) == 10  # 10 reachable, 6 trapped in basement
