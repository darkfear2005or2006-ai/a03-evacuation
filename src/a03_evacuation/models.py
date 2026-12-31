"""Pydantic data models for campus graphs, scenarios, events, heterogeneous agents, and metrics."""

from __future__ import annotations

from typing import Literal
from pydantic import BaseModel, Field, model_validator


NodeType = Literal["room", "corridor", "stairs", "courtyard", "exit"]
EdgeKind = Literal["corridor", "stairs", "walkway", "exit_gate", "elevator"]
AgentRole = Literal["standard", "mobility_impaired", "slow_walker", "fire_warden"]
EventType = Literal["blockage", "hazard_smoke", "clear"]
PlannerName = Literal[
    "shortest_path_baseline",
    "astar_dynamic",
    "csp_astar",
    "bayesian_mdp",
    "hybrid_full",
]


class NodeSpec(BaseModel):
    """A physical location on the simulated campus map."""

    id: str = Field(..., min_length=1)
    label: str = Field(..., min_length=1)
    x: float = Field(..., description="X coordinate in meters")
    y: float = Field(..., description="Y coordinate in meters")
    floor: int = Field(default=0, ge=0)
    node_type: NodeType
    exit_capacity: int = Field(
        default=0,
        ge=0,
        description="Max evacuees this exit can safely process (0 for non-exits)",
    )

    @model_validator(mode="after")
    def _validate_exit_capacity(self) -> "NodeSpec":
        if self.node_type == "exit" and self.exit_capacity <= 0:
            raise ValueError(f"Exit node '{self.id}' must have exit_capacity > 0")
        return self


class EdgeSpec(BaseModel):
    """An undirected traversable corridor, stairwell, walkway, elevator, or exit gate."""

    id: str = Field(..., min_length=1)
    u: str = Field(..., min_length=1)
    v: str = Field(..., min_length=1)
    distance: float = Field(..., gt=0.0, description="Physical length in meters")
    base_travel_time: float = Field(
        ..., gt=0.0, description="Nominal travel time in seconds (>= distance / max_speed)"
    )
    capacity: int = Field(..., ge=1, description="Max simultaneous agents per tick")
    hazard_risk: float = Field(
        default=0.05,
        ge=0.0,
        le=1.0,
        description="Prior probability of hazard/blockage on this edge",
    )
    kind: EdgeKind = "corridor"

    @model_validator(mode="after")
    def _validate_endpoints(self) -> "EdgeSpec":
        if self.u == self.v:
            raise ValueError(f"Edge '{self.id}' cannot be a self-loop on '{self.u}'")
        return self


class HazardEventSpec(BaseModel):
    """A scheduled dynamic hazard or blockage event during evacuation."""

    tick: int = Field(..., ge=0)
    edge_id: str = Field(..., min_length=1)
    event_type: EventType
    severity: float = Field(
        default=1.0,
        ge=0.0,
        le=1.0,
        description="1.0 = impassable blockage; <1.0 = hazardous slowdown",
    )
    description: str = ""


class AgentGroupSpec(BaseModel):
    """Declarative specification for spawning heterogeneous evacuee agents at a node."""

    group_name: str = Field(..., min_length=1)
    start_node: str = Field(..., min_length=1)
    count: int = Field(..., ge=1)
    speed_factor: float = Field(default=1.0, gt=0.2, le=2.0)
    role: AgentRole = Field(
        default="standard",
        description="Agent role: standard | mobility_impaired (no stairs) | slow_walker | fire_warden (2-hop sweep)",
    )


class SensorConfig(BaseModel):
    """Noise characteristics of campus emergency hazard sensors."""

    true_positive_rate: float = Field(default=0.88, gt=0.5, le=1.0)
    false_positive_rate: float = Field(default=0.08, ge=0.0, lt=0.5)
    spread_prior_bump: float = Field(default=0.12, ge=0.0, le=0.5)


class SimulationConfig(BaseModel):
    """Stochastic, fire-spread, and timing parameters for a scenario."""

    tick_seconds: float = Field(default=5.0, gt=0.0)
    max_ticks: int = Field(default=120, ge=10)
    max_speed_mps: float = Field(
        default=2.0,
        gt=0.1,
        description="Upper bound on agent speed (m/s) used for admissible A* heuristic",
    )
    travel_time_noise_std: float = Field(
        default=0.20,
        ge=0.0,
        le=1.0,
        description="Relative std dev of stochastic travel-time multiplier",
    )
    belief_block_threshold: float = Field(
        default=0.65,
        gt=0.0,
        le=1.0,
        description="Posterior P(blocked) above which risk-aware planners treat an edge as likely blocked",
    )
    enable_dynamic_spread: bool = Field(
        default=False,
        description="Enable probabilistic tick-by-tick fire & smoke spread to adjacent corridors",
    )
    fire_spread_prob: float = Field(
        default=0.08,
        ge=0.0,
        le=1.0,
        description="Per-tick probability that a smoke-filled edge escalates to a hard fire blockage",
    )
    smoke_spread_prob: float = Field(
        default=0.14,
        ge=0.0,
        le=1.0,
        description="Per-tick probability that fire spreads smoke to an adjacent open edge",
    )
    sensor: SensorConfig = Field(default_factory=SensorConfig)


class ScenarioSpec(BaseModel):
    """Complete validated campus evacuation scenario."""

    name: str = Field(..., min_length=1)
    title: str = Field(..., min_length=1)
    description: str = ""
    nodes: list[NodeSpec] = Field(..., min_length=2)
    edges: list[EdgeSpec] = Field(..., min_length=1)
    agent_groups: list[AgentGroupSpec] = Field(..., min_length=1)
    hazard_events: list[HazardEventSpec] = Field(default_factory=list)
    config: SimulationConfig = Field(default_factory=SimulationConfig)

    @model_validator(mode="after")
    def _validate_graph_integrity(self) -> "ScenarioSpec":
        node_ids = {n.id for n in self.nodes}
        if len(node_ids) != len(self.nodes):
            raise ValueError("Duplicate node IDs found in scenario")

        exits = [n for n in self.nodes if n.node_type == "exit"]
        if not exits:
            raise ValueError("Scenario must define at least one exit node")

        edge_ids = set()
        node_map = {n.id: n for n in self.nodes}
        for e in self.edges:
            if e.id in edge_ids:
                raise ValueError(f"Duplicate edge ID '{e.id}'")
            edge_ids.add(e.id)
            if e.u not in node_ids or e.v not in node_ids:
                raise ValueError(f"Edge '{e.id}' references unknown node ({e.u}, {e.v})")
            nu, nv = node_map[e.u], node_map[e.v]
            euclid = ((nu.x - nv.x) ** 2 + (nu.y - nv.y) ** 2) ** 0.5
            min_possible_time = euclid / self.config.max_speed_mps
            if e.base_travel_time + 1e-6 < min_possible_time:
                raise ValueError(
                    f"Edge '{e.id}' base_travel_time ({e.base_travel_time:.2f}s) is less than "
                    f"Euclidean/max_speed ({min_possible_time:.2f}s), which would break A* admissibility"
                )

        for grp in self.agent_groups:
            if grp.start_node not in node_ids:
                raise ValueError(f"Agent group '{grp.group_name}' references unknown node '{grp.start_node}'")

        for ev in self.hazard_events:
            if ev.edge_id not in edge_ids:
                raise ValueError(f"Hazard event at tick {ev.tick} references unknown edge '{ev.edge_id}'")

        return self


class EvaluationMetrics(BaseModel):
    """Quantitative metrics collected from a single evacuation simulation run."""

    scenario: str
    planner: str
    seed: int
    total_agents: int
    evacuated_agents: int
    trapped_agents: int
    evacuation_rate_pct: float
    completion_time_sec: float
    avg_travel_time_sec: float
    max_travel_time_sec: float
    congestion_wait_events: int
    capacity_violations: int
    hazard_exposures: int
    blocked_encounters: int
    replans: int
    successful_replans: int
    replan_success_rate_pct: float
    nodes_expanded: int
    planner_runtime_ms: float
    rule_blocks_applied: int = 0
    accessibility_compliance_pct: float = 100.0
