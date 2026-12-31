"""Multi-agent dynamic campus emergency evacuation simulator.

Supports five comparable planners:
1. shortest_path_baseline — static nearest-exit A* ignoring capacity, congestion, and sensor beliefs
2. astar_dynamic          — congestion-aware A* with reactive dynamic replanning on blockages
3. csp_astar              — Custom AC-3/Backtracking CSP capacity allocation + dynamic A*
4. bayesian_mdp           — Bayesian belief updates over noisy sensors + MDP Value Iteration policy
5. hybrid_full            — Integrated A03 system: Bayesian beliefs + CSP capacity allocation + risk/congestion A*/MDP
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field

import numpy as np

from a03_evacuation.agents import EvacueeAgent
from a03_evacuation.belief import BayesianBeliefTracker
from a03_evacuation.campus import CampusGraph
from a03_evacuation.csp import solve_exit_allocation_csp
from a03_evacuation.csp_ortools import solve_exit_allocation_ortools
from a03_evacuation.mdp import MDPResult, rollout_mdp_path, solve_campus_mdp
from a03_evacuation.models import EvaluationMetrics, PlannerName, ScenarioSpec
from a03_evacuation.search import astar_search, default_edge_cost, make_dynamic_edge_cost


ALL_PLANNERS: list[PlannerName] = [
    "shortest_path_baseline",
    "astar_dynamic",
    "csp_astar",
    "bayesian_mdp",
    "hybrid_full",
]


@dataclass
class TickSnapshot:
    """Complete visualizable state of the simulation at one discrete tick."""

    tick: int
    time_sec: float
    agent_positions: dict[str, str]
    agent_statuses: dict[str, str]
    agent_exits: dict[str, str | None]
    active_blockages: list[str]
    active_smoke: list[str]
    edge_loads: dict[str, int]
    edge_beliefs: dict[str, float]
    evacuated_count: int
    trapped_count: int
    events: list[str] = field(default_factory=list)


@dataclass
class SimulationRunResult:
    """Full output of a simulation run: metrics, tick-by-tick snapshots, and AI diagnostics."""

    metrics: EvaluationMetrics
    snapshots: list[TickSnapshot]
    agents: list[EvacueeAgent]
    exit_arrivals: dict[str, int]
    final_beliefs: dict[str, float]
    belief_history_count: int
    last_mdp_result: MDPResult | None = None


class EvacuationSimulator:
    """Discrete-time multi-agent campus evacuation engine."""

    def __init__(
        self,
        scenario: ScenarioSpec,
        planner: PlannerName = "hybrid_full",
        seed: int = 42,
        manual_blocked_edges: set[str] | None = None,
        capacity_multiplier: float = 1.0,
        travel_time_noise_std: float | None = None,
        sensor_tpr: float | None = None,
        sensor_fpr: float | None = None,
        use_ortools_csp: bool = False,
    ) -> None:
        self.scenario = scenario
        self.campus = CampusGraph(scenario)
        self.planner: PlannerName = planner
        self.seed = seed
        self.rng = np.random.default_rng(seed)
        self.manual_blocked_edges = set(manual_blocked_edges or set())
        self.capacity_multiplier = max(0.25, capacity_multiplier)
        self.noise_std = (
            scenario.config.travel_time_noise_std
            if travel_time_noise_std is None
            else travel_time_noise_std
        )
        self.use_ortools_csp = use_ortools_csp

        self.belief_tracker = BayesianBeliefTracker(
            self.campus,
            true_positive_rate=sensor_tpr,
            false_positive_rate=sensor_fpr,
        )

        # True environment hazard state
        self.true_blocked: set[str] = set(self.manual_blocked_edges)
        self.true_smoke: set[str] = set()
        # Agent-known confirmed blockages
        self.known_blocked: set[str] = set(self.manual_blocked_edges)

        self.agents: list[EvacueeAgent] = self._spawn_agents()
        self.exit_arrivals: dict[str, int] = {eid: 0 for eid in self.campus.exit_ids}
        self.edge_loads: dict[str, int] = {e.id: 0 for e in scenario.edges}
        self.nodes_expanded: int = 0
        self.planner_runtime_ms: float = 0.0
        self.last_mdp_result: MDPResult | None = None

    def _spawn_agents(self) -> list[EvacueeAgent]:
        agents: list[EvacueeAgent] = []
        idx = 0
        for grp in self.scenario.agent_groups:
            for _ in range(grp.count):
                agents.append(
                    EvacueeAgent(
                        agent_id=f"A{idx:03d}",
                        group_name=grp.group_name,
                        start_node=grp.start_node,
                        current_node=grp.start_node,
                        speed_factor=grp.speed_factor,
                    )
                )
                idx += 1
        return agents

    def _effective_edge_capacity(self, edge_id: str) -> int:
        base = self.campus.edges_by_id[edge_id].capacity
        return max(1, int(round(base * self.capacity_multiplier)))

    def _effective_exit_capacity(self, exit_id: str) -> int:
        base = self.campus.nodes_by_id[exit_id].exit_capacity
        return max(1, int(round(base * self.capacity_multiplier)))

    def _planning_blocked_set(self) -> set[str]:
        if self.planner in ("bayesian_mdp", "hybrid_full"):
            return self.known_blocked | self.belief_tracker.likely_blocked_edges()
        return set(self.known_blocked)

    def _cost_fn(self):
        if self.planner == "shortest_path_baseline":
            return default_edge_cost
        if self.planner in ("astar_dynamic", "csp_astar"):
            return make_dynamic_edge_cost(
                edge_beliefs=None,
                edge_loads=self.edge_loads,
                risk_weight=0.0,
                congestion_weight=10.0,
            )
        return make_dynamic_edge_cost(
            edge_beliefs=self.belief_tracker.beliefs,
            edge_loads=self.edge_loads,
            risk_weight=50.0,
            congestion_weight=10.0,
        )

    def _run_csp_allocation(self, active_agents: list[EvacueeAgent]) -> None:
        t0 = time.perf_counter()
        positions = {a.agent_id: a.current_node for a in active_agents}
        blocked = self._planning_blocked_set()
        cost_fn = self._cost_fn()

        if self.use_ortools_csp or self.planner == "hybrid_full":
            alloc = solve_exit_allocation_ortools(
                self.campus,
                positions,
                blocked_edges=blocked,
                cost_fn=cost_fn,
                capacity_multiplier=self.capacity_multiplier,
            )
        else:
            alloc = solve_exit_allocation_csp(
                self.campus,
                positions,
                blocked_edges=blocked,
                cost_fn=cost_fn,
                capacity_multiplier=self.capacity_multiplier,
            )

        self.planner_runtime_ms += (time.perf_counter() - t0) * 1000
        for a in active_agents:
            a.assigned_exit = alloc.assignments.get(a.agent_id)
            a.departure_slot = alloc.departure_slots.get(a.agent_id, 0)

    def _plan_agent_path(
        self,
        agent: EvacueeAgent,
        mdp_cache: dict[str | None, MDPResult] | None = None,
        is_replan: bool = False,
    ) -> bool:
        t0 = time.perf_counter()
        blocked = self._planning_blocked_set()
        cost_fn = self._cost_fn()

        if is_replan:
            agent.replans += 1

        path: list[str] = []

        if self.planner == "bayesian_mdp":
            key = agent.assigned_exit
            if mdp_cache is not None and key in mdp_cache:
                mdp_res = mdp_cache[key]
            else:
                mdp_res = solve_campus_mdp(
                    self.campus,
                    edge_beliefs=self.belief_tracker.beliefs,
                    edge_loads=self.edge_loads,
                    hard_blocked_edges=self.known_blocked,
                    preferred_exit=key,
                )
                self.last_mdp_result = mdp_res
                if mdp_cache is not None:
                    mdp_cache[key] = mdp_res
            path = rollout_mdp_path(self.campus, agent.current_node, mdp_res.policy)
            # Fallback to A* if MDP belief threshold avoided all corridors
            if not path:
                res = astar_search(
                    self.campus,
                    agent.current_node,
                    self.campus.exit_ids,
                    blocked_edges=self.known_blocked,
                    cost_fn=cost_fn,
                )
                self.nodes_expanded += res.nodes_expanded
                path = res.path
        else:
            goals = [agent.assigned_exit] if agent.assigned_exit else list(self.campus.exit_ids)
            res = astar_search(
                self.campus,
                agent.current_node,
                goals,
                blocked_edges=blocked,
                cost_fn=cost_fn,
            )
            self.nodes_expanded += res.nodes_expanded
            path = res.path

            # If preferred exit or belief-filtered graph has no path, fall back to any exit on known-open graph
            if not path:
                fallback = astar_search(
                    self.campus,
                    agent.current_node,
                    self.campus.exit_ids,
                    blocked_edges=self.known_blocked,
                    cost_fn=cost_fn,
                )
                self.nodes_expanded += fallback.nodes_expanded
                path = fallback.path
                if path:
                    agent.assigned_exit = path[-1]

        self.planner_runtime_ms += (time.perf_counter() - t0) * 1000

        if path:
            agent.planned_path = path
            if agent.assigned_exit is None:
                agent.assigned_exit = path[-1]
            if is_replan:
                agent.successful_replans += 1
            return True

        agent.planned_path = []
        return False

    def _apply_scheduled_events(self, tick: int) -> list[str]:
        events_log: list[str] = []
        for ev in self.scenario.hazard_events:
            if ev.tick != tick:
                continue
            if ev.event_type == "blockage":
                self.true_blocked.add(ev.edge_id)
                self.true_smoke.discard(ev.edge_id)
                events_log.append(f"Tick {tick}: BLOCKAGE on {ev.edge_id} ({ev.description})")
            elif ev.event_type == "hazard_smoke":
                if ev.edge_id not in self.true_blocked:
                    self.true_smoke.add(ev.edge_id)
                events_log.append(f"Tick {tick}: SMOKE on {ev.edge_id} ({ev.description})")
            elif ev.event_type == "clear":
                self.true_blocked.discard(ev.edge_id)
                self.true_smoke.discard(ev.edge_id)
                self.known_blocked.discard(ev.edge_id)
                self.belief_tracker.confirm_direct_observation(ev.edge_id, False, tick=tick)
                events_log.append(f"Tick {tick}: CLEARED {ev.edge_id}")
        return events_log

    def run(self) -> SimulationRunResult:
        """Execute the full multi-agent evacuation simulation and return metrics & trace."""
        cfg = self.scenario.config
        tick_sec = cfg.tick_seconds
        snapshots: list[TickSnapshot] = []

        # Apply tick-0 events before initial planning
        init_events = self._apply_scheduled_events(0)

        # Direct observations at tick 0 for agents already adjacent to a blocked edge
        for a in self.agents:
            for nb in self.campus.neighbors(a.current_node):
                eid = self.campus.get_edge(a.current_node, nb).id
                if eid in self.true_blocked:
                    self.known_blocked.add(eid)
                    self.belief_tracker.confirm_direct_observation(eid, True, tick=0)

        # Initial sensor sweep for probabilistic planners
        if self.planner in ("bayesian_mdp", "hybrid_full"):
            self.belief_tracker.step_noisy_sensors(
                self.true_blocked, self.true_smoke, self.rng, tick=0
            )
            self.belief_tracker.propagate_hazard_spread(self.known_blocked, tick=0)

        # Initial CSP allocation for CSP-enabled planners
        if self.planner in ("csp_astar", "hybrid_full"):
            self._run_csp_allocation(self.agents)

        # Initial path planning
        mdp_cache: dict[str | None, MDPResult] = {}
        for a in self.agents:
            if not self._plan_agent_path(a, mdp_cache=mdp_cache, is_replan=False):
                if not self.campus.reachable_exits(a.current_node, self.true_blocked):
                    a.status = "trapped"

        snapshots.append(self._make_snapshot(0, 0.0, init_events))

        completion_tick = 0
        for tick in range(1, cfg.max_ticks + 1):
            time_sec = tick * tick_sec
            events_log = self._apply_scheduled_events(tick)

            # Update noisy sensors & Bayesian beliefs
            if self.planner in ("bayesian_mdp", "hybrid_full"):
                self.belief_tracker.step_noisy_sensors(
                    self.true_blocked, self.true_smoke, self.rng, tick=tick
                )
                self.belief_tracker.propagate_hazard_spread(self.known_blocked, tick=tick)

            active_agents = [a for a in self.agents if a.status == "active"]
            if not active_agents:
                break

            completion_tick = tick
            mdp_cache = {}
            newly_discovered_blockage = False

            # 1. Advance agents already in transit on an edge
            for a in active_agents:
                if a.in_transit_edge is not None:
                    a.total_travel_time_sec += tick_sec
                    # If the edge became blocked while in transit, push agent back & replan
                    if a.in_transit_edge in self.true_blocked:
                        a.blocked_encounters += 1
                        a.hazard_exposures += 1
                        self.edge_loads[a.in_transit_edge] = max(
                            0, self.edge_loads[a.in_transit_edge] - 1
                        )
                        self.known_blocked.add(a.in_transit_edge)
                        self.belief_tracker.confirm_direct_observation(
                            a.in_transit_edge, True, tick=tick
                        )
                        newly_discovered_blockage = True
                        a.in_transit_edge = None
                        a.in_transit_target = None
                        a.remaining_edge_time = 0.0
                        continue

                    if a.in_transit_edge in self.true_smoke:
                        a.hazard_exposures += 1
                        # Smoke slows progress by 35%
                        a.remaining_edge_time -= tick_sec * 0.65
                    else:
                        a.remaining_edge_time -= tick_sec

                    if a.remaining_edge_time <= 1e-6:
                        self.edge_loads[a.in_transit_edge] = max(
                            0, self.edge_loads[a.in_transit_edge] - 1
                        )
                        target = a.in_transit_target
                        assert target is not None
                        a.advance_node(target)
                        if self.campus.nodes_by_id[a.current_node].node_type == "exit":
                            a.status = "evacuated"
                            a.evacuated_at_sec = time_sec
                            self.exit_arrivals[a.current_node] += 1

            # 2. Local perception for agents currently at a node
            active_agents = [a for a in self.agents if a.status == "active"]
            for a in active_agents:
                if a.in_transit_edge is not None:
                    continue
                for nb in self.campus.neighbors(a.current_node):
                    eid = self.campus.get_edge(a.current_node, nb).id
                    if eid in self.true_blocked and eid not in self.known_blocked:
                        self.known_blocked.add(eid)
                        self.belief_tracker.confirm_direct_observation(eid, True, tick=tick)
                        newly_discovered_blockage = True

            # 3. Periodic or event-driven CSP reallocation for CSP planners
            if newly_discovered_blockage and self.planner in ("csp_astar", "hybrid_full"):
                self.belief_tracker.propagate_hazard_spread(self.known_blocked, tick=tick)
                at_node_agents = [a for a in active_agents if a.in_transit_edge is None]
                if at_node_agents:
                    self._run_csp_allocation(at_node_agents)

            # 4. Decision & movement step for agents waiting at a node
            planning_blocked = self._planning_blocked_set()
            for a in active_agents:
                if a.in_transit_edge is not None or a.status != "active":
                    continue

                # Respect CSP staggered departure slot on early ticks
                if self.planner in ("csp_astar", "hybrid_full") and tick < a.departure_slot:
                    a.total_travel_time_sec += tick_sec
                    continue

                # Check if agent is truly trapped (no path to any exit in true graph)
                if not self.campus.reachable_exits(a.current_node, self.true_blocked):
                    a.status = "trapped"
                    events_log.append(f"Tick {tick}: Agent {a.agent_id} trapped at {a.current_node}")
                    continue

                nxt = a.next_waypoint()
                needs_replan = nxt is None

                if nxt is not None:
                    next_edge = self.campus.get_edge(a.current_node, nxt)
                    if next_edge.id in self.known_blocked:
                        needs_replan = True
                    elif self.planner != "shortest_path_baseline":
                        # Proactive replan if any edge on remaining path is known/likely blocked
                        for i in range(len(a.planned_path) - 1):
                            pe = self.campus.get_edge(a.planned_path[i], a.planned_path[i + 1])
                            if pe.id in planning_blocked:
                                needs_replan = True
                                break
                        # Congestion avoidance replanning for non-baseline planners
                        if (
                            not needs_replan
                            and self.edge_loads[next_edge.id] >= self._effective_edge_capacity(next_edge.id)
                            and len(self.campus.neighbors(a.current_node)) > 2
                        ):
                            needs_replan = True

                if needs_replan:
                    self._plan_agent_path(a, mdp_cache=mdp_cache, is_replan=True)
                    nxt = a.next_waypoint()
                    if nxt is None:
                        a.status = "trapped"
                        continue

                edge = self.campus.get_edge(a.current_node, nxt)

                # If baseline walks blindly into an unconfirmed true blockage
                if edge.id in self.true_blocked:
                    a.blocked_encounters += 1
                    a.total_travel_time_sec += tick_sec
                    self.known_blocked.add(edge.id)
                    self.belief_tracker.confirm_direct_observation(edge.id, True, tick=tick)
                    self._plan_agent_path(a, mdp_cache=mdp_cache, is_replan=True)
                    continue

                # Corridor capacity check
                eff_cap = self._effective_edge_capacity(edge.id)
                if self.edge_loads[edge.id] >= eff_cap:
                    a.wait_events += 1
                    a.total_travel_time_sec += tick_sec
                    continue

                # Enter corridor with stochastic travel time
                self.edge_loads[edge.id] += 1
                a.in_transit_edge = edge.id
                a.in_transit_target = nxt
                mult = float(np.clip(self.rng.normal(1.0, self.noise_std), 0.65, 2.2))
                a.remaining_edge_time = (edge.base_travel_time / a.speed_factor) * mult

                # Advance first partial tick immediately
                a.total_travel_time_sec += tick_sec
                if edge.id in self.true_smoke:
                    a.hazard_exposures += 1
                    a.remaining_edge_time -= tick_sec * 0.65
                else:
                    a.remaining_edge_time -= tick_sec

                if a.remaining_edge_time <= 1e-6:
                    self.edge_loads[edge.id] = max(0, self.edge_loads[edge.id] - 1)
                    a.advance_node(nxt)
                    if self.campus.nodes_by_id[a.current_node].node_type == "exit":
                        a.status = "evacuated"
                        a.evacuated_at_sec = time_sec
                        self.exit_arrivals[a.current_node] += 1

            snapshots.append(self._make_snapshot(tick, time_sec, events_log))

            if all(a.status != "active" for a in self.agents):
                break

        # Mark any remaining active agents after max_ticks as trapped/timed-out
        for a in self.agents:
            if a.status == "active":
                a.status = "trapped"

        metrics = self._build_metrics(completion_tick * tick_sec)
        return SimulationRunResult(
            metrics=metrics,
            snapshots=snapshots,
            agents=self.agents,
            exit_arrivals=self.exit_arrivals,
            final_beliefs=self.belief_tracker.snapshot(),
            belief_history_count=len(self.belief_tracker.history),
            last_mdp_result=self.last_mdp_result,
        )

    def _make_snapshot(self, tick: int, time_sec: float, events: list[str]) -> TickSnapshot:
        return TickSnapshot(
            tick=tick,
            time_sec=time_sec,
            agent_positions={a.agent_id: a.current_node for a in self.agents},
            agent_statuses={a.agent_id: a.status for a in self.agents},
            agent_exits={a.agent_id: a.assigned_exit for a in self.agents},
            active_blockages=sorted(self.true_blocked),
            active_smoke=sorted(self.true_smoke),
            edge_loads=dict(self.edge_loads),
            edge_beliefs=self.belief_tracker.snapshot(),
            evacuated_count=sum(1 for a in self.agents if a.status == "evacuated"),
            trapped_count=sum(1 for a in self.agents if a.status == "trapped"),
            events=events,
        )

    def _build_metrics(self, completion_time_sec: float) -> EvaluationMetrics:
        total = len(self.agents)
        evacuated = [a for a in self.agents if a.status == "evacuated"]
        trapped = total - len(evacuated)
        evac_times = [a.total_travel_time_sec for a in evacuated]

        capacity_violations = sum(
            max(0, self.exit_arrivals[eid] - self._effective_exit_capacity(eid))
            for eid in self.campus.exit_ids
        )
        total_replans = sum(a.replans for a in self.agents)
        succ_replans = sum(a.successful_replans for a in self.agents)

        return EvaluationMetrics(
            scenario=self.scenario.name,
            planner=self.planner,
            seed=self.seed,
            total_agents=total,
            evacuated_agents=len(evacuated),
            trapped_agents=trapped,
            evacuation_rate_pct=round(100.0 * len(evacuated) / max(1, total), 2),
            completion_time_sec=round(completion_time_sec, 2),
            avg_travel_time_sec=round(float(np.mean(evac_times)), 2) if evac_times else 0.0,
            max_travel_time_sec=round(float(np.max(evac_times)), 2) if evac_times else 0.0,
            congestion_wait_events=sum(a.wait_events for a in self.agents),
            capacity_violations=capacity_violations,
            hazard_exposures=sum(a.hazard_exposures for a in self.agents),
            blocked_encounters=sum(a.blocked_encounters for a in self.agents),
            replans=total_replans,
            successful_replans=succ_replans,
            replan_success_rate_pct=(
                round(100.0 * succ_replans / total_replans, 2) if total_replans > 0 else 100.0
            ),
            nodes_expanded=self.nodes_expanded,
            planner_runtime_ms=round(self.planner_runtime_ms, 2),
        )
