"""Explore Tool: Google OR-Tools CP-SAT solver for optimal capacity-aware exit allocation.

Demonstrates an industrial constraint-programming solver beyond classroom instruction
and benchmarks it directly against our custom AC-3/Backtracking CSP solver.
"""

from __future__ import annotations

import time

from ortools.sat.python import cp_model

from a03_evacuation.campus import CampusGraph
from a03_evacuation.csp import (
    CSPAllocationResult,
    compute_agent_exit_costs,
    solve_exit_allocation_csp,
)
from a03_evacuation.search import EdgeCostFn, default_edge_cost


def solve_exit_allocation_ortools(
    campus: CampusGraph,
    agent_positions: dict[str, str],
    blocked_edges: set[str] | None = None,
    cost_fn: EdgeCostFn = default_edge_cost,
    capacity_multiplier: float = 1.0,
    time_limit_sec: float = 2.0,
) -> CSPAllocationResult:
    """Solve capacity-aware exit assignment via OR-Tools CP-SAT integer programming."""
    t0 = time.perf_counter()
    agent_costs = compute_agent_exit_costs(campus, agent_positions, blocked_edges, cost_fn)
    capacities = {
        eid: max(1, int(round(campus.nodes_by_id[eid].exit_capacity * capacity_multiplier)))
        for eid in campus.exit_ids
    }
    reachable_agents = sorted(aid for aid, cmap in agent_costs.items() if cmap)

    model = cp_model.CpModel()
    x: dict[tuple[str, str], cp_model.IntVar] = {}

    for aid in reachable_agents:
        for eid in agent_costs[aid]:
            x[(aid, eid)] = model.new_bool_var(f"x_{aid}_{eid}")
        # Each reachable agent assigned to exactly one exit
        model.add(sum(x[(aid, eid)] for eid in agent_costs[aid]) == 1)

    # Soft overflow variables allow graceful optimization even when over-capacity
    overflow: dict[str, cp_model.IntVar] = {}
    max_load = model.new_int_var(0, max(1, len(reachable_agents)), "max_load")
    for eid in campus.exit_ids:
        assigned_here = [x[(aid, eid)] for aid in reachable_agents if (aid, eid) in x]
        load_expr = sum(assigned_here) if assigned_here else 0
        ov = model.new_int_var(0, max(0, len(reachable_agents)), f"ov_{eid}")
        overflow[eid] = ov
        model.add(load_expr <= capacities[eid] + ov)
        model.add(max_load >= load_expr)

    # Objective: minimize total travel cost (scaled x10 to int) + heavy overflow penalty + load balance
    cost_terms = [
        int(round(agent_costs[aid][eid] * 10)) * var
        for (aid, eid), var in x.items()
    ]
    overflow_terms = [100_000 * ov for ov in overflow.values()]
    model.minimize(sum(cost_terms) + sum(overflow_terms) + 50 * max_load)

    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = time_limit_sec
    solver.parameters.num_search_workers = 1  # deterministic
    status = solver.solve(model)

    assignments: dict[str, str] = {}
    exit_loads = {e: 0 for e in campus.exit_ids}
    if status in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        for (aid, eid), var in x.items():
            if solver.value(var) == 1:
                assignments[aid] = eid
                exit_loads[eid] += 1

    violations = sum(max(0, exit_loads[e] - capacities[e]) for e in campus.exit_ids)
    total_cost = sum(agent_costs[a][e] for a, e in assignments.items())

    departure_slots: dict[str, int] = {}
    group_counter: dict[tuple[str, str], int] = {}
    for aid in sorted(assignments.keys()):
        key = (agent_positions[aid], assignments[aid])
        idx = group_counter.get(key, 0)
        group_counter[key] = idx + 1
        departure_slots[aid] = idx // 4

    return CSPAllocationResult(
        solver="OR-Tools CP-SAT",
        assignments=assignments,
        departure_slots=departure_slots,
        exit_loads=exit_loads,
        total_estimated_cost=total_cost,
        capacity_violations=violations,
        feasible=status in (cp_model.OPTIMAL, cp_model.FEASIBLE) and violations == 0,
        backtracks=0,
        ac3_prunings=0,
        runtime_ms=(time.perf_counter() - t0) * 1000,
    )


def compare_csp_solvers(
    campus: CampusGraph,
    agent_positions: dict[str, str],
    blocked_edges: set[str] | None = None,
    cost_fn: EdgeCostFn = default_edge_cost,
    capacity_multiplier: float = 1.0,
) -> list[CSPAllocationResult]:
    """Benchmark custom Backtracking+AC-3 CSP solver vs Google OR-Tools CP-SAT."""
    return [
        solve_exit_allocation_csp(
            campus, agent_positions, blocked_edges, cost_fn, capacity_multiplier
        ),
        solve_exit_allocation_ortools(
            campus, agent_positions, blocked_edges, cost_fn, capacity_multiplier
        ),
    ]
