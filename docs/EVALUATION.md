# EVALUATION.md — Experimental Benchmarks & Baseline Comparison

All numbers in this report were generated directly by running:
```bash
a03-evac evaluate --all --seeds 5 --base-seed 42
a03-evac search-compare --scenario umt_main_campus --start AI_LAB --goal EXIT_S
a03-evac csp-compare --scenario edge_over_capacity
a03-evac simpy-run --scenario edge_over_capacity --seed 42
```

---

## 1. Multi-Agent Evacuation Benchmarks (5-Seed Monte Carlo: Seeds 42–46)

### 1.1 `umt_main_campus` (26 Nodes, 35 Edges, 48 Agents, 6 Dynamic Fire/Smoke Events)
| Planner | Evac % | Makespan (s) | Avg Travel (s) | Waits | Cap Viol | Hazards | Blocked | Replans | Nodes | Runtime (ms) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `shortest_path_baseline` | 100.0% | 71.0 ± 4.9 | 45.96 | 86.4 | 0.0 | 0.0 | 0.0 | 0.0 | 102 | 0.45 |
| `astar_dynamic` | 100.0% | **70.0 ± 3.2** | 46.19 | 83.0 | 0.0 | 0.0 | 0.0 | 19.2 | 149 | 0.77 |
| `csp_astar` | 100.0% | **70.0 ± 3.2** | 46.19 | 79.0 | 0.0 | 0.0 | 0.0 | 17.2 | 139 | 2.50 |
| `bayesian_mdp` | 100.0% | 95.0 ± 32.9 | 49.60 | 81.8 | 1.2 | 6.8 | 0.2 | 20.0 | 0 | 4.02 |
| `hybrid_full` | 100.0% | 79.0 ± 13.2 | 47.96 | **78.6** | 0.0 | 3.6 | 0.0 | 18.6 | 188 | 12.62 |

**Takeaway:** When bypass paths are already open and exit capacities are not saturated, `csp_astar` achieves the lowest makespan (70.0s) and reduces congestion waits from 86.4 → 79.0. Probabilistic planners show a slight conservative detour cost when noisy sensors fire false alarms (honest trade-off).

### 1.2 `science_complex_rush` (13 Nodes, 16 Edges, 56 Agents, Narrow Capacity-3 Stairs)
| Planner | Evac % | Makespan (s) | Avg Travel (s) | Waits | Cap Viol | Hazards | Replans | Nodes | Runtime (ms) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `shortest_path_baseline` | 100.0% | 216.0 ± 10.2 | 102.98 | 642.0 | 4.0 | 0.0 | 0.0 | 146 | 0.61 |
| `astar_dynamic` | 100.0% | 216.0 ± 10.2 | 102.98 | 642.0 | 4.0 | 0.0 | 183.0 | 512 | 2.62 |
| `csp_astar` | 100.0% | 228.0 ± 15.7 | 110.50 | **634.4** | **0.0** | 0.0 | 112.4 | 352 | 4.84 |
| `bayesian_mdp` | 100.0% | 238.0 ± 6.8 | 116.93 | 714.6 | 2.8 | 0.0 | 208.6 | 0 | 5.81 |
| `hybrid_full` | 100.0% | 244.0 ± 12.8 | 113.07 | 649.6 | **0.0** | 0.0 | 107.0 | 491 | 23.06 |

**Takeaway:** Highlights the genuine safety-vs-latency trade-off: `csp_astar` and `hybrid_full` completely eliminate exit-capacity violations (**4.0 → 0.0**) by redirecting overflow evacuees to safer outer exits at the cost of +7.5s to +10.1s average walking time.

### 1.3 `edge_east_wing_blocked` (All East Wing Approaches Blocked Mid-Evacuation)
| Planner | Evac % | Makespan (s) | Avg Travel (s) | Waits | Cap Viol | Hazards | Replans | Nodes | Runtime (ms) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `shortest_path_baseline` | 100.0% | 249.0 ± 8.0 | 154.32 | 310.2 | 14.8 | 155.6 | 41.6 | 972 | 2.87 |
| `astar_dynamic` | 100.0% | 134.0 ± 6.6 | 98.24 | 108.6 | 9.2 | 38.0 | 77.6 | 1059 | 3.24 |
| `csp_astar` | 100.0% | **126.0 ± 8.6** | 91.47 | **78.8** | 8.2 | 17.0 | 52.2 | 561 | 4.55 |
| `bayesian_mdp` | 100.0% | 133.0 ± 4.0 | 91.50 | 109.8 | 8.0 | **0.0** | 62.2 | 2 | 14.16 |
| `hybrid_full` | 100.0% | 131.0 ± 4.9 | **89.62** | 101.4 | **5.6** | **0.0** | 57.4 | 495 | 16.80 |

**Takeaway:** Under severe dynamic blockages, `hybrid_full` cuts makespan by **47.4%**, average travel time by **41.9%**, congestion waits by **67.3%**, capacity violations by **62.2%**, and hazard exposures by **100%** (155.6 → 0.0).

### 1.4 `edge_over_capacity` (36 Agents Above a Cap-10 Nearest Exit)
| Planner | Evac % | Makespan (s) | Avg Travel (s) | Waits | Cap Viol | Replans | Nodes | Runtime (ms) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `shortest_path_baseline` | 72.8% | 400.0 ± 0.0 | 213.82 | 1718.4 | 16.2 | 0.0 | 36 | 0.18 |
| `astar_dynamic` | 72.8% | 400.0 ± 0.0 | 213.82 | 1718.4 | 16.2 | 0.0 | 36 | 0.21 |
| `csp_astar` | **100.0%** | 235.0 ± 7.1 | 135.83 | 461.8 | **0.0** | 38.0 | 149 | 1.33 |
| `bayesian_mdp` | 71.7% | 400.0 ± 0.0 | 209.95 | 1713.2 | 15.8 | 0.0 | 0 | 0.11 |
| `hybrid_full` | **100.0%** | **210.0 ± 8.4** | **131.86** | **429.8** | **0.0** | 6.4 | 112 | 9.54 |

**Takeaway:** Without global CSP allocation, all 36 agents jam into `EX_NEAR` (capacity 2/tick), leaving 27.2% un-evacuated at the 400s timeout. CSP allocation (`csp_astar`, `hybrid_full`) achieves **100% evacuation**, **0.0 capacity violations**, **-47.5% makespan**, and **-75.0% congestion waits**.

### 1.5 `edge_disconnected_trapped` (Collapsed Basement Stairwell)
- All 5 planners evacuate **10/10 reachable agents (62.5%)** in **83.0–84.0s** and cleanly identify the **6 isolated Basement Lab agents** as `trapped` with zero crashes and 100% replan success on reachable agents.

---

## 2. Algorithm-Level Micro-Benchmarks

### 2.1 Search Comparison (`umt_main_campus`, `AI_LAB -> EXIT_S`)
| Algorithm | Optimal Cost (s) | Hops | Nodes Expanded | Runtime (ms) |
|---|---:|---:|---:|---:|
| BFS | 111.90 | 5 | 13 | 0.034 |
| UCS (Dijkstra) | 111.90 | 5 | 18 | 0.044 |
| Greedy Best-First | 111.90 | 5 | 5 | 0.035 |
| **A* (Euclidean/max_speed)** | **111.90** | **5** | **13 (-27.8% vs UCS)** | 0.233 |

### 2.2 CSP Solver Comparison (`edge_over_capacity`, 36 Agents)
| Solver | Feasible | Total Cost (s) | Cap Violations | Backtracks | Runtime (ms) | Exit Loads |
|---|---:|---:|---:|---:|---:|---|
| **Custom CSP (Backtracking+MRV+LCV+FC+AC3)** | Yes | 2325.6 | 0 | 0 | **0.70** | `{EX_NEAR: 10, EX_MID: 16, EX_FAR: 10}` |
| **OR-Tools CP-SAT** | Yes | 2325.6 | 0 | — | 11.35 | `{EX_NEAR: 10, EX_MID: 16, EX_FAR: 10}` |

### 2.3 MDP Value Iteration Convergence (`umt_main_campus`)
- Converged: **Yes** in **11 iterations** (`max |V_{k+1} - V_k| = 2.45e-05 < 1e-4`) in **0.52 ms**.

### 2.4 SimPy Continuous-Time Queue Simulation (`edge_over_capacity`, seed=42)
| Strategy | Evacuated | Makespan (s) | Avg Travel (s) | Avg Queue Wait (s) | Max Queue Wait (s) | Exit Throughput |
|---|---:|---:|---:|---:|---:|---|
| `baseline` | 36/36 | 593.7 | 306.9 | 272.8 | 554.5 | `{EX_NEAR: 36, EX_MID: 0, EX_FAR: 0}` |
| `csp_balanced` | 36/36 | **219.3 (-63.1%)** | **134.8 (-56.1%)** | **66.8 (-75.5%)** | **153.6 (-72.3%)** | `{EX_NEAR: 10, EX_MID: 16, EX_FAR: 10}` |
