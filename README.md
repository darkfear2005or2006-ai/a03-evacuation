# A03 — Multi-Agent Campus Emergency Routing Simulator

> **University of Management and Technology (UMT) — School of Artificial Intelligence**
> **Course:** Introduction to Artificial Intelligence (5th Semester) | **Complex Computing Problem (CCP)**
> **Instructor:** Maryam Afzal | **Project Choice:** Tier A — A03

A **100% offline, zero-API-key** multi-agent campus emergency evacuation simulator that plans and dynamically adapts evacuation routes under **changing corridor blockages**, **corridor & exit capacity limits**, and **uncertain travel times / noisy hazard sensors**. Includes both a **Rich Click CLI** and an **interactive Streamlit + Plotly Web UI** designed for live demonstration and viva defense.

---

## 1. Problem Statement & Key Features

During a campus emergency (fire, chemical spill, structural collapse), naive shortest-path routing fails in three critical ways:
1. **Exit & Corridor Congestion:** Everyone rushes to the geometrically closest exit, causing severe bottlenecks and exit-capacity violations.
2. **Dynamic Blockages:** Corridors and exit gates can close mid-evacuation, trapping or delaying evacuees who do not replan.
3. **Uncertainty & Noisy Sensors:** Travel times fluctuate under panic/smoke, and fire/smoke sensors produce both false alarms and missed detections.

### What This System Does
- **4 Distinct Course AI Topics Integrated:** Agents/PEAS, Informed & Uninformed Search (BFS/UCS/Greedy/A*), Constraint Satisfaction (Custom Backtracking + MRV + LCV + Forward Checking + AC-3), and Probabilistic Reasoning (Bayesian Belief Updates) + MDPs (Value Iteration).
- **4 Offline Exploration Tools Beyond Class:** **NetworkX**, **SimPy**, **Google OR-Tools (CP-SAT)**, and **Streamlit + Plotly** — each with documented use and limitations.
- **5 Comparable Planners:** `shortest_path_baseline` vs `astar_dynamic`, `csp_astar`, `bayesian_mdp`, and `hybrid_full`.
- **5 Validated Campus Scenarios (including 3 Edge Cases):** UMT Main Campus (26 nodes, 35 edges, 48 agents), Science Complex Rush (56 agents, narrow stairs), All East Wing Approaches Blocked, Collapsed Corridor / Trapped Agents, and Over-Capacity Nearest Exit.
- **Interactive Live Viva UI:** Inject live corridor blockages/fires, tune capacity/uncertainty/sensor-noise sliders, scrub tick-by-tick agent movement on a Plotly campus map, compare all 5 planners live, and inspect Search/CSP/Bayesian/MDP/SimPy internals.

---

## 2. System Architecture

```mermaid
flowchart LR
    A[Scenario JSON<br/>data/scenarios/*.json] --> B[Pydantic Validator<br/>models.py]
    B --> C[NetworkX CampusGraph<br/>campus.py]
    C --> D[Bayesian Belief Tracker<br/>belief.py]
    C --> E[CSP Exit Allocation<br/>csp.py & csp_ortools.py]
    D --> F[Dynamic A* & MDP Policy<br/>search.py & mdp.py]
    E --> F
    F --> G[Multi-Agent Simulator<br/>simulator.py]
    C --> H[SimPy Queue Engine<br/>simpy_engine.py]
    G --> I[Evaluation Harness<br/>evaluation.py]
    G --> J[Rich CLI<br/>cli.py]
    G --> K[Streamlit + Plotly UI<br/>ui/app.py]
    I --> J
    H --> J
    H --> K
```

See [FLOW.md](FLOW.md) for the complete tick-by-tick data flow and sequence diagram.

---

## 3. Course-Topic Alignment (4 Distinct Topics)

| Course Topic | Role in System | Implementation Location | Evidence of Correct Behavior |
|---|---|---|---|
| **1. Agents & Environments / PEAS** | Multi-agent evacuees with explicit PEAS spec, local perception, belief queries, transit/queue state, and replanning actions. | `src/a03_evacuation/agents.py` (`PEAS_SPECIFICATION`, `EvacueeAgent`) | Documented PEAS model; multi-agent invariants verified in `tests/test_simulator_and_simpy.py`. |
| **2. Uninformed & Informed Search** | BFS, UCS (Dijkstra), Greedy Best-First, and A* with strictly admissible & consistent heuristic `h(n) = min_exit(Euclidean / max_speed)` plus dynamic risk/congestion edge costs. | `src/a03_evacuation/search.py` | `tests/test_search.py` proves admissibility & consistency on every edge and exact optimality match vs UCS and NetworkX Dijkstra, with 27.8% fewer expansions than UCS on `AI_LAB -> EXIT_S`. |
| **3. Constraint Satisfaction (CSP)** | Capacity-aware assignment of evacuees to reachable exits + staggered departure slots using Backtracking, MRV, LCV, Forward Checking, and AC-3 propagation. | `src/a03_evacuation/csp.py` (and OR-Tools comparison in `csp_ortools.py`) | `tests/test_csp.py` verifies 0 capacity violations on `edge_over_capacity` (36 agents -> 10/16/10) and graceful relaxation when over-constrained. |
| **4. Probabilistic Reasoning & MDPs** | Bayesian posterior belief updates `P(blocked | obs)` from noisy sensors + spatial hazard spread; Finite MDP Value Iteration computing optimal stochastic routing policy `pi*(s)`. | `src/a03_evacuation/belief.py`, `src/a03_evacuation/mdp.py` | `tests/test_belief_and_mdp.py` verifies exact Bayes' rule math, MDP Bellman convergence in 11 iterations (`delta = 2.45e-05`), and avoidance of risky corridors; 0.0 hazard exposures in `edge_east_wing_blocked`. |

---

## 4. Independent Exploration Tools & Limitations

| Tool | How It Is Used | Documented Limitations |
|---|---|---|
| **NetworkX 3.7** | Campus topology storage, active subgraph filtering, reachability checks, Dijkstra optimality cross-check, and edge betweenness centrality bottleneck detection (`campus.py`). | Pure-Python graph operations do not scale to million-node maps; no built-in time-varying edge capacity queues. |
| **SimPy 4.1.2** | Continuous-time discrete-event simulation modeling every corridor and exit as a finite-capacity `simpy.Resource` with stochastic travel durations (`simpy_engine.py`). | Processes follow precomputed paths without mid-corridor dynamic belief replanning (handled in our custom discrete-time simulator). |
| **Google OR-Tools 9.15 (CP-SAT)** | Industrial integer/constraint solver optimizing exit allocation with soft overflow penalties and load balancing, benchmarked against our custom AC-3/Backtracking CSP (`csp_ortools.py`). | Higher fixed startup overhead (~11ms vs ~0.7ms for custom CSP on small 36-agent instances) and requires integer-scaled costs. |
| **Streamlit 1.69 + Plotly 7.3** | Interactive offline web dashboard for live fire/blockage injection, parameter tuning, tick playback, and algorithm inspection (`ui/app.py`). | Re-executes Python script on widget interaction (mitigated via caching and fast <25ms simulation runs); not intended for high-FPS 3D crowd rendering. |

---

## 5. Installation & Offline Execution

Requires **Python 3.11+** (tested on Python 3.13). Runs **100% offline** once dependencies are installed; **zero paid API keys** required.

### Linux / macOS (using `uv` — recommended)
```bash
cd a03-evacuation
uv venv .venv
source .venv/bin/activate
uv pip install -r requirements.txt
uv pip install -e . --no-deps
```

### Linux / macOS (using standard `python3 -m venv`)
```bash
cd a03-evacuation
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
pip install -e . --no-deps
```

### Windows (PowerShell)
```powershell
cd a03-evacuation
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
pip install -e . --no-deps
```

### Running the CLI
```bash
# Validate all 5 campus scenarios and show NetworkX bottlenecks
a03-evac validate

# Run a single scenario with a specific planner and optional manual blockage
a03-evac run --scenario umt_main_campus --planner hybrid_full --seed 42
a03-evac run --scenario umt_main_campus --planner hybrid_full --block E_E_EXIT --block E_Q_E

# Run 5-seed Monte Carlo evaluation comparing all 5 planners vs baseline
a03-evac evaluate --all --seeds 5

# Compare Search algorithms (BFS, UCS, Greedy, A*)
a03-evac search-compare --scenario umt_main_campus --start AI_LAB --goal EXIT_S

# Compare Custom AC-3 CSP vs OR-Tools CP-SAT
a03-evac csp-compare --scenario edge_over_capacity

# Run SimPy continuous-time corridor queue comparison
a03-evac simpy-run --scenario edge_over_capacity --seed 42
```

### Running the Interactive Streamlit Web UI (Live Viva / Demo)
```bash
streamlit run src/a03_evacuation/ui/app.py
```
Then open `http://localhost:8501` in your browser.

### Running the Test Suite
```bash
pytest -v
```

---

## 6. Actual Evaluation Results (5-Seed Monte Carlo, Seeds 42–46)

All numbers below were produced directly by `a03-evac evaluate --all --seeds 5`. Full tables and analysis are in [docs/EVALUATION.md](docs/EVALUATION.md).

### Key Stress Scenario 1: `edge_east_wing_blocked` (All East Exit Approaches Blocked)
| Planner | Evac % | Makespan (s) | Avg Travel (s) | Congestion Waits | Exit Cap Violations | Hazard Exposures | Replans | Runtime (ms) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `shortest_path_baseline` | 100.0% | 249.0 ± 8.0 | 154.3 | 310.2 | 14.8 | 155.6 | 41.6 | 2.87 |
| `astar_dynamic` | 100.0% | 134.0 ± 6.6 | 98.2 | 108.6 | 9.2 | 38.0 | 77.6 | 3.24 |
| `csp_astar` | 100.0% | **126.0 ± 8.6** | 91.5 | **78.8** | 8.2 | 17.0 | 52.2 | 4.55 |
| `bayesian_mdp` | 100.0% | 133.0 ± 4.0 | 91.5 | 109.8 | 8.0 | **0.0** | 62.2 | 14.16 |
| `hybrid_full` | 100.0% | 131.0 ± 4.9 | **89.6** | 101.4 | **5.6** | **0.0** | 57.4 | 16.80 |

- **Result:** `hybrid_full` reduces makespan by **47.4%**, average travel time by **41.9%**, congestion waits by **67.3%**, capacity violations by **62.2%**, and hazard exposures by **100%** (155.6 → 0.0).

### Key Stress Scenario 2: `edge_over_capacity` (36 Agents Above a Cap-10 Nearest Exit)
| Planner | Evac % | Makespan (s) | Avg Travel (s) | Congestion Waits | Exit Cap Violations | Runtime (ms) |
|---|---:|---:|---:|---:|---:|---:|
| `shortest_path_baseline` | 72.8% | 400.0 ± 0.0 | 213.8 | 1718.4 | 16.2 | 0.18 |
| `csp_astar` | **100.0%** | 235.0 ± 7.1 | 135.8 | 461.8 | **0.0** | 1.33 |
| `hybrid_full` | **100.0%** | **210.0 ± 8.4** | **131.9** | **429.8** | **0.0** | 9.54 |

- **SimPy Continuous-Time Verification (`edge_over_capacity`, seed=42):** `csp_balanced` cuts makespan from **593.7s → 219.3s (-63.1%)** and average queue wait from **272.8s → 66.8s (-75.5%)**.

### Edge Case 3: `edge_disconnected_trapped` (Collapsed Basement Stairwell)
- All 5 planners cleanly evacuate all **10/10 reachable agents (62.5%)** in **83–84s** and gracefully report the **6 isolated Basement Lab agents** as `trapped` with zero crashes.

---

## 7. Team & Contributions

| Member | Student ID | Primary Component Ownership |
|---|---|---|
| **Malik Umar Awan** | `F2024376083` | System Architecture, Campus Graph & Scenario Modeling (`models.py`, `campus.py`, `data/scenarios/`), Informed/Uninformed Search (`search.py`), CLI & Streamlit Web UI (`cli.py`, `ui/app.py`). |
| **Khizar Rehman** | `F2024376070` | Constraint Satisfaction & Optimization (`csp.py`, `csp_ortools.py`), SimPy Discrete-Event Queue Engine (`simpy_engine.py`), Capacity & Congestion Benchmarking. |
| **Muhammad Abdullah** | `F2024376099` | Agents/PEAS (`agents.py`), Bayesian Belief Tracker (`belief.py`), MDP Value Iteration (`mdp.py`), Multi-Agent Simulator & Test Suite (`simulator.py`, `evaluation.py`, `tests/`). |

See [CONTRIBUTING.md](CONTRIBUTING.md) for detailed individual responsibilities and the GitHub workflow for pushing individual member commits (at least 20 meaningful commits across all three accounts as required by Section 06 of the CCP brief).

---

## 8. Repository Documentation Index

- [AGENTS.md](AGENTS.md) — AI coding agent & contributor guidelines, repo layout, offline constraints
- [DECISIONS.md](DECISIONS.md) — Architectural Decision Records (ADRs) & trade-offs
- [FLOW.md](FLOW.md) — End-to-end system workflow & data-flow diagrams
- [AI_USAGE.md](AI_USAGE.md) — Plan / Explore / Build / Verify / Reflect AI-assisted development log
- [CONTRIBUTING.md](CONTRIBUTING.md) — Individual member roles & GitHub commit workflow
- [REFLECTION.md](REFLECTION.md) — Challenges, limitations, lessons learned, and future work
- [docs/SPEC.md](docs/SPEC.md) — Formal problem specification, I/O contracts, and acceptance tests
- [docs/EVALUATION.md](docs/EVALUATION.md) — Full 5-scenario benchmark results & analysis
- [docs/VIVA_PREP.md](docs/VIVA_PREP.md) — Viva defense guide, math cheat sheet, and likely Q&A
