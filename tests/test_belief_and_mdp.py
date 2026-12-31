"""Unit tests for Bayesian Belief Updates and MDP Value Iteration."""

from __future__ import annotations

import math

from a03_evacuation.belief import BayesianBeliefTracker
from a03_evacuation.campus import CampusGraph
from a03_evacuation.mdp import rollout_mdp_path, solve_campus_mdp


def test_bayesian_belief_exact_math_and_monotonicity(umt_campus: CampusGraph) -> None:
    tracker = BayesianBeliefTracker(
        umt_campus, true_positive_rate=0.90, false_positive_rate=0.10
    )
    eid = "E_Q_E"
    p0 = tracker.get_belief(eid)

    # Exact Bayes check on positive alarm
    p1 = tracker.update_from_sensor(eid, alarm_triggered=True, tick=1)
    expected = (0.90 * p0) / (0.90 * p0 + 0.10 * (1.0 - p0))
    assert math.isclose(p1, expected, rel_tol=1e-5)
    assert p1 > p0

    # Clear reading lowers belief back down
    p2 = tracker.update_from_sensor(eid, alarm_triggered=False, tick=2)
    assert p2 < p1

    # Direct confirmation locks belief near 1.0
    p_conf = tracker.confirm_direct_observation(eid, is_blocked=True, tick=3)
    assert p_conf >= 0.99
    assert eid in tracker.confirmed_blocked


def test_bayesian_hazard_spread_increases_adjacent_priors(umt_campus: CampusGraph) -> None:
    tracker = BayesianBeliefTracker(umt_campus, spread_prior_bump=0.15)
    before = tracker.get_belief("E_Q_N")
    tracker.propagate_hazard_spread({"E_Q_E"}, tick=1)
    assert tracker.get_belief("E_Q_N") > before


def test_mdp_value_iteration_converges_and_avoids_high_risk_edge(umt_campus: CampusGraph) -> None:
    beliefs = {e.id: 0.02 for e in umt_campus.scenario.edges}
    # Make direct NW bypass extremely risky so MDP routes via STAIR_NW instead
    beliefs["E_AI_BPNW"] = 0.92
    mdp = solve_campus_mdp(umt_campus, edge_beliefs=beliefs)

    assert mdp.converged
    assert mdp.iterations < 300
    assert mdp.delta_history[-1] < 1e-4

    path = rollout_mdp_path(umt_campus, "AI_LAB", mdp.policy)
    assert len(path) >= 2
    assert path[-1] in set(umt_campus.exit_ids)
    assert "BYPASS_NW" not in path
