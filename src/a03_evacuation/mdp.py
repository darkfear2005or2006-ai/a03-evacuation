 """Course Topic 4b: Markov Decision Processes (MDP) — Value Iteration for Stochastic Routing.

Formulates campus evacuation under uncertain travel times and probabilistic blockages as a finite MDP:
- States S: campus nodes
- Actions A(s): move to adjacent node v via edge e=(s, v), or STAY
- Transitions T(s' | s, a):
    * With probability p_blocked(e): corridor is blocked -> bounce back to s with blockage penalty
    * With probability (1 - p_blocked(e)) * (1 - p_delay): nominal traversal to v
    * With probability (1 - p_blocked(e)) * p_delay: delayed traversal (1.45x travel time) to v
- Solved via Bellman Value Iteration to convergence (max_s |V_{k+1}(s) - V_k(s)| < epsilon).
"""

from __future__ import annotations

import time
from dataclasses import dataclass

from a03_evacuation.campus import CampusGraph


@dataclass
class MDPResult:
    """Solved MDP value function, optimal policy, and convergence diagnostics."""

    values: dict[str, float]
    policy: dict[str, str | None]  # state_node -> next_node (None for terminal exit or trapped)
    iterations: int
    delta_history: list[float]
    converged: bool
    runtime_ms: float


def solve_campus_mdp(
    campus: CampusGraph,
    edge_beliefs: dict[str, float] | None = None,
    edge_loads: dict[str, int] | None = None,
    hard_blocked_edges: set[str] | None = None,
    preferred_exit: str | None = None,
    gamma: float = 0.96,
    epsilon: float = 1e-4,
    max_iterations: int = 300,
    delay_prob: float = 0.25,
    delay_factor: float = 1.45,
    blockage_penalty: float = 130.0,
    congestion_weight: float = 8.0,
) -> MDPResult:
    """Run Value Iteration on the campus graph and extract the optimal stochastic routing policy."""
    t0 = time.perf_counter()
    blocked = hard_blocked_edges or set()
    beliefs = edge_beliefs or {e.id: e.hazard_risk for e in campus.scenario.edges}
    loads = edge_loads or {}

    exit_set = set(campus.exit_ids)
    nodes = list(campus.nodes_by_id.keys())

    # Terminal rewards for exits (preferred_exit receives higher terminal utility when CSP-guided)
    terminal_value: dict[str, float] = {}
    for eid in exit_set:
        if preferred_exit is not None and eid == preferred_exit:
            terminal_value[eid] = 260.0
        elif preferred_exit is not None:
            terminal_value[eid] = 170.0
        else:
            terminal_value[eid] = 220.0

    V: dict[str, float] = {
        n: (terminal_value[n] if n in exit_set else 0.0) for n in nodes
    }
    delta_history: list[float] = []
    converged = False
    iterations = 0

    for it in range(1, max_iterations + 1):
        iterations = it
        max_delta = 0.0
        new_V = dict(V)

        for u in nodes:
            if u in exit_set:
                continue

            best_q = -1e9
            has_action = False
            for v in campus.neighbors(u):
                edge = campus.get_edge(u, v)
                if edge.id in blocked:
                    continue
                has_action = True
                p_block = min(0.98, max(0.0, beliefs.get(edge.id, edge.hazard_risk)))
                p_pass = 1.0 - p_block

                load = loads.get(edge.id, 0)
                cong_pen = congestion_weight * ((load / max(1, edge.capacity)) ** 2)
                r_nom = -(edge.base_travel_time + cong_pen)
                r_del = -(edge.base_travel_time * delay_factor + cong_pen)
                r_blk = -(edge.base_travel_time * 0.5 + blockage_penalty)

                q_val = (
                    p_pass * (1.0 - delay_prob) * (r_nom + gamma * V[v])
                    + p_pass * delay_prob * (r_del + gamma * V[v])
                    + p_block * (r_blk + gamma * V[u])
                )
                if q_val > best_q:
                    best_q = q_val

            if not has_action:
                # Trapped node: finite negative utility for waiting in place
                best_q = -250.0

            new_V[u] = best_q
            diff = abs(new_V[u] - V[u])
            if diff > max_delta:
                max_delta = diff

        V = new_V
        delta_history.append(max_delta)
        if max_delta < epsilon:
            converged = True
            break

    # Policy extraction: pi*(u) = argmax_v Q(u, v)
    policy: dict[str, str | None] = {}
    for u in nodes:
        if u in exit_set:
            policy[u] = None
            continue
        best_v: str | None = None
        best_q = -1e9
        for v in campus.neighbors(u):
            edge = campus.get_edge(u, v)
            if edge.id in blocked:
                continue
            p_block = min(0.98, max(0.0, beliefs.get(edge.id, edge.hazard_risk)))
            p_pass = 1.0 - p_block
            load = loads.get(edge.id, 0)
            cong_pen = congestion_weight * ((load / max(1, edge.capacity)) ** 2)
            r_nom = -(edge.base_travel_time + cong_pen)
            r_del = -(edge.base_travel_time * delay_factor + cong_pen)
            r_blk = -(edge.base_travel_time * 0.5 + blockage_penalty)
            q_val = (
                p_pass * (1.0 - delay_prob) * (r_nom + gamma * V[v])
                + p_pass * delay_prob * (r_del + gamma * V[v])
                + p_block * (r_blk + gamma * V[u])
            )
            if q_val > best_q:
                best_q = q_val
                best_v = v
        policy[u] = best_v

    return MDPResult(
        values=V,
        policy=policy,
        iterations=iterations,
        delta_history=delta_history,
        converged=converged,
        runtime_ms=(time.perf_counter() - t0) * 1000,
    )


def rollout_mdp_path(
    campus: CampusGraph,
    start: str,
    policy: dict[str, str | None],
    max_hops: int = 40,
) -> list[str]:
    """Follow an MDP policy deterministically from start to an exit, preventing cycles."""
    exit_set = set(campus.exit_ids)
    path = [start]
    visited = {start}
    cur = start

    for _ in range(max_hops):
        if cur in exit_set:
            return path
        nxt = policy.get(cur)
        if nxt is None or nxt in visited:
            return []
        path.append(nxt)
        visited.add(nxt)
        cur = nxt

    return path if cur in exit_set else []
