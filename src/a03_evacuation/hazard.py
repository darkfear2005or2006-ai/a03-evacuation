"""Probabilistic time-evolving fire & smoke spread model over the campus graph."""

from __future__ import annotations

import numpy as np

from a03_evacuation.campus import CampusGraph


class DynamicHazardModel:
    """Stochastic spatial fire/smoke spread engine driven by a seeded RNG.

    Each tick (when enabled):
    - Smoke-filled edges can escalate into full fire blockages with probability `fire_spread_prob`.
    - Active fire blockages can push smoke into adjacent open corridors with probability `smoke_spread_prob`.
    """

    def __init__(
        self,
        campus: CampusGraph,
        enabled: bool | None = None,
        fire_spread_prob: float | None = None,
        smoke_spread_prob: float | None = None,
    ) -> None:
        self.campus = campus
        cfg = campus.scenario.config
        self.enabled = cfg.enable_dynamic_spread if enabled is None else enabled
        self.fire_spread_prob = (
            cfg.fire_spread_prob if fire_spread_prob is None else fire_spread_prob
        )
        self.smoke_spread_prob = (
            cfg.smoke_spread_prob if smoke_spread_prob is None else smoke_spread_prob
        )

    def _adjacent_edges(self, edge_id: str) -> list[str]:
        e = self.campus.edges_by_id[edge_id]
        adj: set[str] = set()
        for node in (e.u, e.v):
            for nb in self.campus.neighbors(node):
                other = self.campus.get_edge(node, nb).id
                if other != edge_id:
                    adj.add(other)
        return sorted(adj)

    def step(
        self,
        tick: int,
        true_blocked: set[str],
        true_smoke: set[str],
        rng: np.random.Generator,
    ) -> list[str]:
        """Advance probabilistic fire & smoke spread by one tick, mutating hazard sets in place."""
        if not self.enabled or (not true_blocked and not true_smoke):
            return []

        events: list[str] = []
        new_blockages: list[str] = []
        new_smoke: list[str] = []

        # 1. Smoke escalation -> full fire blockage
        for eid in sorted(true_smoke):
            if eid in true_blocked:
                continue
            edge = self.campus.edges_by_id[eid]
            # Higher prior hazard_risk slightly boosts escalation likelihood
            p_esc = min(0.85, self.fire_spread_prob * (1.0 + edge.hazard_risk))
            if rng.random() < p_esc:
                new_blockages.append(eid)

        # 2. Active fire -> smoke spreads to adjacent open corridors
        for eid in sorted(true_blocked):
            for adj_id in self._adjacent_edges(eid):
                if adj_id in true_blocked or adj_id in true_smoke or adj_id in new_smoke:
                    continue
                adj_edge = self.campus.edges_by_id[adj_id]
                # Outdoor walkways resist fire spread better than indoor corridors
                env_factor = 0.45 if adj_edge.kind == "walkway" else 1.0
                if rng.random() < self.smoke_spread_prob * env_factor:
                    new_smoke.append(adj_id)

        for eid in new_blockages:
            true_smoke.discard(eid)
            true_blocked.add(eid)
            events.append(f"Tick {tick}: SPREAD — Smoke escalated to FIRE BLOCKAGE on {eid}")

        for eid in new_smoke:
            true_smoke.add(eid)
            events.append(f"Tick {tick}: SPREAD — Smoke drifted into adjacent corridor {eid}")

        return events
