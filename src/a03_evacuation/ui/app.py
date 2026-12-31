"""Interactive Streamlit + Plotly Web UI for Live Viva & Demo.

Run offline with:
    streamlit run src/a03_evacuation/ui/app.py
"""

from __future__ import annotations

import math

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from a03_evacuation.campus import CampusGraph, list_scenarios, load_scenario
from a03_evacuation.csp_ortools import compare_csp_solvers
from a03_evacuation.mdp import solve_campus_mdp
from a03_evacuation.search import compare_search_algorithms
from a03_evacuation.simpy_engine import run_simpy_evacuation
from a03_evacuation.simulator import ALL_PLANNERS, EvacuationSimulator, SimulationRunResult


st.set_page_config(
    page_title="A03 Campus Emergency Routing Simulator",
    page_icon="🚨",
    layout="wide",
)


@st.cache_data
def _load_scenario_names() -> list[str]:
    return [p.stem for p in list_scenarios()]


def _run_simulation(
    scenario_name: str,
    planner: str,
    seed: int,
    manual_blocks: tuple[str, ...],
    capacity_mult: float,
    noise_std: float,
    sensor_tpr: float,
    sensor_fpr: float,
) -> SimulationRunResult:
    sc = load_scenario(scenario_name)
    sim = EvacuationSimulator(
        sc,
        planner=planner,  # type: ignore[arg-type]
        seed=seed,
        manual_blocked_edges=set(manual_blocks),
        capacity_multiplier=capacity_mult,
        travel_time_noise_std=noise_std,
        sensor_tpr=sensor_tpr,
        sensor_fpr=sensor_fpr,
    )
    return sim.run()


def _build_campus_figure(
    campus: CampusGraph,
    res: SimulationRunResult,
    tick_idx: int,
) -> go.Figure:
    snap = res.snapshots[min(tick_idx, len(res.snapshots) - 1)]
    blocked_set = set(snap.active_blockages)
    smoke_set = set(snap.active_smoke)

    fig = go.Figure()

    # 1. Draw campus edges color-coded by blockage, smoke, Bayesian belief, or congestion
    for edge in campus.scenario.edges:
        nu = campus.nodes_by_id[edge.u]
        nv = campus.nodes_by_id[edge.v]
        belief = snap.edge_beliefs.get(edge.id, edge.hazard_risk)
        load = snap.edge_loads.get(edge.id, 0)

        if edge.id in blocked_set:
            color, width, dash, status_lbl = "#e63946", 5, "dash", "BLOCKED"
        elif edge.id in smoke_set:
            color, width, dash, status_lbl = "#f77f00", 4.5, "dot", "SMOKE"
        elif belief >= campus.scenario.config.belief_block_threshold:
            color, width, dash, status_lbl = "#d62828", 3.5, "dashdot", "HIGH RISK BELIEF"
        elif load >= edge.capacity:
            color, width, dash, status_lbl = "#7209b7", 4, "solid", "CONGESTED"
        elif load > 0:
            color, width, dash, status_lbl = "#3a86ff", 3, "solid", "ACTIVE"
        else:
            color, width, dash, status_lbl = "#94a3b8", 2, "solid", "OPEN"

        hover_txt = (
            f"<b>{edge.id}</b> ({edge.kind})<br>"
            f"Status: {status_lbl}<br>"
            f"Load: {load}/{edge.capacity} | Base Time: {edge.base_travel_time:.1f}s<br>"
            f"Bayesian P(blocked): {belief:.2f}"
        )
        fig.add_trace(
            go.Scatter(
                x=[nu.x, nv.x, None],
                y=[nu.y, nv.y, None],
                mode="lines",
                line={"color": color, "width": width, "dash": dash},
                hoverinfo="text",
                text=[hover_txt, hover_txt, ""],
                showlegend=False,
            )
        )

    # 2. Draw campus nodes by type
    node_styles = {
        "exit": ("#2a9d8f", "star", 18, "Exit"),
        "room": ("#1d3557", "square", 13, "Room / Building"),
        "stairs": ("#e9c46a", "diamond", 13, "Stairwell"),
        "corridor": ("#64748b", "circle", 10, "Corridor Hub"),
        "courtyard": ("#457b9d", "circle", 12, "Courtyard / Path"),
    }
    for ntype, (color, symbol, size, label) in node_styles.items():
        subset = [n for n in campus.scenario.nodes if n.node_type == ntype]
        if not subset:
            continue
        fig.add_trace(
            go.Scatter(
                x=[n.x for n in subset],
                y=[n.y for n in subset],
                mode="markers+text",
                name=label,
                text=[n.id for n in subset],
                textposition="top center",
                textfont={"size": 9},
                marker={"color": color, "symbol": symbol, "size": size, "line": {"width": 1, "color": "white"}},
                hovertext=[
                    f"<b>{n.label}</b> ({n.id})<br>Type: {n.node_type} | Floor: {n.floor}"
                    + (f"<br>Exit Capacity: {n.exit_capacity}" if n.node_type == "exit" else "")
                    for n in subset
                ],
                hoverinfo="text",
            )
        )

    # 3. Draw evacuee agents with slight radial jitter around their current node
    agents_by_node: dict[str, list[tuple[str, str]]] = {}
    for aid, nid in snap.agent_positions.items():
        agents_by_node.setdefault(nid, []).append((aid, snap.agent_statuses[aid]))

    ax_act, ay_act, at_act = [], [], []
    ax_ev, ay_ev, at_ev = [], [], []
    ax_tr, ay_tr, at_tr = [], [], []

    for nid, alist in agents_by_node.items():
        node = campus.nodes_by_id[nid]
        count = len(alist)
        for idx, (aid, status) in enumerate(alist):
            angle = (2 * math.pi * idx) / max(1, count)
            radius = 2.2 + 0.35 * (idx // 8)
            x = node.x + radius * math.cos(angle)
            y = node.y + radius * math.sin(angle)
            lbl = f"{aid} ({status}) @ {nid} -> {snap.agent_exits.get(aid)}"
            if status == "evacuated":
                ax_ev.append(x)
                ay_ev.append(y)
                at_ev.append(lbl)
            elif status == "trapped":
                ax_tr.append(x)
                ay_tr.append(y)
                at_tr.append(lbl)
            else:
                ax_act.append(x)
                ay_act.append(y)
                at_act.append(lbl)

    if ax_act:
        fig.add_trace(
            go.Scatter(
                x=ax_act,
                y=ay_act,
                mode="markers",
                name=f"Active Agents ({len(ax_act)})",
                marker={"color": "#ffb703", "size": 8, "line": {"width": 1, "color": "#023047"}},
                hovertext=at_act,
                hoverinfo="text",
            )
        )
    if ax_ev:
        fig.add_trace(
            go.Scatter(
                x=ax_ev,
                y=ay_ev,
                mode="markers",
                name=f"Evacuated ({len(ax_ev)})",
                marker={"color": "#06d6a0", "size": 8, "line": {"width": 1, "color": "#073b4c"}},
                hovertext=at_ev,
                hoverinfo="text",
            )
        )
    if ax_tr:
        fig.add_trace(
            go.Scatter(
                x=ax_tr,
                y=ay_tr,
                mode="markers",
                name=f"Trapped ({len(ax_tr)})",
                marker={"color": "#d00000", "symbol": "x", "size": 10},
                hovertext=at_tr,
                hoverinfo="text",
            )
        )

    fig.update_layout(
        title=f"{campus.scenario.title} — Tick {snap.tick} (t = {snap.time_sec:.0f}s)",
        xaxis={"title": "Campus X (meters)", "showgrid": True, "zeroline": False},
        yaxis={"title": "Campus Y (meters)", "showgrid": True, "zeroline": False, "scaleanchor": "x", "scaleratio": 1},
        height=560,
        margin={"l": 20, "r": 20, "t": 50, "b": 20},
        legend={"orientation": "h", "yanchor": "bottom", "y": -0.18, "x": 0},
    )
    return fig


def main() -> None:
    st.title("🚨 A03: Multi-Agent Campus Emergency Routing Simulator")
    st.caption(
        "UMT School of AI — Intro to AI (CCP) | 100% Offline | "
        "PEAS Agents • A* Search • AC-3 / OR-Tools CSP • Bayesian Beliefs • MDP Value Iteration • SimPy"
    )

    scenario_names = _load_scenario_names()
    default_idx = scenario_names.index("umt_main_campus") if "umt_main_campus" in scenario_names else 0

    with st.sidebar:
        st.header("Simulation Controls")
        scenario_name = st.selectbox("Campus Scenario", scenario_names, index=default_idx)
        sc = load_scenario(scenario_name)
        campus = CampusGraph(sc)
        st.info(sc.description)

        planner = st.selectbox("Active Planner", ALL_PLANNERS, index=ALL_PLANNERS.index("hybrid_full"))
        seed = st.number_input("Random Seed", min_value=0, max_value=99999, value=42, step=1)

        st.subheader("Live Hazard / Blockage Injection")
        all_edge_ids = [e.id for e in sc.edges]
        manual_blocks = st.multiselect(
            "Block corridors live (simulates sudden fire/collapse)",
            options=all_edge_ids,
            default=[],
        )

        st.subheader("Environment Uncertainty & Capacity")
        capacity_mult = st.slider("Capacity Multiplier", 0.5, 1.5, 1.0, 0.1)
        noise_std = st.slider(
            "Travel-Time Uncertainty (σ)", 0.0, 0.5, float(sc.config.travel_time_noise_std), 0.02
        )
        sensor_tpr = st.slider(
            "Sensor True Positive Rate", 0.55, 0.99, float(sc.config.sensor.true_positive_rate), 0.02
        )
        sensor_fpr = st.slider(
            "Sensor False Positive Rate", 0.01, 0.30, float(sc.config.sensor.false_positive_rate), 0.01
        )

    res = _run_simulation(
        scenario_name,
        planner,
        int(seed),
        tuple(manual_blocks),
        capacity_mult,
        noise_std,
        sensor_tpr,
        sensor_fpr,
    )
    m = res.metrics

    tab_live, tab_compare, tab_ai = st.tabs(
        ["🗺️ Live Simulation Map", "📊 Planner vs Baseline", "🧠 AI Algorithm Inspector"]
    )

    with tab_live:
        c1, c2, c3, c4, c5, c6 = st.columns(6)
        c1.metric("Evacuated", f"{m.evacuated_agents}/{m.total_agents}", f"{m.evacuation_rate_pct:.1f}%")
        c2.metric("Makespan", f"{m.completion_time_sec:.0f}s", f"Avg {m.avg_travel_time_sec:.1f}s")
        c3.metric("Congestion Waits", str(m.congestion_wait_events))
        c4.metric("Exit Cap Violations", str(m.capacity_violations))
        c5.metric("Hazard Exposures", str(m.hazard_exposures))
        c6.metric("Replans", str(m.replans), f"{m.replan_success_rate_pct:.0f}% ok")

        max_tick = max(0, len(res.snapshots) - 1)
        tick_idx = st.slider("Playback Tick", 0, max_tick, max_tick, key="tick_slider")
        fig = _build_campus_figure(campus, res, tick_idx)
        st.plotly_chart(fig, use_container_width=True)

        col_ev, col_ex = st.columns([2, 1])
        with col_ev:
            st.subheader("Dynamic Hazard & Replanning Events")
            events_up_to_tick = [
                ev for s in res.snapshots[: tick_idx + 1] for ev in s.events
            ]
            if events_up_to_tick:
                for ev in events_up_to_tick[-12:]:
                    st.write(f"- {ev}")
            else:
                st.write("No hazard events triggered up to this tick.")
        with col_ex:
            st.subheader("Exit Arrivals vs Capacity")
            exit_rows = [
                {
                    "Exit": eid,
                    "Arrivals": res.exit_arrivals[eid],
                    "Effective Cap": max(1, int(round(campus.nodes_by_id[eid].exit_capacity * capacity_mult))),
                }
                for eid in campus.exit_ids
            ]
            st.dataframe(pd.DataFrame(exit_rows), hide_index=True, use_container_width=True)

    with tab_compare:
        st.subheader("Live Side-by-Side Comparison: All Planners vs Shortest-Path Baseline")
        comp_rows = []
        for p in ALL_PLANNERS:
            r = _run_simulation(
                scenario_name, p, int(seed), tuple(manual_blocks), capacity_mult, noise_std, sensor_tpr, sensor_fpr
            )
            rm = r.metrics
            comp_rows.append(
                {
                    "Planner": p,
                    "Evac %": rm.evacuation_rate_pct,
                    "Makespan (s)": rm.completion_time_sec,
                    "Avg Travel (s)": rm.avg_travel_time_sec,
                    "Waits": rm.congestion_wait_events,
                    "Cap Violations": rm.capacity_violations,
                    "Hazard Exposures": rm.hazard_exposures,
                    "Replans": rm.replans,
                    "Nodes Expanded": rm.nodes_expanded,
                    "Runtime (ms)": rm.planner_runtime_ms,
                }
            )
        df_comp = pd.DataFrame(comp_rows)
        st.dataframe(df_comp, hide_index=True, use_container_width=True)

        ch1, ch2 = st.columns(2)
        with ch1:
            fig_time = go.Figure(
                data=[
                    go.Bar(name="Makespan (s)", x=df_comp["Planner"], y=df_comp["Makespan (s)"], marker_color="#3a86ff"),
                    go.Bar(name="Avg Travel (s)", x=df_comp["Planner"], y=df_comp["Avg Travel (s)"], marker_color="#06d6a0"),
                ]
            )
            fig_time.update_layout(title="Evacuation Time Comparison (Lower is Better)", barmode="group", height=360)
            st.plotly_chart(fig_time, use_container_width=True)
        with ch2:
            fig_risk = go.Figure(
                data=[
                    go.Bar(name="Congestion Waits", x=df_comp["Planner"], y=df_comp["Waits"], marker_color="#7209b7"),
                    go.Bar(name="Hazard Exposures", x=df_comp["Planner"], y=df_comp["Hazard Exposures"], marker_color="#e63946"),
                    go.Bar(name="Cap Violations", x=df_comp["Planner"], y=df_comp["Cap Violations"], marker_color="#f77f00"),
                ]
            )
            fig_risk.update_layout(title="Congestion, Capacity & Hazard Metrics (Lower is Better)", barmode="group", height=360)
            st.plotly_chart(fig_risk, use_container_width=True)

    with tab_ai:
        st.subheader("1. Informed vs Uninformed Search (BFS, UCS, Greedy, A*)")
        non_exits = [n.id for n in sc.nodes if n.node_type != "exit"]
        s_col1, s_col2 = st.columns(2)
        start_node = s_col1.selectbox("Start Node", non_exits, index=0)
        target_opt = s_col2.selectbox("Target Exit", ["Any Nearest Exit"] + campus.exit_ids, index=0)
        goals = campus.exit_ids if target_opt == "Any Nearest Exit" else [target_opt]
        search_res = compare_search_algorithms(campus, start_node, goals, blocked_edges=set(manual_blocks))
        st.dataframe(
            pd.DataFrame(
                [
                    {
                        "Algorithm": sr.algorithm,
                        "Found": sr.found,
                        "Cost (s)": round(sr.cost, 2) if sr.found else None,
                        "Hops": max(0, len(sr.path) - 1),
                        "Nodes Expanded": sr.nodes_expanded,
                        "Runtime (ms)": round(sr.runtime_ms, 3),
                        "Path": " -> ".join(sr.path),
                    }
                    for sr in search_res
                ]
            ),
            hide_index=True,
            use_container_width=True,
        )

        st.subheader("2. CSP Capacity Allocation: Custom AC-3/Backtracking vs OR-Tools CP-SAT")
        init_pos = {a.agent_id: a.start_node for a in res.agents}
        csp_res = compare_csp_solvers(
            campus, init_pos, blocked_edges=set(manual_blocks), capacity_multiplier=capacity_mult
        )
        st.dataframe(
            pd.DataFrame(
                [
                    {
                        "Solver": cr.solver,
                        "Feasible": cr.feasible,
                        "Total Cost (s)": round(cr.total_estimated_cost, 1),
                        "Cap Violations": cr.capacity_violations,
                        "Backtracks": cr.backtracks,
                        "Runtime (ms)": round(cr.runtime_ms, 2),
                        "Exit Loads": str(cr.exit_loads),
                    }
                    for cr in csp_res
                ]
            ),
            hide_index=True,
            use_container_width=True,
        )

        st.subheader("3. MDP Value Iteration Convergence & Bayesian Edge Beliefs")
        mdp_res = solve_campus_mdp(
            campus,
            edge_beliefs=res.final_beliefs,
            hard_blocked_edges=set(manual_blocks),
        )
        m_col1, m_col2 = st.columns(2)
        with m_col1:
            fig_mdp = go.Figure(
                go.Scatter(
                    x=list(range(1, len(mdp_res.delta_history) + 1)),
                    y=mdp_res.delta_history,
                    mode="lines+markers",
                    line={"color": "#3a86ff"},
                )
            )
            fig_mdp.update_layout(
                title=f"MDP Bellman Residual (Converged={mdp_res.converged} in {mdp_res.iterations} iters, {mdp_res.runtime_ms:.2f}ms)",
                xaxis_title="Iteration",
                yaxis_title="max |V_{k+1}(s) - V_k(s)|",
                yaxis_type="log",
                height=320,
            )
            st.plotly_chart(fig_mdp, use_container_width=True)
        with m_col2:
            top_beliefs = sorted(res.final_beliefs.items(), key=lambda kv: kv[1], reverse=True)[:10]
            st.dataframe(
                pd.DataFrame(
                    [
                        {
                            "Edge ID": eid,
                            "Prior Risk": campus.edges_by_id[eid].hazard_risk,
                            "Final Posterior P(blocked)": round(prob, 4),
                        }
                        for eid, prob in top_beliefs
                    ]
                ),
                hide_index=True,
                use_container_width=True,
            )

        st.subheader("4. SimPy Discrete-Event Queue Simulation (Continuous Time)")
        simpy_rows = []
        for strat in ("baseline", "csp_balanced"):
            sr = run_simpy_evacuation(
                campus,
                strategy=strat,
                seed=int(seed),
                capacity_multiplier=capacity_mult,
                blocked_edges=set(manual_blocks),
            )
            simpy_rows.append(
                {
                    "Strategy": sr.strategy,
                    "Evacuated": f"{sr.evacuated_agents}/{sr.total_agents}",
                    "Makespan (s)": round(sr.makespan_sec, 1),
                    "Avg Travel (s)": round(sr.avg_travel_time_sec, 1),
                    "Avg Queue Wait (s)": round(sr.avg_queue_wait_sec, 1),
                    "Max Queue Wait (s)": round(sr.max_queue_wait_sec, 1),
                    "Exit Throughput": str(sr.exit_throughput),
                }
            )
        st.dataframe(pd.DataFrame(simpy_rows), hide_index=True, use_container_width=True)


if __name__ == "__main__":
    main()
