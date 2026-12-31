# AGENTS.md — Repository Instructions for AI Coding Agents & Contributors

## 1. Project Context
- **Project:** A03 — Multi-Agent Campus Emergency Routing Simulator (UMT School of AI, Intro to AI CCP).
- **Course Boundary:** Core intelligence MUST remain classical AI (PEAS Agents, Search, CSP, Bayesian Beliefs, MDPs, Forward-Chaining Logic/KR Rules). The optional local Ollama narrator (`narrator.py`) is strictly a presentation component with deterministic offline fallback.

## 2. Hard Constraints
1. **100% Offline, Zero Paid API Keys:** Never introduce cloud API calls or paid keys.
2. **Cross-Platform Windows + Linux + Streamlit Cloud:** Always use `pathlib.Path` (no POSIX-only commands or absolute paths). Keep `requirements.txt` pinned with prebuilt Windows wheels for Python 3.11, 3.12, and 3.13, and keep `streamlit_app.py` at repo root.
3. **Environment Isolation:** Never install globally. Use `.venv` via `uv` or `python -m venv`. Never commit `.venv/`, `.env`, or caches.
4. **Admissibility Guarantee:** Every scenario JSON must satisfy `base_travel_time >= euclidean_distance / max_speed_mps`.
5. **Truthful Metrics:** Never fabricate metrics. Run `a03-evac evaluate` and report observed outputs.

## 3. Repository Structure
```text
streamlit_app.py               # Root entry point for Streamlit Community Cloud & local launchers
setup_windows.bat / run_app.bat / run_tests.bat
setup.sh / run_app.sh
src/a03_evacuation/
  models.py        # Pydantic schemas (heterogeneous roles, elevator edges, fire spread config)
  campus.py        # NetworkX CampusGraph wrapper & JSON loader
  agents.py        # PEAS_SPECIFICATION & heterogeneous EvacueeAgent
  search.py        # BFS, UCS, Greedy, A*, dynamic risk/congestion edge cost
  csp.py           # Custom Backtracking + MRV + LCV + Forward Checking + AC-3 CSP
  csp_ortools.py   # Explore tool: Google OR-Tools CP-SAT
  belief.py        # Symmetric BayesianBeliefTracker
  mdp.py           # Finite MDP Value Iteration & policy rollout
  rules.py         # Forward-chaining SafetyRuleEngine & RouteExplanation
  hazard.py        # Probabilistic time-evolving fire & smoke spread model
  narrator.py      # Optional local Ollama narrator w/ classical template fallback
  reporting.py     # HTML, Markdown, CSV, JSON run report exporter
  simulator.py     # 5-planner multi-agent discrete-time evacuation engine
  simpy_engine.py  # Explore tool: SimPy continuous-time corridor queue engine
  evaluation.py    # Multi-seed Monte Carlo evaluation harness
  cli.py           # Rich Click CLI (validate, run, explain, report, evaluate, search/csp/simpy)
  ui/app.py        # 5-tab animated Streamlit + Plotly web UI
data/scenarios/    # 5 validated campus JSON scenarios
tests/             # 26 pytest unit, acceptance, CLI, and Streamlit AppTest checks
docs/              # SPEC.md, EVALUATION.md, VIVA_PREP.md, SETUP_WINDOWS.md
```

## 4. Verification Commands
```bash
.venv/bin/pytest -v
.venv/bin/a03-evac validate
.venv/bin/a03-evac evaluate --all --seeds 5
```
