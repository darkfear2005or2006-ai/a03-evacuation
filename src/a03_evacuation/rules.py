"""Course Topic 5: Logic & Knowledge Representation — Forward-Chaining Safety Rule Engine.

Evaluates explicit Horn-clause emergency safety rules against current campus facts
(fire state, agent role, Bayesian beliefs, corridor loads) to derive:
- Forbidden edges for an agent
- Closed exits
- Extended perception hops for Fire Wardens
- Human-readable "Explain this route" justifications showing WHY a route was chosen or rejected
"""

from __future__ import annotations

from dataclasses import dataclass, field

from a03_evacuation.campus import CampusGraph
from a03_evacuation.models import AgentRole


@dataclass
class FiredRule:
    """Record of a single forward-chaining safety rule firing."""

    rule_id: str
    severity: str  # "HARD_CONSTRAINT" | "SAFETY_ADVISORY" | "ROLE_CAPABILITY"
    target_id: str  # edge_id, exit_id, or agent_id
    conclusion: str
    explanation: str


@dataclass
class RuleEvaluationResult:
    """Derived facts from forward-chaining over the campus knowledge base."""

    forbidden_edges: set[str] = field(default_factory=set)
    closed_exits: set[str] = field(default_factory=set)
    advised_avoid_edges: set[str] = field(default_factory=set)
    perception_hops: int = 1
    fired_rules: list[FiredRule] = field(default_factory=list)


@dataclass
class RouteExplanation:
    """Human-readable explanation of why a specific agent's route was selected."""

    agent_id: str
    role: AgentRole
    start_node: str
    assigned_exit: str | None
    chosen_path: list[str]
    fired_rules: list[FiredRule]
    rejected_edges: dict[str, str]
    closed_exits: dict[str, str]
    summary_text: str


class SafetyRuleEngine:
    """Forward-chaining rule-based knowledge system for campus emergency routing."""

    def __init__(self, campus: CampusGraph) -> None:
        self.campus = campus

    def evaluate_for_agent(
        self,
        agent_id: str,
        role: AgentRole,
        known_blocked: set[str],
        active_smoke: set[str],
        edge_beliefs: dict[str, float],
        edge_loads: dict[str, int],
        capacity_multiplier: float = 1.0,
        use_belief_rules: bool = True,
    ) -> RuleEvaluationResult:
        """Run forward chaining over campus facts to derive constraints and explanations."""
        res = RuleEvaluationResult()
        fire_active = bool(known_blocked or active_smoke)
        thresh = self.campus.scenario.config.belief_block_threshold

        # R1: IF fire_active AND edge.kind == 'elevator' THEN forbid(edge)
        if fire_active:
            for e in self.campus.scenario.edges:
                if e.kind == "elevator":
                    res.forbidden_edges.add(e.id)
                    res.fired_rules.append(
                        FiredRule(
                            rule_id="R1_NO_ELEVATOR_IN_FIRE",
                            severity="HARD_CONSTRAINT",
                            target_id=e.id,
                            conclusion=f"FORBID({e.id})",
                            explanation=(
                                f"Elevator '{e.id}' ({e.u} <-> {e.v}) is locked out because an active "
                                "fire/smoke emergency is in progress."
                            ),
                        )
                    )

        # R2: IF role == 'mobility_impaired' AND edge.kind == 'stairs' THEN forbid(edge)
        if role == "mobility_impaired":
            for e in self.campus.scenario.edges:
                if e.kind == "stairs":
                    res.forbidden_edges.add(e.id)
                    res.fired_rules.append(
                        FiredRule(
                            rule_id="R2_MOBILITY_NO_STAIRS",
                            severity="HARD_CONSTRAINT",
                            target_id=e.id,
                            conclusion=f"FORBID({e.id})",
                            explanation=(
                                f"Stairwell '{e.id}' ({e.u} <-> {e.v}) is forbidden for mobility-impaired "
                                f"agent {agent_id}; routing restricted to accessible corridors/walkways."
                            ),
                        )
                    )

        # R3: IF use_belief_rules AND P(blocked_e) >= threshold THEN avoid(edge)
        if use_belief_rules:
            for e in self.campus.scenario.edges:
                p = edge_beliefs.get(e.id, e.hazard_risk)
                if p >= thresh and e.id not in known_blocked:
                    res.advised_avoid_edges.add(e.id)
                    res.fired_rules.append(
                        FiredRule(
                            rule_id="R3_AVOID_HIGH_BELIEF_CORRIDOR",
                            severity="SAFETY_ADVISORY",
                            target_id=e.id,
                            conclusion=f"AVOID({e.id})",
                            explanation=(
                                f"Corridor '{e.id}' ({e.u} <-> {e.v}) flagged unsafe: Bayesian posterior "
                                f"P(blocked) = {p:.2f} >= threshold {thresh:.2f}."
                            ),
                        )
                    )

        # R4: IF all incident edges to exit X are blocked or above belief threshold THEN close(exit X)
        unsafe_edges = known_blocked | res.forbidden_edges | res.advised_avoid_edges
        for eid in self.campus.exit_ids:
            incident = [
                self.campus.get_edge(eid, nb).id for nb in self.campus.neighbors(eid)
            ]
            if incident and all(edge_id in unsafe_edges for edge_id in incident):
                res.closed_exits.add(eid)
                res.fired_rules.append(
                    FiredRule(
                        rule_id="R4_EXIT_CLOSED_BY_HAZARD",
                        severity="HARD_CONSTRAINT",
                        target_id=eid,
                        conclusion=f"CLOSE_EXIT({eid})",
                        explanation=(
                            f"Exit '{eid}' declared closed: all incident approaches "
                            f"({', '.join(incident)}) are blocked, forbidden, or above hazard threshold."
                        ),
                    )
                )

        # R5: IF role == 'fire_warden' THEN perception_hops = 2
        if role == "fire_warden":
            res.perception_hops = 2
            res.fired_rules.append(
                FiredRule(
                    rule_id="R5_WARDEN_EXTENDED_PERCEPTION",
                    severity="ROLE_CAPABILITY",
                    target_id=agent_id,
                    conclusion="PERCEPTION_HOPS(2)",
                    explanation=(
                        f"Fire Warden {agent_id} performs 2-hop corridor hazard sweeps and "
                        "broadcasts confirmed blockages to the shared belief state."
                    ),
                )
            )

        # R6: IF edge_load >= effective_capacity THEN advise congestion diversion
        for e in self.campus.scenario.edges:
            eff_cap = max(1, int(round(e.capacity * capacity_multiplier)))
            load = edge_loads.get(e.id, 0)
            if load >= eff_cap and e.id not in known_blocked:
                res.fired_rules.append(
                    FiredRule(
                        rule_id="R6_CONGESTION_DIVERT",
                        severity="SAFETY_ADVISORY",
                        target_id=e.id,
                        conclusion=f"PENALIZE_CONGESTED({e.id})",
                        explanation=(
                            f"Corridor '{e.id}' is saturated ({load}/{eff_cap} agents); "
                            "dynamic A* applies quadratic congestion penalty to divert traffic."
                        ),
                    )
                )

        return res

    def explain_route(
        self,
        agent_id: str,
        role: AgentRole,
        start_node: str,
        assigned_exit: str | None,
        chosen_path: list[str],
        eval_res: RuleEvaluationResult,
        known_blocked: set[str],
    ) -> RouteExplanation:
        """Build a concise, human-readable explanation of why an agent's route was chosen."""
        rejected_edges: dict[str, str] = {}
        for eid in sorted(known_blocked):
            rejected_edges[eid] = "Confirmed physical fire/debris blockage."
        for fr in eval_res.fired_rules:
            if fr.rule_id in ("R1_NO_ELEVATOR_IN_FIRE", "R2_MOBILITY_NO_STAIRS", "R3_AVOID_HIGH_BELIEF_CORRIDOR"):
                rejected_edges[fr.target_id] = f"[{fr.rule_id}] {fr.explanation}"

        closed_exits = {
            fr.target_id: fr.explanation
            for fr in eval_res.fired_rules
            if fr.rule_id == "R4_EXIT_CLOSED_BY_HAZARD"
        }

        path_str = " -> ".join(chosen_path) if chosen_path else "NO REACHABLE PATH (TRAPPED)"
        rule_ids = sorted({fr.rule_id for fr in eval_res.fired_rules})
        summary = (
            f"Agent {agent_id} (role={role}) starting at {start_node} was routed to "
            f"{assigned_exit or 'no exit'} along [{path_str}]. "
            f"Safety rules active: {', '.join(rule_ids) if rule_ids else 'None'}. "
            f"Rejected {len(rejected_edges)} unsafe/restricted corridor(s) and "
            f"{len(closed_exits)} closed exit(s)."
        )

        return RouteExplanation(
            agent_id=agent_id,
            role=role,
            start_node=start_node,
            assigned_exit=assigned_exit,
            chosen_path=list(chosen_path),
            fired_rules=list(eval_res.fired_rules),
            rejected_edges=rejected_edges,
            closed_exits=closed_exits,
            summary_text=summary,
        )
