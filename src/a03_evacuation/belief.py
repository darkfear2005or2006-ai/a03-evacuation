"""Course Topic 4a: Probabilistic Reasoning — Bayesian Belief Updates over Uncertain Blockages.

Maintains posterior probability P(blocked_e | observations_{1:t}) for every campus edge using:
- Bayes' rule updates from noisy emergency sensor reports (TPR, FPR)
- Direct local visual confirmation when an agent inspects an incident corridor
- Spatial hazard-spread prior drift for edges adjacent to confirmed blockages
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from a03_evacuation.campus import CampusGraph


@dataclass
class BeliefUpdateRecord:
    """Audit log entry for a single Bayesian belief update."""

    tick: int
    edge_id: str
    source: str  # "sensor_alarm" | "sensor_clear" | "direct_blocked" | "direct_clear" | "spread"
    prior: float
    posterior: float


class BayesianBeliefTracker:
    """Tracks posterior blockage/hazard probabilities across all campus edges."""

    def __init__(
        self,
        campus: CampusGraph,
        true_positive_rate: float | None = None,
        false_positive_rate: float | None = None,
        spread_prior_bump: float | None = None,
    ) -> None:
        self.campus = campus
        cfg = campus.scenario.config.sensor
        self.tpr = cfg.true_positive_rate if true_positive_rate is None else true_positive_rate
        self.fpr = cfg.false_positive_rate if false_positive_rate is None else false_positive_rate
        self.spread_bump = (
            cfg.spread_prior_bump if spread_prior_bump is None else spread_prior_bump
        )
        self.beliefs: dict[str, float] = {
            edge.id: float(np.clip(edge.hazard_risk, 0.005, 0.95))
            for edge in campus.scenario.edges
        }
        self.confirmed_blocked: set[str] = set()
        self.history: list[BeliefUpdateRecord] = []

    def get_belief(self, edge_id: str) -> float:
        return self.beliefs.get(edge_id, 0.05)

    def snapshot(self) -> dict[str, float]:
        return dict(self.beliefs)

    def likely_blocked_edges(self, threshold: float | None = None) -> set[str]:
        """Return edge IDs whose posterior blockage probability exceeds threshold."""
        thresh = (
            self.campus.scenario.config.belief_block_threshold
            if threshold is None
            else threshold
        )
        return {
            eid
            for eid, prob in self.beliefs.items()
            if prob >= thresh or eid in self.confirmed_blocked
        }

    def update_from_sensor(self, edge_id: str, alarm_triggered: bool, tick: int = 0) -> float:
        """Exact Bayes' rule update for a binary noisy sensor observation.

        P(B | Z=1) = [P(Z=1 | B) * P(B)] / [P(Z=1 | B) * P(B) + P(Z=1 | ~B) * (1 - P(B))]
        P(B | Z=0) = [P(Z=0 | B) * P(B)] / [P(Z=0 | B) * P(B) + P(Z=0 | ~B) * (1 - P(B))]
        """
        if edge_id in self.confirmed_blocked:
            return self.beliefs[edge_id]

        prior = self.beliefs[edge_id]
        if alarm_triggered:
            likelihood_pos = self.tpr
            likelihood_neg = self.fpr
            source = "sensor_alarm"
        else:
            likelihood_pos = 1.0 - self.tpr
            likelihood_neg = 1.0 - self.fpr
            source = "sensor_clear"

        num = likelihood_pos * prior
        den = num + likelihood_neg * (1.0 - prior)
        posterior = prior if den <= 0.0 else float(np.clip(num / den, 0.002, 0.995))
        self.beliefs[edge_id] = posterior
        if abs(posterior - prior) >= 0.02:
            self.history.append(BeliefUpdateRecord(tick, edge_id, source, prior, posterior))
        return posterior

    def confirm_direct_observation(self, edge_id: str, is_blocked: bool, tick: int = 0) -> float:
        """Direct visual confirmation by an agent standing adjacent to edge_id."""
        prior = self.beliefs[edge_id]
        if is_blocked:
            self.confirmed_blocked.add(edge_id)
            posterior = 0.999
            source = "direct_blocked"
        else:
            self.confirmed_blocked.discard(edge_id)
            posterior = 0.005
            source = "direct_clear"
        self.beliefs[edge_id] = posterior
        self.history.append(BeliefUpdateRecord(tick, edge_id, source, prior, posterior))
        return posterior

    def propagate_hazard_spread(self, known_blocked: set[str], tick: int = 0) -> None:
        """Increase prior belief on edges sharing an endpoint with a confirmed blocked edge."""
        if self.spread_bump <= 0.0 or not known_blocked:
            return
        affected_nodes: set[str] = set()
        for eid in known_blocked:
            if eid in self.campus.edges_by_id:
                e = self.campus.edges_by_id[eid]
                affected_nodes.add(e.u)
                affected_nodes.add(e.v)

        for eid, edge in self.campus.edges_by_id.items():
            if eid in known_blocked or eid in self.confirmed_blocked:
                continue
            if edge.u in affected_nodes or edge.v in affected_nodes:
                prior = self.beliefs[eid]
                # Soft noisy-OR drift toward higher risk
                posterior = float(np.clip(prior + self.spread_bump * (1.0 - prior), 0.005, 0.90))
                if posterior > prior + 1e-4:
                    self.beliefs[eid] = posterior
                    self.history.append(BeliefUpdateRecord(tick, eid, "spread", prior, posterior))

    def step_noisy_sensors(
        self,
        true_blocked_edges: set[str],
        true_smoke_edges: set[str],
        rng: np.random.Generator,
        tick: int,
    ) -> dict[str, bool]:
        """Generate noisy sensor observations for all edges and update Bayesian posteriors."""
        alarms: dict[str, bool] = {}
        for eid in self.campus.edges_by_id:
            if eid in self.confirmed_blocked:
                alarms[eid] = True
                continue
            is_hazardous = (eid in true_blocked_edges) or (eid in true_smoke_edges)
            if eid in true_blocked_edges:
                p_alarm = self.tpr
            elif eid in true_smoke_edges:
                # Smoke triggers alarm at a slightly lower rate than full fire blockage
                p_alarm = max(0.55, self.tpr * 0.85)
            else:
                p_alarm = self.fpr
            alarm = bool(rng.random() < p_alarm)
            alarms[eid] = alarm
            # Update beliefs on all alarms, and softly on clear readings for non-hazardous edges
            if alarm or is_hazardous or self.beliefs[eid] > 0.15:
                self.update_from_sensor(eid, alarm, tick=tick)
        return alarms
