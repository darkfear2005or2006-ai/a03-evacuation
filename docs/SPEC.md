# SPEC.md — Formal Project Specification (Plan Stage)

## 1. Problem Definition
Design and implement an offline **Multi-Agent Campus Emergency Routing Simulator (Project A03)** that computes and dynamically adapts safe, capacity-aware evacuation routes for multiple evacuees across a simulated university campus graph under:
1. **Changing corridor & exit blockages** (fire, smoke, structural collapse occurring mid-evacuation).
2. **Corridor & exit capacity limits** (finite simultaneous traversal capacity per edge and safe throughput per exit).
3. **Uncertain travel times & noisy hazard sensors** (stochastic corridor traversal durations and imperfect alarm sensors with false positives and missed detections).

## 2. Inputs & Outputs

### Inputs
- **Scenario JSON (`data/scenarios/*.json`):** Validated via `ScenarioSpec` (`models.py`):
  - `nodes`: `id`, `label`, `x`, `y` (meters), `floor`, `node_type` (`room | corridor | stairs | courtyard | exit`), `exit_capacity`.
  - `edges`: `id`, `u`, `v`, `distance`, `base_travel_time`, `capacity`, `hazard_risk`, `kind`.
  - `agent_groups`: `group_name`, `start_node`, `count`, `speed_factor`.
  - `hazard_events`: `tick`, `edge_id`, `event_type` (`blockage | hazard_smoke | clear`), `severity`, `description`.
  - `config`: `tick_seconds`, `max_ticks`, `max_speed_mps`, `travel_time_noise_std`, `belief_block_threshold`, `sensor` (`true_positive_rate`, `false_positive_rate`, `spread_prior_bump`).
- **Runtime Parameters (CLI / Streamlit):** `planner`, `seed`, `manual_blocked_edges`, `capacity_multiplier`, `travel_time_noise_std`, `sensor_tpr`, `sensor_fpr`.

### Outputs
- **`EvaluationMetrics`:** `evacuation_rate_pct`, `completion_time_sec`, `avg_travel_time_sec`, `max_travel_time_sec`, `congestion_wait_events`, `capacity_violations`, `hazard_exposures`, `blocked_encounters`, `replans`, `replan_success_rate_pct`, `nodes_expanded`, `planner_runtime_ms`.
- **`list[TickSnapshot]`:** Per-tick agent positions, statuses, edge loads, active hazards, and Bayesian edge beliefs for interactive Plotly playback.
- **Algorithm Comparisons:** Search comparison (BFS/UCS/Greedy/A*), CSP comparison (Custom AC-3/Backtracking vs OR-Tools CP-SAT), MDP Bellman convergence, and SimPy continuous-time queue metrics.

## 3. Hard Constraints
- **Offline-Only:** 100% offline execution with zero paid API keys.
- **Admissibility Invariant:** For every edge `e=(u,v)`, `base_travel_time >= euclidean(u, v) / max_speed_mps`.
- **Deterministic Reproducibility:** Same scenario + planner + seed produces identical simulation metrics.
- **Graceful Edge-Case Handling:** Disconnected/trapped agents and over-capacity crowds never crash the simulator or solvers.

## 4. Acceptance Criteria & Test Mapping

| ID | Acceptance Criterion | Automated Verification |
|---|---|---|
| **AC-1** | All built-in scenarios pass Pydantic schema & admissibility validation; invalid/inadmissible inputs are rejected. | `tests/test_models_and_scenarios.py` |
| **AC-2** | A* heuristic is admissible & consistent on every edge; A* matches UCS and NetworkX Dijkstra optimal costs with <= UCS node expansions. | `tests/test_search.py` |
| **AC-3** | Both Custom AC-3/Backtracking CSP and OR-Tools CP-SAT achieve 0 exit capacity violations on `edge_over_capacity` and relax gracefully when over-constrained. | `tests/test_csp.py` |
| **AC-4** | Bayesian belief updates match exact Bayes' rule; MDP Value Iteration converges (`delta < 1e-4`) and avoids high-risk corridors. | `tests/test_belief_and_mdp.py` |
| **AC-5** | On `edge_over_capacity`, `csp_astar` and `hybrid_full` achieve 100% evacuation, 0 capacity violations, >30% lower makespan, and >60% fewer waits than `shortest_path_baseline`. | `tests/test_simulator_and_simpy.py::test_acceptance_over_capacity_csp_beats_baseline` |
| **AC-6** | On `edge_east_wing_blocked`, `hybrid_full` achieves 100% evacuation with >30% lower makespan and >85% fewer hazard exposures than `shortest_path_baseline`. | `tests/test_simulator_and_simpy.py::test_acceptance_east_wing_blocked_replanning_and_hazard_reduction` |
| **AC-7** | On `edge_disconnected_trapped`, all 5 planners evacuate 10/10 reachable agents and cleanly mark 6 isolated agents as `trapped`. | `tests/test_simulator_and_simpy.py::test_acceptance_disconnected_trapped_graceful_handling` |
| **AC-8** | SimPy continuous-time `csp_balanced` reduces makespan by >50% and average queue wait by >60% vs `baseline` on `edge_over_capacity`. | `tests/test_simulator_and_simpy.py::test_simpy_csp_balanced_reduces_queue_wait_vs_baseline` |
| **AC-9** | All 6 CLI subcommands exit 0 and Streamlit UI loads & handles live blockage injection with 0 exceptions. | `tests/test_cli_and_ui.py` |
