"""NetworkX-backed campus graph wrapper, validation, and scenario loader."""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Iterable

import networkx as nx

from a03_evacuation.models import EdgeSpec, NodeSpec, ScenarioSpec


DEFAULT_SCENARIO_DIR = Path(__file__).resolve().parents[2] / "data" / "scenarios"


class CampusGraph:
    """Wrapper around NetworkX Graph with campus-specific queries and dynamic states."""

    def __init__(self, scenario: ScenarioSpec) -> None:
        self.scenario = scenario
        self.graph = nx.Graph()
        self.nodes_by_id: dict[str, NodeSpec] = {}
        self.edges_by_id: dict[str, EdgeSpec] = {}
        self.edge_lookup: dict[tuple[str, str], EdgeSpec] = {}

        for node in scenario.nodes:
            self.nodes_by_id[node.id] = node
            self.graph.add_node(
                node.id,
                label=node.label,
                x=node.x,
                y=node.y,
                floor=node.floor,
                node_type=node.node_type,
                exit_capacity=node.exit_capacity,
            )

        for edge in scenario.edges:
            self.edges_by_id[edge.id] = edge
            self.edge_lookup[(edge.u, edge.v)] = edge
            self.edge_lookup[(edge.v, edge.u)] = edge
            self.graph.add_edge(
                edge.u,
                edge.v,
                id=edge.id,
                distance=edge.distance,
                base_travel_time=edge.base_travel_time,
                capacity=edge.capacity,
                hazard_risk=edge.hazard_risk,
                kind=edge.kind,
            )

        self.exit_ids: list[str] = [
            n.id for n in scenario.nodes if n.node_type == "exit"
        ]

    def get_edge(self, u: str, v: str) -> EdgeSpec:
        return self.edge_lookup[(u, v)]

    def neighbors(self, node_id: str) -> list[str]:
        return list(self.graph.neighbors(node_id))

    def euclidean_distance(self, u: str, v: str) -> float:
        nu, nv = self.nodes_by_id[u], self.nodes_by_id[v]
        return math.hypot(nu.x - nv.x, nu.y - nv.y)

    def min_time_heuristic(self, node_id: str, target_ids: Iterable[str]) -> float:
        """Strictly admissible & consistent heuristic: min Euclidean dist / max_speed."""
        max_speed = self.scenario.config.max_speed_mps
        best = math.inf
        for t in target_ids:
            d = self.euclidean_distance(node_id, t) / max_speed
            if d < best:
                best = d
        return best if math.isfinite(best) else 0.0

    def is_connected(self, blocked_edges: set[str] | None = None) -> bool:
        """Check whether the campus graph remains connected given blocked edges."""
        g = self.active_subgraph(blocked_edges or set())
        return nx.is_connected(g) if len(g) > 0 else True

    def active_subgraph(self, blocked_edges: set[str]) -> nx.Graph:
        """Return a NetworkX subgraph excluding blocked edge IDs."""
        g = nx.Graph()
        g.add_nodes_from(self.graph.nodes(data=True))
        for u, v, data in self.graph.edges(data=True):
            if data["id"] not in blocked_edges:
                g.add_edge(u, v, **data)
        return g

    def reachable_exits(self, start_node: str, blocked_edges: set[str]) -> list[str]:
        """Return all exit IDs reachable from start_node given blocked edges."""
        g = self.active_subgraph(blocked_edges)
        if start_node not in g:
            return []
        comp = nx.node_connected_component(g, start_node)
        return [eid for eid in self.exit_ids if eid in comp]

    def bottleneck_edges(self, top_k: int = 5) -> list[tuple[str, float]]:
        """Use NetworkX edge betweenness centrality to identify structural bottlenecks."""
        bet = nx.edge_betweenness_centrality(self.graph, weight="base_travel_time")
        scored = [
            (self.edge_lookup[(u, v)].id, score)
            for (u, v), score in bet.items()
        ]
        scored.sort(key=lambda item: item[1], reverse=True)
        return scored[:top_k]

    def nx_shortest_path_cost(
        self, start: str, goal: str, blocked_edges: set[str] | None = None
    ) -> float | None:
        """Independent NetworkX Dijkstra cross-check for testing A* optimality."""
        g = self.active_subgraph(blocked_edges or set())
        try:
            return float(nx.shortest_path_length(g, start, goal, weight="base_travel_time"))
        except nx.NetworkXNoPath:
            return None


def list_scenarios(scenario_dir: Path | None = None) -> list[Path]:
    """List all scenario JSON files in sorted order."""
    directory = scenario_dir or DEFAULT_SCENARIO_DIR
    return sorted(directory.glob("*.json"))


def load_scenario(path_or_name: str | Path, scenario_dir: Path | None = None) -> ScenarioSpec:
    """Load and validate a scenario JSON file by path or short name."""
    candidate = Path(path_or_name)
    if not candidate.exists():
        directory = scenario_dir or DEFAULT_SCENARIO_DIR
        name = str(path_or_name)
        if not name.endswith(".json"):
            name = f"{name}.json"
        candidate = directory / name
    if not candidate.exists():
        raise FileNotFoundError(f"Scenario file not found: {path_or_name}")

    raw = json.loads(candidate.read_text(encoding="utf-8"))
    return ScenarioSpec.model_validate(raw)
