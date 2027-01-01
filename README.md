# A03 — Multi-Agent Campus Emergency Routing Simulator

**Live demo:** [a03-evacuation.streamlit.app](https://a03-evacuation.streamlit.app) (runs in the browser, nothing to install)

**Demo Video:** [A03 demo video with narration](https://drive.google.com/file/d/1KNQQp1zEFdPn7_YuI3H8w5fNsNM8UBAq/view?usp=drivesdk)

| | |
|---|---|
| **University** | University of Management and Technology (UMT), Lahore — School of Artificial Intelligence |
| **Course** | Artificial Intelligence — Complex Computing Problem (CCP) |
| **Instructor** | Maryam Afzal |
| **Project** | Tier A — A03: Multi-Agent Campus Emergency Routing Simulator |

**Team**

| Name | Student ID |
|---|---|
| Malik Umar Awan | F2024376083 |
| Khizar Rehman | F2024376070 |
| Muhammad Abdullah | F2024376099 |

A **100% offline, zero-API-key** multi-agent campus emergency evacuation simulator that plans and dynamically adapts evacuation routes under **changing & spreading fire/smoke blockages**, **corridor & exit capacity limits**, **heterogeneous evacuee accessibility constraints**, and **uncertain travel times / noisy hazard sensors**. Includes a **Rich Click CLI**, an **interactive 5-tab Streamlit + Plotly Web UI** (with Play/Pause animation, Planner Race, Route Explainer, Scenario Editor, and one-click report exports), **Windows one-click launchers**, and **Streamlit Community Cloud** deployment support.

---

## 1. Key Features

### Core AI & Simulation
- **6 Course AI Topics Integrated (5 Core Classical + 1 Optional Local LLM Component):**
  1. **Agents & Environments / PEAS** (`agents.py`) — heterogeneous agents (`standard`, `mobility_impaired`, `slow_walker`, `fire_warden` with 2-hop hazard sweep).
  2. **Uninformed & Informed Search** (`search.py`) — BFS, UCS, Greedy, and admissible/consistent A* with dynamic risk & congestion penalties.
  3. **Constraint Satisfaction (CSP)** (`csp.py`, `csp_ortools.py`) — custom Backtracking + MRV + LCV + Forward Checking + AC-3 solver benchmarked against Google OR-Tools CP-SAT.
  4. **Probabilistic Reasoning & MDPs** (`belief.py`, `mdp.py`) — symmetric Bayesian belief updates over noisy sensors + Finite MDP Value Iteration.
  5. **Logic & Knowledge Representation** (`rules.py`) — forward-chaining Horn-clause safety rules (no elevators during fire, mobility-impaired avoid stairs, closed-exit detection) with human-readable **"Explain This Route"** justifications.
  6. **Language Models as Components (Optional, Offline)** (`narrator.py`) — optional local Ollama narrator turning rule traces into plain-English briefings with automatic deterministic template fallback when Ollama is absent.
- **Probabilistic Time-Evolving Fire & Smoke Spread** (`hazard.py`) — smoke drifts to adjacent corridors and escalates into fire blockages live while agents replan.
- **5 Comparable Planners & 5 Validated Scenarios** (including 3 edge cases: blocked east wing, collapsed corridor with trapped agents, over-capacity nearest exit).

### Interactive Interfaces & Tooling
- **5-Tab Streamlit + Plotly Web UI (`streamlit_app.py` / `ui/app.py`):**
  1. **🗺️ Animated Map & Rules:** Native Plotly Play/Pause animation + frame scrubber, Danger & Congestion Heatmaps, Plain-English Briefing, and "Explain This Route" inspector.
  2. **🏁 Side-by-Side Planner Race:** Run `shortest_path_baseline` vs `hybrid_full` (or any pair) on the exact same seed & fire spread with synchronized playback and live metric deltas.
  3. **📊 Benchmark & Export:** Live 5-planner comparison charts + one-click **HTML, Markdown, CSV, and JSON** report downloads.
  4. **🧠 AI Inspector:** Live BFS/UCS/Greedy/A* table, Custom CSP vs OR-Tools CP-SAT comparison, MDP Bellman convergence curve, Bayesian posteriors, and SimPy continuous-time queue check.
  5. **🛠️ Scenario Editor:** Upload or edit scenario JSON, adjust exit capacities, add heterogeneous agent groups, validate Pydantic/A* admissibility live, apply directly to the simulator, or download JSON.
  - Plus **🎬 One-Click Viva Demo Mode Presets** in the sidebar!
- **Rich Click CLI (`a03-evac`):** `validate`, `run`, `explain`, `report`, `evaluate`, `search-compare`, `csp-compare`, `simpy-run`.

---

## 2. System Architecture

```mermaid
flowchart LR
    A[Scenario JSON<br/>data/scenarios/*.json<br/>or In-App Editor] --> B[Pydantic Validator<br/>models.py]
    B --> C[NetworkX CampusGraph<br/>campus.py]
    C --> H1[Dynamic Fire/Smoke Spread<br/>hazard.py]
    C --> D[Bayesian Belief Tracker<br/>belief.py]
    D --> R[Forward-Chaining Rules<br/>rules.py]
    C --> E[CSP Exit Allocation<br/>csp.py & csp_ortools.py]
    R --> F[Dynamic A* & MDP Policy<br/>search.py & mdp.py]
    E --> F
    F --> G[Multi-Agent Simulator<br/>simulator.py]
    H1 --> G
    C --> H[SimPy Queue Engine<br/>simpy_engine.py]
    G --> N[Briefing Narrator<br/>narrator.py]
    G --> REP[HTML/MD/CSV/JSON Reports<br/>reporting.py]
    G --> J[Rich CLI<br/>cli.py]
    G --> K[Streamlit + Plotly UI<br/>streamlit_app.py]
```

See [FLOW.md](FLOW.md) for the complete tick-by-tick sequence diagram.

---

## 3. Course-Topic Alignment

| Course Topic | Role in System | Implementation Location | Verification Evidence |
|---|---|---|---|
| **1. Agents & Environments / PEAS** | Heterogeneous multi-agent evacuees (standard, mobility-impaired, slow walker, 2-hop fire warden) with explicit PEAS spec. | `src/a03_evacuation/agents.py` | `tests/test_rules_spread_and_reports.py`, `tests/test_simulator_and_simpy.py` |
| **2. Uninformed & Informed Search** | BFS, UCS, Greedy, and admissible/consistent A* (`Euclidean / max_speed`) + dynamic risk/congestion edge cost. | `src/a03_evacuation/search.py` | `tests/test_search.py` (optimality vs UCS & NetworkX Dijkstra; -27.8% nodes vs UCS) |
| **3. Constraint Satisfaction (CSP)** | Capacity-aware exit & departure-slot assignment via Backtracking + MRV + LCV + Forward Checking + AC-3, compared with OR-Tools CP-SAT. | `src/a03_evacuation/csp.py`, `csp_ortools.py` | `tests/test_csp.py` (0 capacity violations on `edge_over_capacity`) |
| **4. Probabilistic Reasoning & MDPs** | Symmetric Bayesian edge-belief tracker over noisy sensors + Finite MDP Value Iteration policy. | `src/a03_evacuation/belief.py`, `mdp.py` | `tests/test_belief_and_mdp.py` (exact Bayes math; MDP converges in 11 iters, 0.52ms) |
| **5. Logic & Knowledge Representation** | Forward-chaining Horn-clause safety rules (no elevators in fire, wheelchair no stairs, closed exits, warden 2-hop sweep) + route explanations. | `src/a03_evacuation/rules.py` | `tests/test_rules_spread_and_reports.py` (100% accessibility compliance) |
| **6. Language Models as Components (Optional)** | Local offline Ollama narrator converting verified metrics & rules into plain-English briefings with automatic deterministic fallback. | `src/a03_evacuation/narrator.py` | `tests/test_rules_spread_and_reports.py` (passes 100% offline without Ollama) |

---

## 4. Independent Exploration Tools & Limitations

| Tool | Use in Project | Documented Limitations |
|---|---|---|
| **NetworkX** | Campus graph, active subgraph filtering, reachability, Dijkstra check, betweenness bottlenecks. | Pure-Python overhead on huge graphs; no native time-varying capacity queues. |
| **SimPy 4.1.2** | Continuous-time discrete-event corridor/exit `Resource` queue simulator. | Evaluates precomputed paths without mid-corridor dynamic belief replanning. |
| **Google OR-Tools 9.15 (CP-SAT)** | Optimal integer/constraint solver with soft overflow penalties and minimax load balance. | ~11ms fixed startup overhead vs ~0.7ms for custom CSP on small 36-agent instances. |
| **Streamlit 1.69 + Plotly 7.3** | Animated Play/Pause playback, heatmaps, Planner Race, Scenario Editor, report downloads. | Full script rerun per widget interaction (mitigated by <25ms core runs); 2D graph view rather than 3D physics. |

---

## 5. Quick Start (Windows, Linux/macOS & Streamlit Community Cloud)

### Windows 10 / 11 (One-Click — Beginner Guide in [docs/SETUP_WINDOWS.md](docs/SETUP_WINDOWS.md))
1. Install **Python 3.12** from python.org (tick **"Add python.exe to PATH"**).
2. Double-click **`setup_windows.bat`** (one-time wheel download; verified prebuilt Windows wheels for Python 3.11, 3.12, and 3.13).
3. Double-click **`run_tests.bat`** to verify all 26 tests pass.
4. Double-click **`run_app.bat`** to launch the interactive web UI at `http://localhost:8501` (runs 100% offline).

### Linux / macOS
```bash
./setup.sh
.venv/bin/pytest -v
./run_app.sh
```

### Deploy Free on Streamlit Community Cloud
1. Push this repository to GitHub.
2. Go to `https://share.streamlit.io` -> **New app**.
3. Select your repository, branch `main`, and Main file path: **`streamlit_app.py`**.
4. Click **Deploy** (uses `.python-version` = `3.12` and pinned `requirements.txt`, zero secrets required).

### CLI Reference
```bash
a03-evac validate
a03-evac run --scenario umt_main_campus --planner hybrid_full --dynamic-spread --seed 42
a03-evac explain --scenario umt_main_campus --planner hybrid_full --seed 42
a03-evac report --scenario umt_main_campus --format html --output report.html
a03-evac evaluate --all --seeds 5
a03-evac search-compare --scenario umt_main_campus --start AI_LAB --goal EXIT_S
a03-evac csp-compare --scenario edge_over_capacity
a03-evac simpy-run --scenario edge_over_capacity --seed 42
```

---

## 6. Actual Evaluation Results (5-Seed Monte Carlo, Seeds 42–46)

Full tables across all 5 scenarios are in [docs/EVALUATION.md](docs/EVALUATION.md).

- **`edge_east_wing_blocked`:** `hybrid_full` cuts makespan **249.0s → 131.0s (-47.4%)**, waits **310.2 → 101.4 (-67.3%)**, capacity violations **14.8 → 5.6 (-62.2%)**, and hazard exposures **155.6 → 0.0 (-100%)**.
- **`edge_over_capacity`:** `hybrid_full` raises evacuation **72.8% → 100.0%**, cuts makespan **400.0s → 210.0s (-47.5%)**, waits **1718.4 → 429.8 (-75.0%)**, and capacity violations **16.2 → 0.0 (-100%)**. SimPy continuous-time queue verification cuts makespan **593.7s → 219.3s (-63.1%)** and avg queue wait **272.8s → 66.8s (-75.5%)**.
- **`umt_main_campus` (Heterogeneous + Elevator Lockout):** `hybrid_full` evacuates **100%** with **0.0 hazard exposures**, **100% accessibility compliance**, and lowest congestion waits (**75.0** vs 84.2 baseline).
- **`edge_disconnected_trapped`:** All 5 planners evacuate **10/10 reachable agents** and cleanly mark **6 isolated Basement Lab agents** as `trapped`.

---

## 7. Team & Contributions

| Member | Student ID | Primary Component Ownership |
|---|---|---|
| **Malik Umar Awan** | `F2024376083` | Architecture, Campus Graph & Scenarios (`models.py`, `campus.py`), Search (`search.py`), CLI (`cli.py`), Animated 5-Tab Streamlit UI & Scenario Editor (`ui/app.py`, `streamlit_app.py`), Windows Setup. |
| **Khizar Rehman** | `F2024376070` | Custom AC-3/Backtracking CSP (`csp.py`), OR-Tools CP-SAT (`csp_ortools.py`), SimPy Queue Engine (`simpy_engine.py`), Report Export (`reporting.py`), Benchmarks (`docs/EVALUATION.md`). |
| **Muhammad Abdullah** | `F2024376099` | Heterogeneous PEAS Agents (`agents.py`), Forward-Chaining Safety Rules (`rules.py`), Probabilistic Fire Spread (`hazard.py`), Bayesian Beliefs (`belief.py`), MDP Value Iteration (`mdp.py`), Offline Narrator (`narrator.py`), Simulator & Tests (`simulator.py`, `tests/`). |

### Malik Umar Awan's Contribution (F2024376083)

- **Campus graph, scenarios and validation:** `models.py`, `campus.py`, and the scenario files in `data/scenarios/`, including the new **`library_night_drill`** scenario (two-floor library plus hostel at night, with East Stairwell smoke escalating to a fire blockage, a wheelchair user, a librarian fire warden and slow walkers).
- **Search:** BFS, UCS, Greedy Best-First and A* with an admissible time heuristic (`search.py`).
- **Interfaces:** the `a03-evac` CLI (`cli.py`) and the Streamlit UI (`ui/app.py`, `streamlit_app.py`): animated playback, heatmaps, Planner Race, Scenario Editor and Demo Mode.
- **Map legend:** `docs/MAP_LEGEND.md` documents every colour and symbol on the map.
- **Setup:** the Windows and Linux one-click scripts and `docs/SETUP_WINDOWS.md`.

Try the new scenario: `a03-evac run --scenario library_night_drill --planner hybrid_full --seed 42`

See [CONTRIBUTING.md](CONTRIBUTING.md) for the GitHub contribution workflow.
