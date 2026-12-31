# AI_USAGE.md — AI-Assisted Development Log & Reflection

This project was built using AI-assisted agentic development as required by the CCP brief. Below is a truthful, stage-by-stage record following the five stages (**Plan → Explore → Build → Verify → Reflect**).

## Tooling Used
- **Primary AI Coding Agent:** Grok Bot (agentic coding assistant operating in a sandboxed Linux environment with file, shell, and test execution tools), alongside Cursor-style IDE workflows for review and iteration.
- **Runtime AI Cost:** **$0** — zero paid API keys are used anywhere in the application; the entire simulator runs 100% offline using classical AI algorithms.

---

## Stage 1: Plan
- **Objective:** Translate the UMT CCP brief (524 lines) and A03 requirements into a formal specification (`docs/SPEC.md`) before writing code.
- **Representative Prompt:**
  > *"Read the full UMT CCP assignment brief for A03 (Multi-agent campus emergency routing simulator). Map at least 3 distinct course topics and at least 2 offline exploration tools (NetworkX, SimPy, OR-Tools, Streamlit), define 5 campus scenarios including edge cases (blocked wing, disconnected trapped agents, over-capacity), and list quantitative acceptance tests against a shortest-path baseline."*
- **Outcome:** Established a clean modular `src/a03_evacuation/` architecture, strict Pydantic admissibility checks, and a 5-planner comparison matrix.

## Stage 2: Explore
- **Objective:** Investigate unfamiliar libraries beyond classroom instruction and verify offline compatibility in an isolated `uv` Python 3.13 environment.
- **Libraries Explored:**
  - **NetworkX 3.7:** Verified `edge_betweenness_centrality`, `node_connected_component`, and Dijkstra cross-checks.
  - **Google OR-Tools 9.15 (CP-SAT):** Explored `cp_model.CpModel` boolean assignment variables, soft overflow variables, and deterministic single-worker solving.
  - **SimPy 4.1.2:** Explored `simpy.Resource` corridor/exit queue modeling in continuous event time.
  - **Streamlit 1.69 + Plotly 7.3:** Explored `streamlit.testing.v1.AppTest` for automated headless UI testing and caught Streamlit 1.69's `use_container_width` deprecation warning.

## Stage 3: Build
- **Objective:** Implement features incrementally with atomic commits and immediate module verification.
- **Representative Prompts & Workflow:**
  1. *"Implement Pydantic models with an A* admissibility validator ensuring `base_travel_time >= euclidean / max_speed`, plus 5 hand-built campus JSON scenarios."*
  2. *"Implement BFS, UCS, Greedy, and A* with node-expansion telemetry, plus a custom Backtracking + MRV + LCV + Forward Checking + AC-3 CSP solver and an OR-Tools CP-SAT comparison."*
  3. *"Implement a Bayesian belief tracker with noisy TPR/FPR sensors and spatial hazard spread, a finite MDP Value Iteration solver, a SimPy queue engine, and a 5-planner discrete-time simulator."*
  4. *"Build a Rich Click CLI and an interactive Streamlit + Plotly web UI supporting live corridor blockage injection, tick-by-tick playback, and an AI algorithm inspector."*

## Stage 4: Verify (Bugs Caught & Corrected)
Every AI-generated module was tested against independent cross-checks and real multi-seed runs. Key issues caught and fixed during verification:
1. **Asymmetric Bayesian Update Drift (Real Algorithm Bug Caught!):**
   - *Symptom:* In our first 5-seed benchmark, `hybrid_full` showed high makespan variance (`323±91s` on `science_complex_rush` and `167±28s` on `edge_east_wing_blocked`).
   - *Diagnosis:* `step_noisy_sensors` only applied clear-reading Bayes updates when `belief > 0.15`, causing transient false positives to accumulate upward bias.
   - *Fix:* Switched to symmetric Bayes' rule updates on every sensor tick (`commit fix(belief)`). Re-running the 5-seed benchmark dropped `hybrid_full` makespan on `edge_east_wing_blocked` from `167s → 131s` and on `edge_over_capacity` from `221s → 210s` with `0.0` capacity violations.
2. **Streamlit 1.69 Deprecation Warning:**
   - *Symptom:* `AppTest` flagged `use_container_width=True` deprecation warnings.
   - *Fix:* Migrated all Plotly charts and dataframes in `ui/app.py` to `width="stretch"`.
3. **Relative Path Resolution in `AppTest`:**
   - *Symptom:* `AppTest.from_file("src/a03_evacuation/ui/app.py")` failed inside `tests/test_cli_and_ui.py` because `AppTest` resolves relative paths against the calling test file.
   - *Fix:* Resolved path via `Path(__file__).resolve().parents[1] / "src/a03_evacuation/ui/app.py"`.
4. **Independent Cross-Checks:**
   - A* optimal path costs verified against both our UCS implementation and NetworkX's independent Dijkstra across all 6 starting wings × 4 exits.
   - Custom CSP verified against OR-Tools CP-SAT on `edge_over_capacity` (both achieve identical optimal total cost `2325.6s` with `0` violations).
   - All **20 pytest unit, acceptance, CLI, and Streamlit AppTest tests** pass cleanly in ~2.6 seconds.

## Stage 5: Reflect — Limitations & Team Verification Checklist
- **What AI Did Well:** Rapid modular scaffolding, clean Pydantic schemas, Plotly visualization code, thorough test generation, and fast diagnostic iteration on the Bayesian update bug.
- **Limitations of AI Assistance:** AI-generated heuristics and simulation parameters can look plausible on paper while hiding subtle behavioral bugs (such as the asymmetric Bayes drift) until real multi-seed benchmarks are inspected critically.
- **What the Team Must Verify Before Final Submission & Viva:**
  1. Each member must read and be able to explain their owned source files AND the end-to-end flow in `FLOW.md` and `docs/VIVA_PREP.md`.
  2. Each member must push meaningful individual commits from their own GitHub accounts to satisfy Section 06 of the brief.
  3. Record the mandatory 2–3 minute live working demo video (showing CLI + Streamlit live blockage injection + metrics comparison).
