# VIVA_PREP.md — Individual Technical Defense Guide

Every team member must understand both their own modules AND the complete end-to-end system. Use this guide alongside `FLOW.md` and `DECISIONS.md` before the viva.

---

## 1. Quick 60-Second Pitch
> "We built **A03**, a 100% offline multi-agent campus emergency routing simulator. Naive shortest-path routing fails during emergencies because evacuees pile into the closest exit, walk into newly blocked corridors, and ignore noisy hazard sensors. Our system integrates **4 classical AI course topics** — PEAS multi-agent modeling, admissible A* search, a custom Backtracking + MRV + LCV + Forward Checking + AC-3 CSP solver, and Bayesian belief updates + MDP Value Iteration — alongside **4 offline exploration tools** (NetworkX, SimPy, OR-Tools CP-SAT, and Streamlit + Plotly). On our blocked-wing stress test, our full hybrid planner cuts evacuation time by **47.4%** and reduces hazard exposures from **155.6 to 0.0**; on our over-capacity test, it raises evacuation rate from **72.8% to 100%** with **0 capacity violations**."

---

## 2. Core Math Cheat Sheet (Expect Questions on These!)

1. **A* Admissible & Consistent Heuristic (`campus.py`, `search.py`):**
   - $h(n) = \min_{e \in \text{Exits}} \frac{\sqrt{(x_n - x_e)^2 + (y_n - y_e)^2}}{v_{\max}}$ where $v_{\max} = 2.0\text{ m/s}$.
   - Why admissible? Pydantic enforces `base_travel_time >= euclidean(u, v) / max_speed` for every edge, and dynamic risk/congestion penalties are strictly $\ge 0$, so $h(n)$ never overestimates true remaining cost.
   - Why consistent? By the triangle inequality on Euclidean distance, $h(u) \le d(u,v)/v_{\max} + h(v) \le c(u,v) + h(v)$.

2. **CSP Formulation (`csp.py`, `csp_ortools.py`):**
   - **Variables:** Reachable evacuees $A_i$.
   - **Domains:** Reachable exits $D_i \subseteq \text{Exits}$ sorted by A* travel cost.
   - **Constraints:** Global capacity constraint $\sum_i \mathbb{I}[X_i = e] \le \text{cap}(e)$ for every exit $e$.
   - **Heuristics & Propagation:** MRV (fewest reachable exits, tie-broken by largest regret $c_2 - c_1$), LCV (low travel cost + high remaining slack), Forward Checking (prune exit when remaining capacity hits 0), and AC-3 singleton propagation.

3. **Bayesian Belief Update (`belief.py`):**
   - On sensor alarm ($Z=1$):
     $$P(B \mid Z=1) = \frac{\text{TPR} \cdot P(B)}{\text{TPR} \cdot P(B) + \text{FPR} \cdot (1 - P(B))}$$
   - On clear reading ($Z=0$):
     $$P(B \mid Z=0) = \frac{(1 - \text{TPR}) \cdot P(B)}{(1 - \text{TPR}) \cdot P(B) + (1 - \text{FPR}) \cdot (1 - P(B))}$$
   - **Key viva story:** Updating symmetrically on both $Z=1$ and $Z=0$ eliminated false-positive drift we caught during our first 5-seed benchmark!

4. **MDP Value Iteration (`mdp.py`):**
   - Bellman optimality backup:
     $$V_{k+1}(u) = \max_{v \in N(u)} \Big[ (1 - p_e)(1 - p_d)(r_{\text{nom}} + \gamma V_k(v)) + (1 - p_e)p_d(r_{\text{del}} + \gamma V_k(v)) + p_e(r_{\text{blk}} + \gamma V_k(u)) \Big]$$
   - Converges in 11 iterations ($\gamma = 0.96, \epsilon = 10^{-4}$) because $\gamma < 1$ makes the Bellman operator a contraction mapping.

---

## 3. Likely Viva Questions & Strong Answers

- **Q1: Why didn't you just use Dijkstra/A* alone?**
  - *A:* Shortest-path A* ignores exit capacities (causing 72.8% evacuation and 16.2 capacity violations in `edge_over_capacity`) and ignores noisy early-warning sensors (causing 155.6 hazard exposures in `edge_east_wing_blocked`).
- **Q2: Why implement a custom CSP solver if you already have OR-Tools CP-SAT?**
  - *A:* Implementing Backtracking + MRV + LCV + Forward Checking + AC-3 from scratch demonstrates course fundamentals and runs faster (~0.7ms vs ~11.4ms startup overhead) on small 36-agent instances, while OR-Tools CP-SAT gives us an industrial solver benchmark that scales to tighter optimization objectives with soft overflow variables.
- **Q3: Why did `hybrid_full` take 79s vs 70s for `csp_astar` on `umt_main_campus`?**
  - *A:* Because `hybrid_full` reacts to noisy sensor alarms (8% false-positive rate). When a false alarm briefly raises $P(\text{blocked})$ on a corridor, agents make conservative detours. That's a real safety-vs-speed trade-off: it costs ~9s on calm paths, but cuts hazard exposures from 155.6 → 0.0 when fires actually strike.
- **Q4: What happens if an entire building is cut off from all exits?**
  - *A:* Show `edge_disconnected_trapped`. `CampusGraph.reachable_exits()` detects empty reachability, marks the 6 isolated Basement Lab agents as `trapped`, excludes them from CSP domains without crashing, and evacuates all 10 reachable agents cleanly.
- **Q5: Can you make a live modification right now?**
  - *Live Demo Tip:* In Streamlit, open the sidebar and block `E_E_EXIT` and `E_Q_E` live, or lower `Capacity Multiplier` to `0.7`, and switch between Tab 1 (Map) and Tab 2 (Planner vs Baseline). For a live code tweak, you can easily adjust `risk_weight` in `simulator.py` (`_cost_fn`) or `blockage_penalty` in `mdp.py` and re-run `pytest -v` + `a03-evac run`.
