# DECISIONS.md — Architectural & Technical Decisions (ADRs)

## ADR-01: Classical Multi-Paradigm AI Core (5 Core Topics + 1 Optional Local LLM Component)
- **Decision:** Combine **Agents/PEAS**, **Search (BFS/UCS/Greedy/A*)**, **CSP (AC-3/Backtracking + OR-Tools)**, **Probabilistic Reasoning (Bayes) + MDPs (Value Iteration)**, and **Logic & Knowledge Representation (Forward-Chaining Safety Rules)**, with an optional offline **Ollama Narrator** that degrades cleanly to templates.
- **Trade-off:** Higher modular surface area, kept clean via decoupled pure-Python modules and 26 automated tests.

## ADR-02: Custom AC-3/Backtracking CSP + OR-Tools CP-SAT Comparison
- **Decision:** Implement a custom CSP solver from scratch (`csp.py`) AND benchmark against Google OR-Tools CP-SAT (`csp_ortools.py`).
- **Trade-off:** OR-Tools has ~11ms startup overhead vs ~0.7ms custom CSP on 36-agent instances, but guarantees global optimality with soft overflow variables on harder instances.

## ADR-03: Dual Simulation Engines (Custom Discrete-Time + SimPy Continuous-Time)
- **Decision:** Use a tick-based simulator (`simulator.py`) for live sensor sweeps, probabilistic fire spread, and animated playback, plus SimPy (`simpy_engine.py`) for continuous-time `Resource` queue verification.

## ADR-04: Symmetric Bayesian Belief Updates over Noisy Sensors
- **Decision:** Apply Bayes' rule symmetrically on both positive alarms and clear readings every tick.
- **Why:** Fixed false-positive drift caught during initial 5-seed benchmarking, cutting `edge_east_wing_blocked` makespan from 167s → 131s.

## ADR-05: Forward-Chaining Safety Rule Layer for Heterogeneous Accessibility
- **Decision:** Separate hard emergency safety & accessibility rules (`rules.py`) from numerical search/MDP costs, emitting explicit `FiredRule` and `RouteExplanation` traces.
- **Why:** Guarantees 100% hard compliance (wheelchair users never touch stairs; elevators locked out in fire) AND gives examiners transparent, human-readable explanations ("Explain This Route") during the viva.

## ADR-06: Probabilistic Fire/Smoke Spread Model
- **Decision:** Add an optional seeded `DynamicHazardModel` (`hazard.py`) on top of deterministic scheduled events, with reduced spread probability on outdoor walkways vs indoor corridors.
- **Why:** Demonstrates live adaptive replanning under non-stationary hazards while keeping base benchmarks deterministic and reproducible when disabled.

## ADR-07: Cross-Platform Windows Wheels (Python 3.11–3.13) & Streamlit Community Cloud
- **Decision:** Pin `requirements.txt` with Python-version markers (`numpy==2.6.0` / `networkx==3.7` on >=3.12; `numpy==2.2.6` / `networkx==3.4.2` on 3.11), add root `streamlit_app.py` + `.python-version`, and provide one-click `.bat` / `.sh` scripts.
- **Why:** PyPI check revealed `numpy 2.6.0` and `networkx 3.7` require Python >=3.12; markers guarantee prebuilt `win_amd64` wheels across Python 3.11, 3.12, and 3.13 with zero C++ compiler requirements on Windows.
