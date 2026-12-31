# DECISIONS.md — Architectural & Technical Decisions (ADRs)

This document records the major engineering decisions made during the design and implementation of Project A03, the alternatives considered, and the trade-offs accepted.

---

## ADR-01: Classical Multi-Paradigm AI Core (4 Course Topics)
- **Decision:** Combine four distinct course topics — **Agents/PEAS**, **Informed/Uninformed Search (A*)**, **CSP (Backtracking + MRV + LCV + FC + AC-3)**, and **Probabilistic Reasoning (Bayesian Belief Updates) + MDPs (Value Iteration)** — rather than relying on a single algorithm or an ML/LLM model.
- **Alternatives Considered:** (a) Pure A* variants only (rejected: the brief explicitly states multiple variants of one search technique do not count as three topics); (b) Reinforcement Learning / Q-learning (rejected: requires training episodes, less interpretable in a live viva, and slower to adapt to sudden novel blockages than online Bayesian + CSP + A*/MDP).
- **Trade-off:** Higher integration complexity across modules, mitigated by clean interfaces (`CampusGraph`, `EdgeCostFn`, `CSPAllocationResult`, `MDPResult`).

## ADR-02: Custom AC-3/Backtracking CSP + OR-Tools CP-SAT Comparison
- **Decision:** Implement our own CSP solver from scratch (`csp.py`) with MRV, LCV, Forward Checking, and AC-3 capacity propagation, AND integrate **Google OR-Tools CP-SAT** (`csp_ortools.py`) as an independent exploration tool.
- **Why:** Building the custom solver proves mastery of course CSP mechanics (and allows step-by-step explanation in the viva), while OR-Tools CP-SAT provides an industrial-grade integer optimization benchmark with soft overflow variables and minimax exit load balancing.
- **Trade-off:** OR-Tools adds a heavier binary wheel dependency and ~11ms fixed startup overhead on small graphs, whereas our custom CSP solves 36-agent `edge_over_capacity` in ~0.7ms. On larger or tighter instances, CP-SAT guarantees global optimality.

## ADR-03: Dual Simulation Engines — Custom Discrete-Time + SimPy Continuous-Time
- **Decision:** Build a custom tick-based multi-agent simulator (`simulator.py`) for live dynamic replanning, sensor belief updates, and step-by-step UI playback, alongside a **SimPy** discrete-event engine (`simpy_engine.py`) modeling corridors as `simpy.Resource` queues.
- **Alternatives Considered:** Pure SimPy for everything (rejected because mid-corridor dynamic belief updates and synchronized tick-by-tick visual snapshots are cleaner in a discrete-time loop).
- **Trade-off:** SimPy evaluates fixed planned routes in continuous time without mid-route replanning, making it an ideal independent verification of corridor queuing gains (-75.5% avg queue wait on `edge_over_capacity`) rather than a replacement for the dynamic engine.

## ADR-04: Symmetric Bayesian Belief Updates over Noisy Sensors
- **Decision:** Update `P(blocked_e | Z_t)` on **every** sensor tick using exact Bayes' rule for both positive alarms (`Z=1`) and clear readings (`Z=0`), combined with direct local visual confirmation and spatial hazard-spread prior drift.
- **Bug Caught During Verification:** An initial version only applied clear-reading updates when `P(blocked) > 0.15`, which caused occasional false-positive drift and high makespan variance (`323±91s` on `science_complex_rush`). Switching to symmetric Bayes updates on every tick cut `hybrid_full` makespan on `edge_east_wing_blocked` from `167±28s` down to `131±4.9s` and on `edge_over_capacity` from `221s` to `210s` with `0.0` capacity violations.
- **Trade-off:** Under very high false-positive rates, a single transient alarm can still briefly raise risk penalty on a clean edge (observed as a minor ~8s makespan trade-off on `umt_main_campus`).

## ADR-05: Strict Admissibility Enforcement in Scenario Schema
- **Decision:** Enforce `edge.base_travel_time >= euclidean(u, v) / max_speed_mps` inside Pydantic's `ScenarioSpec` validator (`models.py`).
- **Why:** Guarantees mathematically that A*'s Euclidean/max_speed heuristic `h(n)` is both admissible and consistent on every valid scenario, preventing silent suboptimality bugs.

## ADR-06: CLI + Interactive Streamlit/Plotly UI, 100% Offline
- **Decision:** Provide both a scriptable **Rich Click CLI** (for reproducible multi-seed benchmarking and grading) and an **interactive Streamlit + Plotly Web UI** (for live viva demos with real-time fire/blockage injection and algorithm inspection), with zero external API keys or internet requirements.
- **Trade-off:** Streamlit reruns the Python script on widget interaction; because our simulations run in 1–25ms, live interaction remains instantaneous offline.
