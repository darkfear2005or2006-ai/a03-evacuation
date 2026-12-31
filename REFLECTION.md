# REFLECTION.md — Challenges, Limitations, Lessons Learned & Future Work

## 1. Key Technical Challenges Encountered
1. **Balancing Safety vs. Speed Under Noisy Sensors:**
   - Probabilistic planners (`bayesian_mdp`, `hybrid_full`) completely eliminated hazard exposures on `edge_east_wing_blocked` (155.6 → 0.0), but on clean corridors in `umt_main_campus`, occasional false sensor alarms caused brief conservative detours (+8s makespan vs `csp_astar`).
   - Fixing the asymmetric Bayes update bug (updating on every clear reading as well as alarms) dramatically reduced false-positive drift and stabilized makespan variance across Monte Carlo seeds.
2. **Capacity-Only vs. Shortest-Path Trade-Offs (`science_complex_rush`):**
   - In `science_complex_rush`, enforcing strict exit capacities (`0.0` violations vs `4.0` for baseline) slightly increased average travel time (110.5s vs 103.0s) because surplus evacuees were diverted from the overloaded central stairwell to outer exits. This demonstrates a real-world safety-vs-latency trade-off rather than a contrived win on every metric.
3. **Bridging Discrete-Time Replanning and Continuous-Time Queuing:**
   - Discrete 5-second ticks simplify synchronized sensor sweeps and live Streamlit playback, while SimPy captures exact continuous-time `Resource` queuing delays. Maintaining both engines gave us independent cross-validation of our CSP load-balancing gains.

## 2. Current System Limitations
- **2D Graph Abstraction:** Campus rooms and corridors are modeled as a topological graph rather than continuous 2D pedestrian collision physics (social-force / Helbing models).
- **Centralized CSP Coordination:** The CSP allocator assumes a central campus emergency coordinator broadcasts exit assignments to evacuees; in a real power/network outage, decentralized local coordination would be needed.
- **Independent Edge Beliefs:** `BayesianBeliefTracker` models edge blockage probabilities independently (with a local neighbor spread bump) rather than a full joint Bayesian Network with exact variable elimination over correlated fire plumes.
- **Scalability:** Our custom backtracking CSP and Value Iteration run in <25ms on 26-node / 56-agent campuses, but a 5,000-agent stadium would require group-level aggregation and incremental search (D* Lite).

## 3. Lessons Learned
- **Always Inspect Real Multi-Seed Numbers:** A single seed can hide sensor-noise drift; running 5-seed Monte Carlo evaluations exposed our asymmetric Bayes bug immediately.
- **Cross-Check Every AI Algorithm:** Checking A* against NetworkX Dijkstra and our custom CSP against OR-Tools CP-SAT gave high mathematical confidence and made debugging effortless.
- **Interactive UI Amplifies Understanding:** Being able to block `E_E_EXIT` live in Streamlit and watch beliefs, CSP loads, and agent paths adapt immediately makes the algorithms tangible for both developers and viva examiners.

## 4. Potential Future Improvements
- **Incremental Search (D* Lite / LPA*):** Reuse search trees across ticks instead of running fresh A* calls on every dynamic replan.
- **Correlated Fire-Spread Bayesian Network:** Model wind direction and multi-floor smoke rise with a dynamic Bayesian network (DBN).
- **Heterogeneous Accessibility Constraints:** Add wheelchair/mobility-impaired agent profiles that forbid `kind == "stairs"` edges as hard CSP/search constraints.
- **Real Floorplan Import:** Parse OpenStreetMap / GeoJSON indoor campus blueprints directly into validated `ScenarioSpec` JSON files.
