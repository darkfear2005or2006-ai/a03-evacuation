"""Course Topic 1: Agents & Environments / PEAS for heterogeneous campus evacuees."""

from __future__ import annotations

from dataclasses import dataclass, field

from a03_evacuation.models import AgentRole


PEAS_SPECIFICATION: dict[str, object] = {
    "agent_type": "Heterogeneous Multi-Agent Goal-, Rule-, and Utility-Based Evacuation Agents",
    "roles": {
        "standard": "Regular student/staff evacuee (1.0x speed, 1-hop local perception)",
        "mobility_impaired": "Wheelchair / mobility-assisted evacuee (0.75x speed, strictly forbidden from stairs)",
        "slow_walker": "Injured / elderly / crowd-delayed evacuee (0.70x speed)",
        "fire_warden": "Trained campus responder (1.15x speed, 2-hop hazard sweep perception, confirms corridors early)",
    },
    "performance_measure": [
        "Maximize evacuation rate (% of agents safely reaching an exit)",
        "100% accessibility & safety rule compliance (zero stair use by mobility-impaired, zero elevator use in fire)",
        "Minimize total evacuation completion time (makespan) and average travel time",
        "Minimize congestion wait events, exit capacity violations, and hazard exposure",
    ],
    "environment": {
        "description": "Simulated multi-building university campus graph during an active, spreading emergency",
        "observability": "Partially observable (1-hop or 2-hop visual confirmation + noisy campus sensors)",
        "determinism": "Stochastic (uncertain corridor travel times, probabilistic fire/smoke spread, noisy sensors)",
        "dynamics": "Dynamic (scheduled + probabilistic spreading blockages and smoke mid-evacuation)",
        "time": "Discrete-time ticks (plus continuous-time discrete-event SimPy model)",
        "agents": "Multi-agent heterogeneous cooperative (shared corridor & exit capacity constraints)",
    },
    "actuators": [
        "Traverse adjacent permitted corridor edge toward next waypoint",
        "Wait in queue when corridor capacity is full",
        "Trigger dynamic replanning / CSP exit reassignment when blockage, smoke, or rule constraint fires",
    ],
    "sensors": [
        "Local visual confirmation of incident corridors (1-hop for evacuees, 2-hop sweep for Fire Wardens)",
        "Noisy campus hazard sensor network (TPR/FPR reports fed to Bayesian belief tracker)",
        "Shared corridor occupancy / congestion telemetry",
    ],
}


@dataclass
class EvacueeAgent:
    """Represents a single heterogeneous evacuee navigating the campus graph."""

    agent_id: str
    group_name: str
    start_node: str
    current_node: str
    speed_factor: float = 1.0
    role: AgentRole = "standard"
    assigned_exit: str | None = None
    departure_slot: int = 0
    planned_path: list[str] = field(default_factory=list)
    visited_nodes: list[str] = field(default_factory=list)
    traversed_edges: list[str] = field(default_factory=list)

    # Edge traversal progress state
    in_transit_edge: str | None = None
    in_transit_target: str | None = None
    remaining_edge_time: float = 0.0

    # Status & telemetry
    status: str = "active"  # "active" | "evacuated" | "trapped"
    evacuated_at_sec: float | None = None
    total_travel_time_sec: float = 0.0
    wait_events: int = 0
    hazard_exposures: int = 0
    blocked_encounters: int = 0
    replans: int = 0
    successful_replans: int = 0
    accessibility_violations: int = 0

    def __post_init__(self) -> None:
        if not self.visited_nodes:
            self.visited_nodes.append(self.current_node)

    def effective_speed(self) -> float:
        """Apply role-specific speed multiplier cleanly."""
        role_mult = {
            "standard": 1.0,
            "mobility_impaired": 0.78,
            "slow_walker": 0.72,
            "fire_warden": 1.15,
        }.get(self.role, 1.0)
        return self.speed_factor * role_mult

    def next_waypoint(self) -> str | None:
        """Return the next node along planned_path after current_node, if any."""
        if not self.planned_path:
            return None
        if self.planned_path[0] == self.current_node:
            return self.planned_path[1] if len(self.planned_path) > 1 else None
        return self.planned_path[0]

    def advance_node(self, target_node: str, edge_id: str | None = None) -> None:
        """Complete arrival at target_node and update path/history."""
        self.current_node = target_node
        self.visited_nodes.append(target_node)
        if edge_id is not None:
            self.traversed_edges.append(edge_id)
        self.in_transit_edge = None
        self.in_transit_target = None
        self.remaining_edge_time = 0.0
        if self.planned_path and self.planned_path[0] == target_node:
            self.planned_path.pop(0)
        elif len(self.planned_path) >= 2 and self.planned_path[1] == target_node:
            self.planned_path = self.planned_path[1:]
