# VIVA_PREP.md — Individual Technical Defense Guide

## 1. 60-Second Live Viva Pitch
> "We built **A03**, a 100% offline multi-agent campus emergency routing simulator. Beyond basic A* search, we integrated **5 core classical AI course topics** — heterogeneous PEAS agents, admissible A* search, custom AC-3/Backtracking CSP (benchmarked vs OR-Tools CP-SAT), symmetric Bayesian belief updates + MDP Value Iteration, and a forward-chaining Logic/KR safety rule engine with human-readable route explanations — plus an optional offline Ollama briefing narrator that falls back cleanly to templates. In our live UI, we can animate spreading fire in real time, race baseline vs hybrid side by side on the same seed, inspect why any wheelchair user avoided stairs, edit scenarios live, and export HTML/CSV/JSON evidence reports."

## 2. Viva Q&A for Every Feature (Core + New Standout Features)

- **Q1 (A* Admissibility):** *How do you guarantee A* is optimal?*
  - *A:* `models.py` validates `base_travel_time >= euclidean(u, v) / max_speed_mps` for every edge, and dynamic risk/congestion penalties are strictly non-negative, so `h(n) = min_exit(Euclidean / max_speed)` is strictly admissible and consistent. Verified in `tests/test_search.py` against UCS and NetworkX Dijkstra.
- **Q2 (Custom CSP vs OR-Tools):** *Why have both?*
  - *A:* Our custom solver (`csp.py`) demonstrates Backtracking + MRV + LCV + Forward Checking + AC-3 from scratch and runs in ~0.7ms on 36 agents; OR-Tools CP-SAT (`csp_ortools.py`) is our industrial Explore tool providing global integer optimality with soft overflow penalties.
- **Q3 (Logic/KR Safety Rules):** *How does your rule engine differ from search edge weights?*
  - *A:* Search weights express soft trade-offs (speed vs risk), whereas `SafetyRuleEngine` (`rules.py`) uses forward-chaining Horn clauses to enforce **hard safety & accessibility invariants** (R1: no elevators during fire; R2: mobility-impaired agents never use stairs; R4: close exits whose approaches are all unsafe; R5: Fire Wardens get 2-hop hazard sweep perception) and emits auditable `RouteExplanation` traces shown in "Explain This Route".
- **Q4 (Heterogeneous Agents):** *How do different agent roles change simulation behavior?*
  - *A:* `mobility_impaired` agents (0.78x speed) have all `kind == "stairs"` edges pruned by R2; `slow_walker` agents (0.72x speed) create realistic slower flows; `fire_warden` agents (1.15x speed) perceive blockages 2 hops away and broadcast confirmed hazards to the shared Bayesian tracker earlier.
- **Q5 (Dynamic Fire Spread):** *How is your fire spread model reproducible?*
  - *A:* `DynamicHazardModel` (`hazard.py`) uses the simulation's seeded `numpy.random.Generator`. Each tick, smoke can escalate to fire (`fire_spread_prob`) and fire can drift smoke to adjacent corridors (`smoke_spread_prob`, attenuated 0.45x on outdoor walkways). In the **Planner Race** tab, both planners run on the exact same seed for a fair comparison.
- **Q6 (Optional Ollama Narrator):** *Does the project depend on an LLM or internet?*
  - *A:* No. Core reasoning is 100% classical AI. `narrator.py` only calls a local Ollama URL if configured; otherwise (or if unreachable) it immediately falls back to a deterministic offline template using verified run metrics.
- **Q7 (Live Modification Request):** *What can we tweak live during the viva?*
  - *A:* Use **Demo Mode** presets, inject a corridor blockage in the sidebar, open **🛠️ Scenario Editor** to change an exit capacity or add a `mobility_impaired` group and click **Apply to Live Simulator**, or tweak `risk_weight` in `simulator.py` and re-run `pytest -v`.
