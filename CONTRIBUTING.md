# CONTRIBUTING.md — Team Roles, Ownership & GitHub Workflow

## Team Members (Section A7/A8/A9 — Exactly 3 Students)

| Name | Student ID | Role & Primary Ownership |
|---|---|---|
| **Malik Umar Awan** | `F2024376083` | **System Architect, Search & Interface Lead** |
| **Khizar Rehman** | `F2024376070` | **CSP, OR-Tools & SimPy Queueing Lead** |
| **Muhammad Abdullah** | `F2024376099` | **Probabilistic Reasoning, MDP, Simulator & QA Lead** |

---

## Detailed Component Ownership (For Individual Viva Defense)

### 1. Malik Umar Awan (`F2024376083`)
- **Files:** `src/a03_evacuation/models.py`, `src/a03_evacuation/campus.py`, `data/scenarios/*.json`, `src/a03_evacuation/search.py`, `src/a03_evacuation/cli.py`, `src/a03_evacuation/ui/app.py`.
- **Technical Contributions:**
  - Designed the 5 validated campus JSON scenarios (including the 26-node UMT Main Campus and 3 edge-case scenarios) with Pydantic admissibility enforcement.
  - Built the NetworkX `CampusGraph` wrapper (reachability, active subgraph filtering, betweenness centrality bottlenecks).
  - Implemented BFS, UCS, Greedy Best-First, and admissible A* search with dynamic risk/congestion edge cost functions.
  - Built the Rich Click CLI (`a03-evac`) and interactive Streamlit + Plotly web UI with live fire/blockage injection and tick playback.

### 2. Khizar Rehman (`F2024376070`)
- **Files:** `src/a03_evacuation/csp.py`, `src/a03_evacuation/csp_ortools.py`, `src/a03_evacuation/simpy_engine.py`, `tests/test_csp.py`, `docs/EVALUATION.md`.
- **Technical Contributions:**
  - Implemented the custom CSP solver from scratch (Backtracking, MRV with regret tie-breaking, LCV, Forward Checking, AC-3 capacity propagation, and graceful over-capacity relaxation).
  - Integrated Google OR-Tools CP-SAT with boolean assignment variables, soft overflow penalties, and load-balancing objective, benchmarking it directly against the custom solver.
  - Built the SimPy continuous-time discrete-event corridor/exit queue simulator verifying a 75.5% queue-wait reduction on `edge_over_capacity`.

### 3. Muhammad Abdullah (`F2024376099`)
- **Files:** `src/a03_evacuation/agents.py`, `src/a03_evacuation/belief.py`, `src/a03_evacuation/mdp.py`, `src/a03_evacuation/simulator.py`, `src/a03_evacuation/evaluation.py`, `tests/test_belief_and_mdp.py`, `tests/test_simulator_and_simpy.py`.
- **Technical Contributions:**
  - Defined the multi-agent PEAS specification and `EvacueeAgent` perception/movement state model.
  - Implemented the symmetric `BayesianBeliefTracker` (exact Bayes' rule over noisy TPR/FPR sensors, local visual confirmation, and spatial hazard-spread priors).
  - Implemented finite MDP Value Iteration (`solve_campus_mdp`) with stochastic travel-time delays, blockage bounce-back penalties, and cycle-safe policy rollout.
  - Integrated the 5-planner multi-agent discrete-time evacuation engine, Monte Carlo evaluation harness, and acceptance tests.

---

## GitHub Contribution Workflow (Required by CCP Section 06)

> **Important:** The initial local repository commits are authored neutrally as `A03 Team` so authorship is never falsified. Before final submission on GitHub, **each member must push meaningful commits from their own GitHub account** (total >= 20 meaningful commits across the repo):

1. Create a shared GitHub repository and push `main`.
2. Each member clones the repo and configures their real Git identity:
   ```bash
   git config user.name "Your Full Name"
   git config user.email "your-github-email@example.com"
   ```
3. Work on feature branches and open Pull Requests for review:
   - `feat/search-and-ui` (Malik Umar Awan)
   - `feat/csp-and-simpy` (Khizar Rehman)
   - `feat/belief-mdp-and-tests` (Muhammad Abdullah)
4. Run `pytest -v` and `a03-evac validate` before every commit.
