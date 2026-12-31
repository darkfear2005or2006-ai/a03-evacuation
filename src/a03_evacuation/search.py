"""Course Topic 2: Uninformed and Informed Search (BFS, UCS, Greedy, A*).

A* uses a strictly admissible & consistent heuristic h(n) = min_exit(Euclidean(n, exit) / max_speed),
guaranteed to find optimal minimum-cost paths when edge costs >= base_travel_time.
Also supports risk- and congestion-aware dynamic edge costs for emergency routing.
"""

from __future__ import annotations

import heapq
import time
from collections import deque
from dataclasses import dataclass
from typing import Callable, Iterable

from a03_evacuation.campus import CampusGraph
from a03_evacuation.models import EdgeSpec


EdgeCostFn = Callable[[EdgeSpec], float]


@dataclass
class SearchResult:
    """Outcome and search-cost telemetry of a graph search invocation."""

    algorithm: str
    path: list[str]
    cost: float
    nodes_expanded: int
    runtime_ms: float
    found: bool


def _reconstruct_path(parent: dict[str, str | None], goal: str) -> list[str]:
    path: list[str] = []
    cur: str | None = goal
    while cur is not None:
        path.append(cur)
        cur = parent[cur]
    path.reverse()
    return path


def default_edge_cost(edge: EdgeSpec) -> float:
    return edge.base_travel_time


def make_dynamic_edge_cost(
    edge_beliefs: dict[str, float] | None = None,
    edge_loads: dict[str, int] | None = None,
    risk_weight: float = 45.0,
    congestion_weight: float = 8.0,
) -> EdgeCostFn:
    """Build a dynamic edge cost function combining travel time, hazard risk, and congestion.

    Because every added penalty is non-negative, edge_cost(e) >= base_travel_time(e) >= h(u) - h(v),
    preserving admissibility of the Euclidean/max_speed heuristic!
    """

    def _cost(edge: EdgeSpec) -> float:
        cost = edge.base_travel_time
        if edge_beliefs is not None:
            p_blocked = edge_beliefs.get(edge.id, edge.hazard_risk)
            # Convex penalty encourages steering away from risky corridors before hard blockage
            cost += risk_weight * (p_blocked ** 1.5)
        if edge_loads is not None:
            load = edge_loads.get(edge.id, 0)
            utilization = load / max(1, edge.capacity)
            cost += congestion_weight * (utilization ** 2)
        return cost

    return _cost


def bfs_search(
    campus: CampusGraph,
    start: str,
    goals: Iterable[str],
    blocked_edges: set[str] | None = None,
    cost_fn: EdgeCostFn = default_edge_cost,
) -> SearchResult:
    """Uninformed Breadth-First Search (optimal in hops, not necessarily travel time)."""
    t0 = time.perf_counter()
    goal_set = set(goals)
    blocked = blocked_edges or set()

    if start in goal_set:
        return SearchResult("BFS", [start], 0.0, 0, (time.perf_counter() - t0) * 1000, True)

    queue: deque[str] = deque([start])
    parent: dict[str, str | None] = {start: None}
    expanded = 0

    while queue:
        u = queue.popleft()
        expanded += 1
        for v in campus.neighbors(u):
            edge = campus.get_edge(u, v)
            if edge.id in blocked or v in parent:
                continue
            parent[v] = u
            if v in goal_set:
                path = _reconstruct_path(parent, v)
                cost = sum(
                    cost_fn(campus.get_edge(path[i], path[i + 1]))
                    for i in range(len(path) - 1)
                )
                return SearchResult(
                    "BFS", path, cost, expanded, (time.perf_counter() - t0) * 1000, True
                )
            queue.append(v)

    return SearchResult("BFS", [], float("inf"), expanded, (time.perf_counter() - t0) * 1000, False)


def ucs_search(
    campus: CampusGraph,
    start: str,
    goals: Iterable[str],
    blocked_edges: set[str] | None = None,
    cost_fn: EdgeCostFn = default_edge_cost,
) -> SearchResult:
    """Uninformed Uniform Cost Search / Dijkstra (optimal in cumulative edge cost)."""
    t0 = time.perf_counter()
    goal_set = set(goals)
    blocked = blocked_edges or set()

    frontier: list[tuple[float, str]] = [(0.0, start)]
    g_score: dict[str, float] = {start: 0.0}
    parent: dict[str, str | None] = {start: None}
    closed: set[str] = set()
    expanded = 0

    while frontier:
        g, u = heapq.heappop(frontier)
        if u in closed:
            continue
        closed.add(u)
        if u in goal_set:
            return SearchResult(
                "UCS",
                _reconstruct_path(parent, u),
                g,
                expanded,
                (time.perf_counter() - t0) * 1000,
                True,
            )
        expanded += 1
        for v in campus.neighbors(u):
            edge = campus.get_edge(u, v)
            if edge.id in blocked or v in closed:
                continue
            ng = g + cost_fn(edge)
            if ng < g_score.get(v, float("inf")):
                g_score[v] = ng
                parent[v] = u
                heapq.heappush(frontier, (ng, v))

    return SearchResult("UCS", [], float("inf"), expanded, (time.perf_counter() - t0) * 1000, False)


def greedy_best_first_search(
    campus: CampusGraph,
    start: str,
    goals: Iterable[str],
    blocked_edges: set[str] | None = None,
    cost_fn: EdgeCostFn = default_edge_cost,
) -> SearchResult:
    """Informed Greedy Best-First Search using h(n) only (fast, not guaranteed optimal)."""
    t0 = time.perf_counter()
    goal_list = list(goals)
    goal_set = set(goal_list)
    blocked = blocked_edges or set()

    h0 = campus.min_time_heuristic(start, goal_list)
    frontier: list[tuple[float, str]] = [(h0, start)]
    parent: dict[str, str | None] = {start: None}
    visited: set[str] = {start}
    expanded = 0

    while frontier:
        _, u = heapq.heappop(frontier)
        if u in goal_set:
            path = _reconstruct_path(parent, u)
            cost = sum(
                cost_fn(campus.get_edge(path[i], path[i + 1]))
                for i in range(len(path) - 1)
            )
            return SearchResult(
                "Greedy", path, cost, expanded, (time.perf_counter() - t0) * 1000, True
            )
        expanded += 1
        for v in campus.neighbors(u):
            edge = campus.get_edge(u, v)
            if edge.id in blocked or v in visited:
                continue
            visited.add(v)
            parent[v] = u
            heapq.heappush(frontier, (campus.min_time_heuristic(v, goal_list), v))

    return SearchResult("Greedy", [], float("inf"), expanded, (time.perf_counter() - t0) * 1000, False)


def astar_search(
    campus: CampusGraph,
    start: str,
    goals: Iterable[str],
    blocked_edges: set[str] | None = None,
    cost_fn: EdgeCostFn = default_edge_cost,
) -> SearchResult:
    """Informed A* Search with admissible & consistent Euclidean/max_speed heuristic."""
    t0 = time.perf_counter()
    goal_list = list(goals)
    goal_set = set(goal_list)
    blocked = blocked_edges or set()

    if not goal_list:
        return SearchResult("A*", [], float("inf"), 0, (time.perf_counter() - t0) * 1000, False)

    h0 = campus.min_time_heuristic(start, goal_list)
    frontier: list[tuple[float, float, str]] = [(h0, 0.0, start)]
    g_score: dict[str, float] = {start: 0.0}
    parent: dict[str, str | None] = {start: None}
    closed: set[str] = set()
    expanded = 0

    while frontier:
        _, g, u = heapq.heappop(frontier)
        if u in closed:
            continue
        closed.add(u)
        if u in goal_set:
            return SearchResult(
                "A*",
                _reconstruct_path(parent, u),
                g,
                expanded,
                (time.perf_counter() - t0) * 1000,
                True,
            )
        expanded += 1
        for v in campus.neighbors(u):
            edge = campus.get_edge(u, v)
            if edge.id in blocked or v in closed:
                continue
            ng = g + cost_fn(edge)
            if ng < g_score.get(v, float("inf")):
                g_score[v] = ng
                parent[v] = u
                f = ng + campus.min_time_heuristic(v, goal_list)
                heapq.heappush(frontier, (f, ng, v))

    return SearchResult("A*", [], float("inf"), expanded, (time.perf_counter() - t0) * 1000, False)


def compare_search_algorithms(
    campus: CampusGraph,
    start: str,
    goals: Iterable[str] | None = None,
    blocked_edges: set[str] | None = None,
    cost_fn: EdgeCostFn = default_edge_cost,
) -> list[SearchResult]:
    """Run BFS, UCS, Greedy, and A* on the same query for side-by-side comparison."""
    target_goals = list(goals) if goals is not None else list(campus.exit_ids)
    return [
        bfs_search(campus, start, target_goals, blocked_edges, cost_fn),
        ucs_search(campus, start, target_goals, blocked_edges, cost_fn),
        greedy_best_first_search(campus, start, target_goals, blocked_edges, cost_fn),
        astar_search(campus, start, target_goals, blocked_edges, cost_fn),
    ]
