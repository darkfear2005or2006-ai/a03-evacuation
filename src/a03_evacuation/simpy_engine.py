"""Explore Tool: SimPy discrete-event queue & corridor-capacity simulation engine.

Models every campus corridor as a finite-capacity `simpy.Resource` and simulates
continuous-time stochastic evacuee traversal, comparing baseline shortest-path routes
against CSP-balanced capacity-aware routes.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import simpy

from a03_evacuation.campus import CampusGraph
from a03_evacuation.csp_ortools import solve_exit_allocation_ortools
from a03_evacuation.search import astar_search


@dataclass
class SimPyResult:
    """Discrete-event simulation metrics from SimPy."""

    strategy: str
    total_agents: int
    evacuated_agents: int
    makespan_sec: float
    avg_travel_time_sec: float
    avg_queue_wait_sec: float
    max_queue_wait_sec: float
    exit_throughput: dict[str, int]


def run_simpy_evacuation(
    campus: CampusGraph,
    strategy: str = "csp_balanced",
    seed: int = 42,
    capacity_multiplier: float = 1.0,
    blocked_edges: set[str] | None = None,
) -> SimPyResult:
    """Run a continuous-time SimPy discrete-event evacuation over the campus graph."""
    rng = np.random.default_rng(seed)
    blocked = blocked_edges or set()
    noise_std = campus.scenario.config.travel_time_noise_std

    # Spawn agents
    agent_positions: dict[str, str] = {}
    agent_speeds: dict[str, float] = {}
    idx = 0
    for grp in campus.scenario.agent_groups:
        for _ in range(grp.count):
            aid = f"A{idx:03d}"
            agent_positions[aid] = grp.start_node
            agent_speeds[aid] = grp.speed_factor
            idx += 1

    # Compute routes per strategy
    agent_paths: dict[str, list[str]] = {}
    departure_delays: dict[str, float] = {aid: 0.0 for aid in agent_positions}

    if strategy == "csp_balanced":
        alloc = solve_exit_allocation_ortools(
            campus, agent_positions, blocked_edges=blocked, capacity_multiplier=capacity_multiplier
        )
        for aid, start in agent_positions.items():
            target_exit = alloc.assignments.get(aid)
            if target_exit is None:
                continue
            res = astar_search(campus, start, [target_exit], blocked_edges=blocked)
            if res.found:
                agent_paths[aid] = res.path
                departure_delays[aid] = alloc.departure_slots.get(aid, 0) * 1.5
    else:
        for aid, start in agent_positions.items():
            res = astar_search(campus, start, campus.exit_ids, blocked_edges=blocked)
            if res.found:
                agent_paths[aid] = res.path

    env = simpy.Environment()
    edge_resources = {
        e.id: simpy.Resource(env, capacity=max(1, int(round(e.capacity * capacity_multiplier))))
        for e in campus.scenario.edges
    }
    exit_resources = {
        eid: simpy.Resource(
            env,
            capacity=max(1, int(round(campus.nodes_by_id[eid].exit_capacity * capacity_multiplier / 4))),
        )
        for eid in campus.exit_ids
    }

    travel_times: list[float] = []
    queue_waits: list[float] = []
    exit_throughput: dict[str, int] = {eid: 0 for eid in campus.exit_ids}

    def evacuee_process(aid: str, path: list[str], delay: float):
        if delay > 0:
            yield env.timeout(delay)
        t_start = env.now
        total_wait = 0.0

        for i in range(len(path) - 1):
            edge = campus.get_edge(path[i], path[i + 1])
            res = edge_resources[edge.id]
            t_req = env.now
            with res.request() as req:
                yield req
                total_wait += env.now - t_req
                mult = float(np.clip(rng.normal(1.0, noise_std), 0.65, 2.2))
                duration = (edge.base_travel_time / agent_speeds[aid]) * mult
                yield env.timeout(duration)

        exit_id = path[-1]
        t_req = env.now
        with exit_resources[exit_id].request() as req:
            yield req
            total_wait += env.now - t_req
            yield env.timeout(1.5)

        travel_times.append(env.now - t_start + delay)
        queue_waits.append(total_wait)
        exit_throughput[exit_id] += 1

    for aid, path in agent_paths.items():
        env.process(evacuee_process(aid, path, departure_delays[aid]))

    env.run()

    return SimPyResult(
        strategy=strategy,
        total_agents=len(agent_positions),
        evacuated_agents=len(travel_times),
        makespan_sec=float(env.now),
        avg_travel_time_sec=float(np.mean(travel_times)) if travel_times else 0.0,
        avg_queue_wait_sec=float(np.mean(queue_waits)) if queue_waits else 0.0,
        max_queue_wait_sec=float(np.max(queue_waits)) if queue_waits else 0.0,
        exit_throughput=exit_throughput,
    )
