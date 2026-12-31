"""Course Topic 1: Agents & Environments / PEAS for multi-agent campus evacuees."""

from __future__ import annotations

from dataclasses import dataclass, field


PEAS_SPECIFICATION: dict[str, object] = {
    "agent_type": "Multi-Agent Goal- and Utility-Based Evacuation Routing Agents",
    "performance_measure": [
        "Maximize evacuation rate (% of agents safely reaching an exit)",
        "Minimize total evacuation completion time (makespan) and average travel time",
        "Minimize congestion wait events and corridor/exit capacity violations",
        "Minimize hazard exposure and blocked-corridor encounters",
    ],
    "environment": {
        "description": "Simulated multi-building university campus graph during an active emergency",
        "observability": "Partially observable (local visual confirmation + noisy campus sensors)",
        "determinism": "Stochastic (uncertain corridor travel times and noisy sensor reports)",
        "dynamics": "Dynamic (blockages and smoke spread mid-evacuation)",
        "time": "Discrete-time ticks (plus continuous-time discrete-event SimPy model)",
        "agents": "Multi-agent cooperative (shared corridor and exit capacity constraints)",
    },
    "actuators": [
        "Traverse adjacent corridor edge toward next waypoint",
        "Wait in queue when corridor capacity is full",
        "Trigger dynamic replanning / exit reassignment when blockage or high risk is detected",
    ],
    "sensors": [
        "Local direct observation of incident corridors (exact blockage confirmation at adjacent edges)",
        "Noisy campus hazard sensor network (true positive / false positive reports fed to Bayesian tracker)",
        "Shared corridor occupancy / congestion telemetry",
    ],
}


@dataclass
class EvacueeAgent:
    """Represents a single evacuee navigating the campus graph."""

    agent_id: str
    group_name: str
    start_node: str
    current_node: str
    speed_factor: float = 1.0
    assigned_exit: str | None = None
    departure_slot: int = 0
    planned_path: list[str] = field(default_factory=list)
    visited_nodes: list[str] = field(default_factory=list)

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

    def __post_init__(self) -> None:
        if not self.visited_nodes:
            self.visited_nodes.append(self.current_node)

    def next_waypoint(self) -> str | None:
        """Return the next node along planned_path after current_node, if any."""
        if not self.planned_path:
            return None
        if self.planned_path[0] == self.current_node:
            return self.planned_path[1] if len(self.planned_path) > 1 else None
        return self.planned_path[0]

    def advance_node(self, target_node: str) -> None:
        """Complete arrival at target_node and update path/history."""
        self.current_node = target_node
        self.visited_nodes.append(target_node)
        self.in_transit_edge = None
        self.in_transit_target = None
        self.remaining_edge_time = 0.0
        if self.planned_path and self.planned_path[0] == target_node:
            self.planned_path.pop(0)
        elif len(self.planned_path) >= 2 and self.planned_path[1] == target_node:
            self.planned_path = self.planned_path[1:]
