"""Unit & acceptance tests for Multi-Agent Simulator and SimPy discrete-event engine."""

from __future__ import annotations

from a03_evacuation.campus import CampusGraph, load_scenario
from a03_evacuation.evaluation import evaluate_scenario
from a03_evacuation.simpy_engine import run_simpy_evacuation
from a03_evacuation.simulator import ALL_PLANNERS, EvacuationSimulator


def test_fixed_seed_reproducibility() -> None:
    sc = load_scenario("umt_main_campus")
    r1 = EvacuationSimulator(sc, planner="hybrid_full", seed=123).run().metrics
    r2 = EvacuationSimulator(sc, planner="hybrid_full", seed=123).run().metrics
    assert r1.model_dump(exclude={"planner_runtime_ms"}) == r2.model_dump(
        exclude={"planner_runtime_ms"}
    )


def test_acceptance_over_capacity_csp_beats_baseline() -> None:
    """SPEC Acceptance Test: CSP/Hybrid must eliminate exit cap violations and cut makespan vs baseline."""
    _, agg = evaluate_scenario(
        "edge_over_capacity",
        planners=["shortest_path_baseline", "csp_astar", "hybrid_full"],
        seeds=[42, 43, 44],
    )
    by_name = {a.planner: a for a in agg}
    base = by_name["shortest_path_baseline"]
    csp = by_name["csp_astar"]
    hyb = by_name["hybrid_full"]

    assert csp.evacuation_rate_pct == 100.0
    assert hyb.evacuation_rate_pct == 100.0
    assert csp.capacity_violations == 0.0
    assert hyb.capacity_violations == 0.0
    assert base.capacity_violations > 0.0
    assert hyb.completion_time_sec < base.completion_time_sec * 0.70
    assert hyb.congestion_wait_events < base.congestion_wait_events * 0.40


def test_acceptance_east_wing_blocked_replanning_and_hazard_reduction() -> None:
    """SPEC Acceptance Test: Dynamic/Hybrid planners must cut makespan & hazard exposure when east exits fail."""
    _, agg = evaluate_scenario(
        "edge_east_wing_blocked",
        planners=["shortest_path_baseline", "csp_astar", "bayesian_mdp", "hybrid_full"],
        seeds=[42, 43, 44],
    )
    by_name = {a.planner: a for a in agg}
    base = by_name["shortest_path_baseline"]
    hyb = by_name["hybrid_full"]

    assert hyb.evacuation_rate_pct == 100.0
    assert hyb.completion_time_sec < base.completion_time_sec * 0.70
    assert hyb.hazard_exposures < base.hazard_exposures * 0.15


def test_acceptance_disconnected_trapped_graceful_handling() -> None:
    """SPEC Acceptance Test: Isolated agents are cleanly marked trapped; reachable agents evacuate."""
    sc = load_scenario("edge_disconnected_trapped")
    for planner in ALL_PLANNERS:
        res = EvacuationSimulator(sc, planner=planner, seed=42).run()
        assert res.metrics.evacuated_agents == 10
        assert res.metrics.trapped_agents == 6
        assert res.metrics.total_agents == 16


def test_simpy_csp_balanced_reduces_queue_wait_vs_baseline() -> None:
    cg = CampusGraph(load_scenario("edge_over_capacity"))
    base = run_simpy_evacuation(cg, strategy="baseline", seed=42)
    bal = run_simpy_evacuation(cg, strategy="csp_balanced", seed=42)

    assert base.evacuated_agents == 36
    assert bal.evacuated_agents == 36
    assert bal.makespan_sec < base.makespan_sec * 0.50
    assert bal.avg_queue_wait_sec < base.avg_queue_wait_sec * 0.40
