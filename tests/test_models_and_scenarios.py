"""Unit tests for Pydantic scenario validation and NetworkX CampusGraph."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from a03_evacuation.campus import CampusGraph, list_scenarios, load_scenario
from a03_evacuation.models import ScenarioSpec


def test_all_builtin_scenarios_load_and_validate() -> None:
    paths = list_scenarios()
    assert len(paths) >= 5
    for p in paths:
        sc = load_scenario(p)
        cg = CampusGraph(sc)
        assert len(cg.exit_ids) >= 1
        assert cg.is_connected()
        assert len(cg.bottleneck_edges(3)) >= 1


def test_rejects_inadmissible_edge_travel_time() -> None:
    raw = {
        "name": "bad_heuristic",
        "title": "Invalid Edge Speed",
        "nodes": [
            {"id": "A", "label": "Room A", "x": 0, "y": 0, "node_type": "room"},
            {"id": "E", "label": "Exit E", "x": 100, "y": 0, "node_type": "exit", "exit_capacity": 5},
        ],
        "edges": [
            # Euclidean=100m, max_speed=2.0 -> min possible time = 50s; 10s violates admissibility!
            {"id": "E1", "u": "A", "v": "E", "distance": 100, "base_travel_time": 10.0, "capacity": 4},
        ],
        "agent_groups": [{"group_name": "G1", "start_node": "A", "count": 2}],
    }
    with pytest.raises(ValidationError, match="admissibility"):
        ScenarioSpec.model_validate(raw)


def test_rejects_missing_exit_and_self_loop() -> None:
    no_exit = {
        "name": "no_exit",
        "title": "No Exit",
        "nodes": [
            {"id": "A", "label": "A", "x": 0, "y": 0, "node_type": "room"},
            {"id": "B", "label": "B", "x": 10, "y": 0, "node_type": "corridor"},
        ],
        "edges": [{"id": "E1", "u": "A", "v": "B", "distance": 12, "base_travel_time": 10, "capacity": 3}],
        "agent_groups": [{"group_name": "G1", "start_node": "A", "count": 1}],
    }
    with pytest.raises(ValidationError, match="exit"):
        ScenarioSpec.model_validate(no_exit)

    self_loop = {
        "name": "loop",
        "title": "Loop",
        "nodes": [
            {"id": "A", "label": "A", "x": 0, "y": 0, "node_type": "room"},
            {"id": "E", "label": "E", "x": 10, "y": 0, "node_type": "exit", "exit_capacity": 5},
        ],
        "edges": [{"id": "E1", "u": "A", "v": "A", "distance": 12, "base_travel_time": 10, "capacity": 3}],
        "agent_groups": [{"group_name": "G1", "start_node": "A", "count": 1}],
    }
    with pytest.raises(ValidationError, match="self-loop"):
        ScenarioSpec.model_validate(self_loop)
