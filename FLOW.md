# FLOW.md — System Workflow & Data Flow

```mermaid
flowchart TD
    IN[1. Input: data/scenarios/*.json or In-App Scenario Editor] --> VAL[2. Pydantic Validation<br/>models.py: refs, capacities, A* admissibility]
    VAL --> GRAPH[3. NetworkX CampusGraph<br/>campus.py: topology, reachability, bottlenecks]
    GRAPH --> INIT[4. Spawn Heterogeneous Agents<br/>standard | mobility_impaired | slow_walker | fire_warden]
    INIT --> LOOP{5. Tick Loop t = 1..max_ticks}
    LOOP --> EV[5a. Scheduled Hazard Events + DynamicHazardModel Fire/Smoke Spread]
    EV --> BEL[5b. Symmetric BayesianBeliefTracker<br/>Noisy TPR/FPR sensors + spatial spread]
    BEL --> MOVE1[5c. Advance In-Transit Agents + 1-Hop / 2-Hop Warden Perception]
    MOVE1 --> RULE[5d. SafetyRuleEngine Forward Chaining<br/>R1 Elevator Lockout, R2 No Stairs, R3 High Belief, R4 Closed Exit]
    RULE --> CSP[5e. Event-Driven CSP Reallocation<br/>Custom AC-3/Backtracking or OR-Tools CP-SAT]
    CSP --> ROUTE[5f. Dynamic A* / MDP Value Iteration + RouteExplanation]
    ROUTE --> CAP[5g. Corridor Capacity Check + Heatmap Accumulation]
    CAP --> SNAP[5h. Record TickSnapshot for Plotly Animation]
    SNAP --> DONE{All evacuated or trapped?}
    DONE -- No --> LOOP
    DONE -- Yes --> OUT[6. Metrics, Offline Briefing Narrator, HTML/MD/CSV/JSON Reports, CLI & 5-Tab Streamlit UI]
```

## Key Data Contracts
- `ScenarioSpec` -> `CampusGraph` -> `EvacuationSimulator` -> `SimulationRunResult`
- `SimulationRunResult` carries: `EvaluationMetrics`, `list[TickSnapshot]`, `dict[agent_id, RouteExplanation]`, `edge_danger_heatmap`, `edge_congestion_heatmap`, `final_beliefs`, and `last_mdp_result`.
- `narrator.generate_briefing()` consumes `SimulationRunResult` (and optional baseline run) and produces a grounded `BriefingResult` via local Ollama or deterministic classical template.
- `reporting.py` serializes `SimulationRunResult` + comparison metrics into downloadable HTML, Markdown, CSV, and JSON files.
