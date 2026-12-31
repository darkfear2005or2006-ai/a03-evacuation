# EVALUATION.md — Experimental Benchmarks & Baseline Comparison (Updated)

All numbers below were generated directly by `a03-evac evaluate --all --seeds 5 --base-seed 42` after integrating heterogeneous agent roles, elevator lockout rules, and forward-chaining exit closure.

## 1. 5-Seed Monte Carlo Evaluation (Seeds 42–46)

### 1.1 `umt_main_campus` (26 Nodes, 36 Edges incl. Elevator, 48 Heterogeneous Agents)
| Planner | Evac % | Makespan (s) | Avg Travel (s) | Waits | Cap Viol | Hazards | Replans | Nodes | Runtime (ms) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `shortest_path_baseline` | 100.0% | 73.0 ± 6.8 | 46.60 | 84.2 | 0.0 | 0.0 | 0.0 | 102 | 1.02 |
| `astar_dynamic` | 100.0% | 74.0 ± 7.4 | 46.91 | 81.2 | 0.0 | 0.0 | 19.2 | 148 | 1.77 |
| `csp_astar` | 100.0% | 74.0 ± 7.4 | 46.91 | 77.2 | 0.0 | 0.0 | 17.2 | 138 | 3.33 |
| `bayesian_mdp` | 100.0% | 86.0 ± 20.1 | 50.21 | 81.8 | 1.2 | 8.0 | 19.8 | 0 | 7.60 |
| `hybrid_full` | 100.0% | 79.0 ± 5.8 | 47.38 | **75.0** | **0.0** | **0.0** | 16.4 | 141 | 13.24 |

### 1.2 `science_complex_rush` (13 Nodes, 16 Edges, 56 Heterogeneous Agents)
| Planner | Evac % | Makespan (s) | Avg Travel (s) | Waits | Cap Viol | Hazards | Replans | Nodes | Runtime (ms) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `shortest_path_baseline` | 100.0% | 217.0 ± 15.0 | 103.36 | 640.8 | 4.0 | 0.0 | 0.0 | 146 | 1.03 |
| `astar_dynamic` | 100.0% | 217.0 ± 15.0 | 103.36 | 640.8 | 4.0 | 0.0 | 183.0 | 511 | 5.47 |
| `csp_astar` | 100.0% | 227.0 ± 14.7 | 110.68 | **635.6** | **0.0** | 0.0 | 113.4 | 353 | 6.58 |
| `bayesian_mdp` | 100.0% | 260.0 ± 23.9 | 119.73 | 715.4 | 3.2 | 0.0 | 206.0 | 0 | 13.20 |
| `hybrid_full` | 100.0% | 242.0 ± 12.9 | 113.64 | 651.6 | **0.0** | 0.0 | 106.4 | 491 | 25.45 |

### 1.3 `edge_east_wing_blocked` (All East Exit Approaches Blocked)
| Planner | Evac % | Makespan (s) | Avg Travel (s) | Waits | Cap Viol | Hazards | Replans | Nodes | Runtime (ms) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `shortest_path_baseline` | 100.0% | 249.0 ± 8.0 | 154.32 | 310.2 | 14.8 | 155.6 | 41.6 | 972 | 3.61 |
| `astar_dynamic` | 100.0% | 134.0 ± 6.6 | 98.24 | 108.6 | 9.2 | 38.0 | 77.6 | 427 | 3.68 |
| `csp_astar` | 100.0% | **126.0 ± 8.6** | 91.47 | **78.8** | 8.2 | 17.0 | 52.2 | 326 | 5.37 |
| `bayesian_mdp` | 100.0% | 133.0 ± 4.0 | 91.50 | 109.8 | 8.0 | **0.0** | 62.2 | 1 | 15.85 |
| `hybrid_full` | 100.0% | 131.0 ± 4.9 | **89.62** | 101.4 | **5.6** | **0.0** | 57.4 | 385 | 18.15 |

### 1.4 `edge_over_capacity` (36 Agents Above a Cap-10 Nearest Exit)
| Planner | Evac % | Makespan (s) | Avg Travel (s) | Waits | Cap Viol | Replans | Nodes | Runtime (ms) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `shortest_path_baseline` | 72.8% | 400.0 ± 0.0 | 213.82 | 1718.4 | 16.2 | 0.0 | 36 | 0.37 |
| `csp_astar` | **100.0%** | 235.0 ± 7.1 | 135.83 | 461.8 | **0.0** | 38.0 | 149 | 1.87 |
| `hybrid_full` | **100.0%** | **210.0 ± 8.4** | **131.86** | **429.8** | **0.0** | 6.4 | 112 | 9.70 |

### 1.5 `edge_disconnected_trapped`
- All 5 planners evacuate **10/10 reachable agents (62.5%)** in **83.0–84.0s** and cleanly mark **6 isolated agents** as `trapped`.

### 1.6 Live Fire Spread Demo (`umt_main_campus`, `--dynamic-spread`, seed=42)
- `hybrid_full`: **48/48 evacuated (100%)** in **70.0s**, **0 hazard exposures**, **0 cap violations**, **100.0% accessibility compliance**, **56 safety rule blocks applied**, **16 dynamic replans (100% success)** as smoke/fire spread to `E_LIB_ST`, `E_Q_E`, `E_AUD_ST`, `E_LIB_ELEV`, and `E_Q_W`.

## 2. Algorithm Micro-Benchmarks
- **Search (`AI_LAB -> EXIT_S`):** A* expands **13 nodes** vs UCS **18 nodes (-27.8%)** with identical optimal cost **111.90s**.
- **CSP (`edge_over_capacity`):** Custom AC-3/Backtracking and OR-Tools CP-SAT both achieve optimal **2325.6s** with **0 violations** (`0.70ms` vs `11.35ms`).
- **MDP (`umt_main_campus`):** Value Iteration converges in **11 iterations** (`delta = 2.45e-05`) in **0.52ms**.
- **SimPy (`edge_over_capacity`, seed=42):** `csp_balanced` cuts makespan **593.7s → 219.3s (-63.1%)** and avg queue wait **272.8s → 66.8s (-75.5%)**.
