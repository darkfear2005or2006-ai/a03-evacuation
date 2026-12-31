"""Reproducible evaluation & Monte Carlo benchmark harness across scenarios and planners."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from a03_evacuation.campus import load_scenario
from a03_evacuation.models import EvaluationMetrics, PlannerName, ScenarioSpec
from a03_evacuation.simulator import ALL_PLANNERS, EvacuationSimulator


@dataclass
class AggregatedMetrics:
    """Mean metrics across multiple Monte Carlo seeds for a (scenario, planner) pair."""

    scenario: str
    planner: str
    num_seeds: int
    evacuation_rate_pct: float
    completion_time_sec: float
    completion_time_std: float
    avg_travel_time_sec: float
    max_travel_time_sec: float
    congestion_wait_events: float
    capacity_violations: float
    hazard_exposures: float
    blocked_encounters: float
    replans: float
    replan_success_rate_pct: float
    nodes_expanded: float
    planner_runtime_ms: float


def evaluate_scenario(
    scenario: ScenarioSpec | str,
    planners: list[PlannerName] | None = None,
    seeds: list[int] | None = None,
    capacity_multiplier: float = 1.0,
) -> tuple[list[EvaluationMetrics], list[AggregatedMetrics]]:
    """Run all requested planners across all requested seeds on a scenario."""
    spec = load_scenario(scenario) if isinstance(scenario, str) else scenario
    planner_list = planners or list(ALL_PLANNERS)
    seed_list = seeds or [42]

    raw_results: list[EvaluationMetrics] = []
    aggregated: list[AggregatedMetrics] = []

    for planner in planner_list:
        runs: list[EvaluationMetrics] = []
        for s in seed_list:
            sim = EvacuationSimulator(
                spec,
                planner=planner,
                seed=s,
                capacity_multiplier=capacity_multiplier,
            )
            res = sim.run()
            runs.append(res.metrics)
            raw_results.append(res.metrics)

        aggregated.append(
            AggregatedMetrics(
                scenario=spec.name,
                planner=planner,
                num_seeds=len(seed_list),
                evacuation_rate_pct=round(float(np.mean([r.evacuation_rate_pct for r in runs])), 2),
                completion_time_sec=round(float(np.mean([r.completion_time_sec for r in runs])), 2),
                completion_time_std=round(float(np.std([r.completion_time_sec for r in runs])), 2),
                avg_travel_time_sec=round(float(np.mean([r.avg_travel_time_sec for r in runs])), 2),
                max_travel_time_sec=round(float(np.mean([r.max_travel_time_sec for r in runs])), 2),
                congestion_wait_events=round(float(np.mean([r.congestion_wait_events for r in runs])), 2),
                capacity_violations=round(float(np.mean([r.capacity_violations for r in runs])), 2),
                hazard_exposures=round(float(np.mean([r.hazard_exposures for r in runs])), 2),
                blocked_encounters=round(float(np.mean([r.blocked_encounters for r in runs])), 2),
                replans=round(float(np.mean([r.replans for r in runs])), 2),
                replan_success_rate_pct=round(
                    float(np.mean([r.replan_success_rate_pct for r in runs])), 2
                ),
                nodes_expanded=round(float(np.mean([r.nodes_expanded for r in runs])), 1),
                planner_runtime_ms=round(float(np.mean([r.planner_runtime_ms for r in runs])), 2),
            )
        )

    return raw_results, aggregated
