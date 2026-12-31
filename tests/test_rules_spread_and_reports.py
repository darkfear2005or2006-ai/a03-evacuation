"""Unit & integration tests for SafetyRuleEngine, DynamicHazardModel, heterogeneous roles, narrator, and reporting."""

from __future__ import annotations

import json

import numpy as np

from a03_evacuation.campus import CampusGraph, load_scenario
from a03_evacuation.hazard import DynamicHazardModel
from a03_evacuation.narrator import generate_briefing
from a03_evacuation.reporting import (
    build_html_report,
    build_markdown_report,
    metrics_to_csv,
    metrics_to_json,
)
from a03_evacuation.rules import SafetyRuleEngine
from a03_evacuation.simulator import EvacuationSimulator


def test_forward_chaining_rules_elevator_and_mobility_and_exit_closure(umt_campus: CampusGraph) -> None:
    eng = SafetyRuleEngine(umt_campus)
    # Block all approaches to EXIT_E -> triggers R1 (elevator), R2 (stairs), R3 (high belief), R4 (exit closed)
    blocked = {"E_E_EXIT", "E_BPNE_E", "E_BPSE_E"}
    beliefs = {"E_Q_E": 0.90}
    res = eng.evaluate_for_agent(
        agent_id="A006",
        role="mobility_impaired",
        known_blocked=blocked,
        active_smoke=set(),
        edge_beliefs=beliefs,
        edge_loads={"E_Q_N": 10},
        use_belief_rules=True,
    )
    rule_ids = {fr.rule_id for fr in res.fired_rules}
    assert "R1_NO_ELEVATOR_IN_FIRE" in rule_ids
    assert "R2_MOBILITY_NO_STAIRS" in rule_ids
    assert "R3_AVOID_HIGH_BELIEF_CORRIDOR" in rule_ids
    assert "R4_EXIT_CLOSED_BY_HAZARD" in rule_ids
    assert "R6_CONGESTION_DIVERT" in rule_ids
    assert "E_LIB_ELEV" in res.forbidden_edges
    assert "E_AI_ST" in res.forbidden_edges
    assert "EXIT_E" in res.closed_exits


def test_fire_warden_gets_two_hop_perception(umt_campus: CampusGraph) -> None:
    eng = SafetyRuleEngine(umt_campus)
    res = eng.evaluate_for_agent("A015", "fire_warden", set(), set(), {}, {})
    assert res.perception_hops == 2
    assert any(fr.rule_id == "R5_WARDEN_EXTENDED_PERCEPTION" for fr in res.fired_rules)


def test_heterogeneous_mobility_impaired_never_uses_stairs_under_hybrid() -> None:
    sc = load_scenario("umt_main_campus")
    res = EvacuationSimulator(sc, planner="hybrid_full", seed=42, enable_dynamic_spread=True).run()
    assert res.metrics.accessibility_compliance_pct == 100.0
    assert res.metrics.rule_blocks_applied > 0
    cg = CampusGraph(sc)
    for agent in res.agents:
        if agent.role == "mobility_impaired":
            for eid in agent.traversed_edges:
                assert cg.edges_by_id[eid].kind != "stairs"
        assert agent.agent_id in res.route_explanations


def test_probabilistic_fire_and_smoke_spread_grows_deterministically(umt_campus: CampusGraph) -> None:
    model = DynamicHazardModel(umt_campus, enabled=True, fire_spread_prob=0.5, smoke_spread_prob=0.5)
    blocked = {"E_STNE_HE"}
    smoke = {"E_Q_E"}
    rng = np.random.default_rng(7)
    events: list[str] = []
    for tick in range(1, 6):
        events.extend(model.step(tick, blocked, smoke, rng))
    assert len(blocked) > 1 or len(smoke) > 1
    assert len(events) >= 1


def test_offline_narrator_falls_back_cleanly_without_ollama() -> None:
    sc = load_scenario("umt_main_campus")
    res = EvacuationSimulator(sc, planner="hybrid_full", seed=42).run()
    base = EvacuationSimulator(sc, planner="shortest_path_baseline", seed=42).run()

    # Empty URL -> classical template
    b1 = generate_briefing(res, baseline_res=base, ollama_url="")
    assert b1.mode == "classical_template"
    assert "umt_main_campus" in b1.text

    # Unreachable local port -> graceful fallback without raising
    b2 = generate_briefing(res, baseline_res=base, ollama_url="http://127.0.0.1:19999", timeout_sec=0.3)
    assert b2.mode == "classical_template"
    assert "fell back" in b2.note.lower()


def test_report_exports_json_csv_markdown_and_html() -> None:
    sc = load_scenario("edge_over_capacity")
    r_base = EvacuationSimulator(sc, planner="shortest_path_baseline", seed=42).run()
    r_hyb = EvacuationSimulator(sc, planner="hybrid_full", seed=42).run()
    metrics = [r_base.metrics, r_hyb.metrics]

    j_str = metrics_to_json(metrics)
    assert len(json.loads(j_str)) == 2

    c_str = metrics_to_csv(metrics)
    assert "shortest_path_baseline" in c_str and "hybrid_full" in c_str

    md_str = build_markdown_report(r_hyb, metrics, "Briefing summary")
    assert "# A03 Evacuation Run Report" in md_str and "Briefing summary" in md_str

    html_str = build_html_report(r_hyb, metrics, "Briefing summary")
    assert "<!DOCTYPE html>" in html_str and "hybrid_full" in html_str
