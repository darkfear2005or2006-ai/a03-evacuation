# FLOW.md — System Workflow & Data Flow

This document traces how data moves through the A03 Multi-Agent Campus Emergency Routing Simulator from raw scenario JSON input through AI reasoning modules to CLI tables and the interactive Streamlit dashboard.

---

## 1. End-to-End Data Flow

```mermaid
flowchart TD
    IN[1. Input: data/scenarios/*.json + User/CLI Parameters] --> VAL[2. Validation: Pydantic ScenarioSpec<br/>Checks node/edge refs, exit capacities, A* admissibility]
    VAL --> GRAPH[3. Graph Build: NetworkX CampusGraph<br/>Nodes, weighted edges, reachability, betweenness bottlenecks]
    GRAPH --> INIT[4. Initialization: Spawn EvacueeAgents<br/>Apply tick-0 events & initial sensor sweep]
    INIT --> LOOP{5. Simulation Tick Loop<br/>t = 1 .. max_ticks}

    LOOP --> EV[5a. Apply Scheduled & Live Manual Blockage/Smoke Events]
    EV --> BEL[5b. BayesianBeliefTracker<br/>Noisy sensor readings -> Bayes' rule posterior P_blocked<br/>+ spatial hazard spread]
    BEL --> MOVE1[5c. Advance In-Transit Agents<br/>Stochastic travel time, smoke slowdown, blockage bounce-back]
    MOVE1 --> PERC[5d. Local Agent Perception<br/>Direct visual confirmation of adjacent blocked corridors]
    PERC --> CSP[5e. CSP Reallocation on New Blockages<br/>Custom AC-3/Backtracking or OR-Tools CP-SAT -> exit & slot]
    CSP --> ROUTE[5f. Route Planning / Dynamic Replanning<br/>A* dynamic risk+congestion cost OR MDP Value Iteration policy]
    ROUTE --> CAP[5g. Corridor Capacity Enforcement<br/>Enter corridor if load < capacity; else wait_event++]
    CAP --> SNAP[5h. Record TickSnapshot<br/>Positions, statuses, beliefs, loads, event log]
    SNAP --> DONE{All agents evacuated<br/>or trapped?}
    DONE -- No --> LOOP
    DONE -- Yes --> MET[6. Metrics Aggregation<br/>EvaluationMetrics & Multi-Seed Monte Carlo]
    MET --> OUT1[7a. Rich CLI Tables & JSON Export]
    MET --> OUT2[7b. Streamlit + Plotly Interactive Map, Charts & AI Inspector]
```

---

## 2. Tick-by-Tick Component Interaction (Sequence Diagram)

```mermaid
sequenceDiagram
    participant UI as CLI / Streamlit UI
    participant Sim as EvacuationSimulator
    participant Belief as BayesianBeliefTracker
    participant CSP as CSP Solver (AC-3 / CP-SAT)
    participant Plan as Search (A*) / MDP
    participant Graph as CampusGraph (NetworkX)

    UI->>Sim: run(scenario, planner, seed, manual_blocks)
    Sim->>Graph: build graph & check reachability
    Sim->>Belief: initialize edge priors from hazard_risk
    Sim->>CSP: initial capacity-aware exit & departure-slot allocation
    CSP->>Plan: A* cost matrix (agent -> each exit)
    CSP-->>Sim: assignments & departure_slots

    loop Each Tick t = 1..max_ticks
        Sim->>Sim: apply scheduled hazard_events
        Sim->>Belief: step_noisy_sensors(true_blocked, true_smoke, rng)
        Belief-->>Sim: updated posterior edge_beliefs
        Sim->>Sim: advance in-transit agents & local visual perception
        alt New blockage discovered (CSP planners)
            Sim->>CSP: reallocate active agents to open exits
            CSP-->>Sim: updated exit assignments
        end
        loop Each active agent at a node
            alt Path blocked, high belief risk, or corridor full
                Sim->>Plan: replan path (A* dynamic cost or MDP Value Iteration)
                Plan->>Graph: query neighbors, edge weights, heuristic
                Plan-->>Sim: new path & nodes_expanded
            end
            Sim->>Sim: check corridor capacity -> enter edge or increment wait_events
        end
        Sim->>Sim: append TickSnapshot(t)
    end

    Sim-->>UI: SimulationRunResult(metrics, snapshots, exit_arrivals, final_beliefs)
```

---

## 3. Data Contracts Between Layers

| Stage | Input Type | Output Type | File |
|---|---|---|---|
| **Scenario Load** | JSON file path / scenario name | Validated `ScenarioSpec` | `models.py`, `campus.py` |
| **Belief Update** | `true_blocked`, `true_smoke`, `rng` | `dict[edge_id, float]` posteriors + `BeliefUpdateRecord` log | `belief.py` |
| **CSP Allocation** | `agent_positions`, `blocked_edges`, `cost_fn` | `CSPAllocationResult` (`assignments`, `departure_slots`, `exit_loads`, `violations`) | `csp.py`, `csp_ortools.py` |
| **Search / MDP** | `start`, `goals`, `edge_beliefs`, `edge_loads` | `SearchResult` or `MDPResult` (`values`, `policy`, `delta_history`) | `search.py`, `mdp.py` |
| **Simulation** | `ScenarioSpec`, `planner`, `seed`, live overrides | `SimulationRunResult` (`EvaluationMetrics`, `list[TickSnapshot]`) | `simulator.py` |
| **SimPy Verification** | `CampusGraph`, `strategy`, `seed` | `SimPyResult` (continuous-time makespan & queue waits) | `simpy_engine.py` |
