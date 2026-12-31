"""Shared pytest fixtures for A03 Campus Emergency Routing Simulator."""

from __future__ import annotations

import pytest

from a03_evacuation.campus import CampusGraph, load_scenario
from a03_evacuation.models import ScenarioSpec


@pytest.fixture
def umt_scenario() -> ScenarioSpec:
    return load_scenario("umt_main_campus")


@pytest.fixture
def umt_campus(umt_scenario: ScenarioSpec) -> CampusGraph:
    return CampusGraph(umt_scenario)


@pytest.fixture
def over_cap_campus() -> CampusGraph:
    return CampusGraph(load_scenario("edge_over_capacity"))
