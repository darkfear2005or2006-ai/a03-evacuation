# AGENTS.md — Repository Instructions for AI Coding Agents & Contributors

This file defines the project context, architecture, coding standards, offline constraints, and verification commands for any AI coding agent (e.g., Grok Bot, Cursor, Claude Code) or human developer working in this repository.

## 1. Project Context
- **Project:** A03 — Multi-Agent Campus Emergency Routing Simulator (UMT School of AI, Intro to AI CCP).
- **Goal:** Plan and adapt multi-agent campus evacuation routes under dynamic blockages, corridor/exit capacity constraints, and stochastic travel times / noisy hazard sensors.
- **Course Boundary:** Core intelligence MUST remain classical AI (PEAS Agents, Search, CSP, Bayesian Inference, MDPs). Do not replace core reasoning with an LLM or API wrapper.

## 2. Hard Constraints
1. **100% Offline, Zero Paid API Keys:** Never introduce cloud API calls, paid keys, or mandatory network downloads at runtime.
2. **Environment Isolation:** Never install packages globally. Always use `.venv` via `uv` or `python3 -m venv`. Never commit `.venv/`, `.env`, or cache directories.
3. **Admissibility Guarantee:** Every scenario JSON must satisfy `base_travel_time >= euclidean_distance / max_speed_mps` so A*'s heuristic remains strictly admissible and consistent. Pydantic enforces this in `models.py`.
4. **Reproducibility:** All stochastic behavior (travel-time noise, noisy sensors, SimPy durations) must flow through seeded `numpy.random.Generator` instances.
5. **Truthful Metrics:** Never fabricate or hardcode benchmark results in documentation. Always run `a03-evac evaluate` and report observed outputs.

## 3. Repository Structure
```text
src/a03_evacuation/
  models.py        # Pydantic schemas & graph-integrity / admissibility validators
  campus.py        # NetworkX CampusGraph wrapper, reachability, centrality, JSON loader
  agents.py        # PEAS_SPECIFICATION & EvacueeAgent state
  search.py        # BFS, UCS, Greedy, A*, and dynamic risk/congestion cost functions
  csp.py           # Custom Backtracking + MRV + LCV + Forward Checking + AC-3 CSP
  csp_ortools.py   # Explore tool: Google OR-Tools CP-SAT solver & comparison
  belief.py        # BayesianBeliefTracker (Bayes' rule + direct obs + hazard spread)
  mdp.py           # Finite MDP Value Iteration & optimal stochastic policy rollout
  simulator.py     # Multi-agent discrete-time evacuation engine (5 planners)
  simpy_engine.py  # Explore tool: SimPy continuous-time corridor queue engine
  evaluation.py    # Multi-seed Monte Carlo evaluation harness
  cli.py           # Rich Click CLI entry point (a03-evac)
  ui/app.py        # Interactive Streamlit + Plotly web UI
data/scenarios/    # 5 validated campus JSON scenarios (incl. 3 edge cases)
tests/             # 20 pytest unit, acceptance, CLI, and Streamlit AppTest checks
docs/              # SPEC.md, EVALUATION.md, VIVA_PREP.md
```

## 4. Coding & Testing Conventions
- Python 3.11+ with `from __future__ import annotations` and full type hints.
- Keep AI algorithms pure and decoupled from CLI/UI code (no `streamlit` or `rich` imports inside core modules).
- Any change to an algorithm or scenario must pass:
  ```bash
  .venv/bin/pytest -v
  .venv/bin/a03-evac validate
  .venv/bin/a03-evac evaluate --all --seeds 5
  ```
- For UI changes, verify with `tests/test_cli_and_ui.py` (Streamlit `AppTest`) and confirm zero deprecation warnings.

## 5. Git Commit Standards (Team Note)
- Local repository commits created during initial scaffolding use a neutral author (`A03 Team`).
- Before final GitHub submission, each of the 3 team members (Malik Umar Awan, Khizar Rehman, Muhammad Abdullah) must make meaningful incremental commits from their own GitHub accounts on feature branches / pull requests for their owned modules (targeting >= 20 total meaningful commits per Section 06 of the CCP brief). Never fake another member's git authorship.
