"""Course Topic 3: Constraint Satisfaction Problem (CSP) for capacity-aware exit allocation.

Implements a custom CSP solver from scratch featuring:
- Variable ordering: MRV (Minimum Remaining Values) with cost-gap tie-breaking
- Value ordering: LCV (Least Constraining Value) balanced with travel-time cost
- Constraint propagation: AC-3 arc consistency + Forward Checking over exit capacities
- Graceful fallback when total evacuees exceed total reachable exit capacity
"""

from __future__ import annotations

import time
from collections import deque
from dataclasses import dataclass

from a03_evacuation.campus import CampusGraph
from a03_evacuation.search import EdgeCostFn, astar_search, default_edge_cost


@dataclass
class CSPAllocationResult:
    """Result of assigning evacuees (or groups) to exits and staggered departure slots."""

    solver: str
    assignments: dict[str, str]  # agent_id -> exit_id
    departure_slots: dict[str, int]  # agent_id -> departure tick offset
    exit_loads: dict[str, int]
    total_estimated_cost: float
    capacity_violations: int
    feasible: bool
    backtracks: int
    ac3_prunings: int
    runtime_ms: float


def compute_agent_exit_costs(
    campus: CampusGraph,
    agent_positions: dict[str, str],
    blocked_edges: set[str] | None = None,
    cost_fn: EdgeCostFn = default_edge_cost,
) -> dict[str, dict[str, float]]:
    """Compute shortest-path travel cost from each unique start node to every reachable exit."""
    unique_nodes = set(agent_positions.values())
    node_exit_costs: dict[str, dict[str, float]] = {}
    for node in unique_nodes:
        costs: dict[str, float] = {}
        for exit_id in campus.exit_ids:
            res = astar_search(campus, node, [exit_id], blocked_edges, cost_fn)
            if res.found:
                costs[exit_id] = res.cost
        node_exit_costs[node] = costs
    return {aid: dict(node_exit_costs[pos]) for aid, pos in agent_positions.items()}


def _run_ac3_capacity_pruning(
    domains: dict[str, list[str]],
    capacities: dict[str, int],
) -> tuple[bool, int]:
    """AC-3 style arc/global capacity consistency propagation.

    If a variable has a singleton domain {e} and exit e's remaining capacity drops to 0,
    remove e from all other unassigned variables' domains and re-enqueue affected arcs.
    """
    prunings = 0
    remaining_cap = dict(capacities)
    fixed: set[str] = set()
    queue: deque[str] = deque(v for v, dom in domains.items() if len(dom) == 1)

    while queue:
        var = queue.popleft()
        if var in fixed or not domains[var]:
            continue
        val = domains[var][0]
        if remaining_cap.get(val, 0) <= 0:
            return False, prunings
        fixed.add(var)
        remaining_cap[val] -= 1
        if remaining_cap[val] == 0:
            for other, dom in domains.items():
                if other not in fixed and val in dom:
                    dom.remove(val)
                    prunings += 1
                    if not dom:
                        return False, prunings
                    if len(dom) == 1:
                        queue.append(other)

    return True, prunings


def solve_exit_allocation_csp(
    campus: CampusGraph,
    agent_positions: dict[str, str],
    blocked_edges: set[str] | None = None,
    cost_fn: EdgeCostFn = default_edge_cost,
    capacity_multiplier: float = 1.0,
    max_backtracks: int = 5000,
) -> CSPAllocationResult:
    """Solve capacity-aware exit allocation with Backtracking + MRV + LCV + Forward Checking + AC-3."""
    t0 = time.perf_counter()
    agent_costs = compute_agent_exit_costs(campus, agent_positions, blocked_edges, cost_fn)

    capacities: dict[str, int] = {
        eid: max(1, int(round(campus.nodes_by_id[eid].exit_capacity * capacity_multiplier)))
        for eid in campus.exit_ids
    }

    # Only assign agents that have at least one reachable exit
    reachable_agents = [aid for aid, cmap in agent_costs.items() if cmap]
    domains: dict[str, list[str]] = {
        aid: sorted(agent_costs[aid].keys(), key=lambda e: agent_costs[aid][e])
        for aid in reachable_agents
    }

    ac3_ok, ac3_prunings = _run_ac3_capacity_pruning(
        {k: list(v) for k, v in domains.items()}, capacities
    )

    assignment: dict[str, str] = {}
    remaining_cap = dict(capacities)
    backtracks = 0
    feasible = False

    if ac3_ok and sum(capacities.values()) >= len(reachable_agents):
        # Backtracking search with MRV + LCV + Forward Checking
        def select_unassigned_var(cur_domains: dict[str, list[str]]) -> str | None:
            unassigned = [a for a in reachable_agents if a not in assignment]
            if not unassigned:
                return None
            # MRV: smallest domain first; tie-break by largest regret (cost difference between 1st & 2nd exit)
            def mrv_key(a: str) -> tuple[int, float]:
                dom = cur_domains[a]
                if len(dom) >= 2:
                    costs_sorted = sorted(agent_costs[a][e] for e in dom)
                    regret = -(costs_sorted[1] - costs_sorted[0])
                else:
                    regret = -1e9
                return (len(dom), regret)

            return min(unassigned, key=mrv_key)

        def order_values(var: str, cur_domains: dict[str, list[str]]) -> list[str]:
            # LCV + travel cost: prefer low-cost exits that still have plenty of slack capacity
            return sorted(
                cur_domains[var],
                key=lambda e: (
                    agent_costs[var][e]
                    + 12.0 * (1.0 - remaining_cap[e] / max(1, capacities[e]))
                ),
            )

        def backtrack(cur_domains: dict[str, list[str]]) -> bool:
            nonlocal backtracks
            var = select_unassigned_var(cur_domains)
            if var is None:
                return True
            if backtracks >= max_backtracks:
                return False

            for val in order_values(var, cur_domains):
                if remaining_cap[val] <= 0:
                    continue
                assignment[var] = val
                remaining_cap[val] -= 1

                # Forward checking: prune exhausted exit from unassigned domains
                next_domains = {k: list(v) for k, v in cur_domains.items()}
                fc_ok = True
                if remaining_cap[val] == 0:
                    for other in reachable_agents:
                        if other not in assignment and val in next_domains[other]:
                            next_domains[other].remove(val)
                            if not next_domains[other]:
                                fc_ok = False
                                break

                if fc_ok and backtrack(next_domains):
                    return True

                del assignment[var]
                remaining_cap[val] += 1
                backtracks += 1

            return False

        feasible = backtrack(domains)

    # Graceful minimum-violation fallback if problem is over-constrained or exceeds backtrack budget
    if not feasible:
        assignment = {}
        loads_tmp = {e: 0 for e in campus.exit_ids}
        # Sort by fewest reachable exits first (MRV)
        for aid in sorted(reachable_agents, key=lambda a: len(agent_costs[a])):
            best_exit = min(
                agent_costs[aid].keys(),
                key=lambda e: (
                    max(0, loads_tmp[e] + 1 - capacities[e]) * 1000.0
                    + agent_costs[aid][e]
                    + 15.0 * (loads_tmp[e] / max(1, capacities[e]))
                ),
            )
            assignment[aid] = best_exit
            loads_tmp[best_exit] += 1

    # Compute loads, violations, and staggered departure slots per start-node/exit pair
    exit_loads = {e: 0 for e in campus.exit_ids}
    for eid in assignment.values():
        exit_loads[eid] += 1

    violations = sum(max(0, exit_loads[e] - capacities[e]) for e in campus.exit_ids)
    total_cost = sum(agent_costs[a][e] for a, e in assignment.items())

    # Assign departure slots (0, 1, 2...) to smooth initial corridor surges
    departure_slots: dict[str, int] = {}
    group_counter: dict[tuple[str, str], int] = {}
    for aid in sorted(assignment.keys()):
        key = (agent_positions[aid], assignment[aid])
        idx = group_counter.get(key, 0)
        group_counter[key] = idx + 1
        # Stagger batches of 4 agents per tick
        departure_slots[aid] = idx // 4

    return CSPAllocationResult(
        solver="Custom CSP (Backtracking+MRV+LCV+FC+AC3)",
        assignments=assignment,
        departure_slots=departure_slots,
        exit_loads=exit_loads,
        total_estimated_cost=total_cost,
        capacity_violations=violations,
        feasible=feasible and violations == 0,
        backtracks=backtracks,
        ac3_prunings=ac3_prunings,
        runtime_ms=(time.perf_counter() - t0) * 1000,
    )
