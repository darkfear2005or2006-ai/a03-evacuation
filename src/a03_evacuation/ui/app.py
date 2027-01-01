"""Interactive Streamlit + Plotly Web UI for A03 Live Viva & Demo.

Run offline with:
    streamlit run src/a03_evacuation/ui/app.py
or from repo root:
    streamlit run streamlit_app.py
"""

from __future__ import annotations

import json
import math

import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from pydantic import ValidationError

from a03_evacuation.campus import CampusGraph, list_scenarios, load_scenario
from a03_evacuation.csp_ortools import compare_csp_solvers
from a03_evacuation.mdp import solve_campus_mdp
from a03_evacuation.models import ScenarioSpec
from a03_evacuation.narrator import generate_briefing
from a03_evacuation.reporting import (
    build_html_report,
    build_markdown_report,
    metrics_to_csv,
    metrics_to_json,
)
from a03_evacuation.search import compare_search_algorithms
from a03_evacuation.simpy_engine import run_simpy_evacuation
from a03_evacuation.simulator import (
    ALL_PLANNERS,
    EvacuationSimulator,
    SimulationRunResult,
    TickSnapshot,
)


st.set_page_config(
    page_title="A03 Campus Emergency Routing Simulator",
    page_icon="🚨",
    layout="wide",
)

DEMO_PRESETS: dict[str, dict[str, object]] = {
    "Custom (Manual Controls)": {},
    "Demo 1: Spreading Fire & Accessibility Rules": {
        "scenario": "umt_main_campus",
        "planner": "hybrid_full",
        "seed": 42,
        "dynamic_spread": True,
        "fire_prob": 0.12,
        "smoke_prob": 0.18,
        "capacity_mult": 1.0,
    },
    "Demo 2: Blocked East Wing Race": {
        "scenario": "edge_east_wing_blocked",
        "planner": "hybrid_full",
        "seed": 42,
        "dynamic_spread": False,
        "fire_prob": 0.08,
        "smoke_prob": 0.14,
        "capacity_mult": 1.0,
    },
    "Demo 3: Over-Capacity Crush": {
        "scenario": "edge_over_capacity",
        "planner": "hybrid_full",
        "seed": 42,
        "dynamic_spread": False,
        "fire_prob": 0.08,
        "smoke_prob": 0.14,
        "capacity_mult": 1.0,
    },
}


@st.cache_data
def _load_scenario_names() -> list[str]:
    return [p.stem for p in list_scenarios()]


def _run_simulation(
    scenario_spec: ScenarioSpec,
    planner: str,
    seed: int,
    manual_blocks: tuple[str, ...],
    capacity_mult: float,
    noise_std: float,
    sensor_tpr: float,
    sensor_fpr: float,
    enable_dynamic_spread: bool,
    fire_spread_prob: float,
    smoke_spread_prob: float,
) -> SimulationRunResult:
    sim = EvacuationSimulator(
        scenario_spec,
        planner=planner,  # type: ignore[arg-type]
        seed=seed,
        manual_blocked_edges=set(manual_blocks),
        capacity_multiplier=capacity_mult,
        travel_time_noise_std=noise_std,
        sensor_tpr=sensor_tpr,
        sensor_fpr=sensor_fpr,
        enable_dynamic_spread=enable_dynamic_spread,
        fire_spread_prob=fire_spread_prob,
        smoke_spread_prob=smoke_spread_prob,
    )
    return sim.run()


def _snapshot_agent_traces(campus: CampusGraph, snap: TickSnapshot) -> list[go.Scatter]:
    """Build heterogeneous agent scatter traces for a single TickSnapshot."""
    buckets: dict[str, tuple[list[float], list[float], list[str]]] = {
        "standard": ([], [], []),
        "mobility_impaired": ([], [], []),
        "slow_walker": ([], [], []),
        "fire_warden": ([], [], []),
        "evacuated": ([], [], []),
        "trapped": ([], [], []),
    }

    by_node: dict[str, list[tuple[str, str, str]]] = {}
    for aid, nid in snap.agent_positions.items():
        by_node.setdefault(nid, []).append(
            (aid, snap.agent_statuses[aid], snap.agent_roles.get(aid, "standard"))
        )

    for nid, alist in by_node.items():
        node = campus.nodes_by_id[nid]
        count = len(alist)
        for idx, (aid, status, role) in enumerate(alist):
            angle = (2 * math.pi * idx) / max(1, count)
            radius = 2.3 + 0.35 * (idx // 8)
            x = node.x + radius * math.cos(angle)
            y = node.y + radius * math.sin(angle)
            lbl = f"{aid} [{role}] ({status}) @ {nid} -> {snap.agent_exits.get(aid)}"
            key = status if status in ("evacuated", "trapped") else role
            if key not in buckets:
                key = "standard"
            buckets[key][0].append(x)
            buckets[key][1].append(y)
            buckets[key][2].append(lbl)

    styles = [
        ("standard", "Active: Standard", "#ffb703", "circle", 8),
        ("mobility_impaired", "Active: Mobility-Impaired", "#00b4d8", "diamond", 10),
        ("slow_walker", "Active: Slow Walker", "#fb8500", "square", 8),
        ("fire_warden", "Active: Fire Warden", "#d90429", "star", 12),
        ("evacuated", "Evacuated", "#06d6a0", "circle", 8),
        ("trapped", "Trapped", "#9d0208", "x", 10),
    ]
    traces: list[go.Scatter] = []
    for key, label, color, symbol, size in styles:
        xs, ys, txts = buckets[key]
        traces.append(
            go.Scatter(
                x=xs,
                y=ys,
                mode="markers",
                name=f"{label} ({len(xs)})",
                marker={"color": color, "symbol": symbol, "size": size, "line": {"width": 1, "color": "#023047"}},
                hovertext=txts,
                hoverinfo="text",
            )
        )
    return traces


def _snapshot_edge_traces(campus: CampusGraph, snap: TickSnapshot) -> list[go.Scatter]:
    """Build grouped corridor traces by status so Plotly animation frames have constant trace count."""
    blocked_set = set(snap.active_blockages)
    smoke_set = set(snap.active_smoke)
    thresh = campus.scenario.config.belief_block_threshold

    groups: dict[str, tuple[list[float | None], list[float | None], list[str]]] = {
        "open": ([], [], []),
        "active": ([], [], []),
        "congested": ([], [], []),
        "smoke": ([], [], []),
        "blocked": ([], [], []),
    }

    for edge in campus.scenario.edges:
        nu = campus.nodes_by_id[edge.u]
        nv = campus.nodes_by_id[edge.v]
        belief = snap.edge_beliefs.get(edge.id, edge.hazard_risk)
        load = snap.edge_loads.get(edge.id, 0)

        if edge.id in blocked_set:
            gkey, status_lbl = "blocked", "BLOCKED"
        elif edge.id in smoke_set or belief >= thresh:
            gkey, status_lbl = "smoke", "SMOKE / HIGH RISK"
        elif load >= edge.capacity:
            gkey, status_lbl = "congested", "CONGESTED"
        elif load > 0:
            gkey, status_lbl = "active", "ACTIVE"
        else:
            gkey, status_lbl = "open", "OPEN"

        hover_txt = (
            f"<b>{edge.id}</b> ({edge.kind})<br>"
            f"Status: {status_lbl}<br>"
            f"Load: {load}/{edge.capacity} | Base: {edge.base_travel_time:.1f}s<br>"
            f"Bayesian P(blocked): {belief:.2f}"
        )
        xs, ys, txts = groups[gkey]
        xs.extend([nu.x, nv.x, None])
        ys.extend([nu.y, nv.y, None])
        txts.extend([hover_txt, hover_txt, ""])

    edge_styles = [
        ("open", "Open Corridors", "#94a3b8", 2, "solid"),
        ("active", "Active Flow", "#3a86ff", 3, "solid"),
        ("congested", "Congested", "#7209b7", 4.5, "solid"),
        ("smoke", "Smoke / High Risk", "#f77f00", 4.5, "dot"),
        ("blocked", "Blocked / Fire", "#e63946", 5.5, "dash"),
    ]
    traces: list[go.Scatter] = []
    for gkey, name, color, width, dash in edge_styles:
        xs, ys, txts = groups[gkey]
        traces.append(
            go.Scatter(
                x=xs,
                y=ys,
                mode="lines",
                name=name,
                line={"color": color, "width": width, "dash": dash},
                hoverinfo="text",
                text=txts,
            )
        )
    return traces


def _campus_node_traces(campus: CampusGraph) -> list[go.Scatter]:
    node_styles = {
        "exit": ("#2a9d8f", "star", 18, "Exit"),
        "room": ("#1d3557", "square", 13, "Room / Building"),
        "stairs": ("#e9c46a", "diamond", 13, "Stairwell"),
        "corridor": ("#64748b", "circle", 10, "Corridor Hub"),
        "courtyard": ("#457b9d", "circle", 12, "Courtyard / Path"),
    }
    traces: list[go.Scatter] = []
    for ntype, (color, symbol, size, label) in node_styles.items():
        subset = [n for n in campus.scenario.nodes if n.node_type == ntype]
        if not subset:
            continue
        traces.append(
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
    return traces


def _build_animated_campus_figure(campus: CampusGraph, res: SimulationRunResult) -> go.Figure:
    """Build a Plotly figure with native Play/Pause animation frames across ticks."""
    snaps = res.snapshots
    step = max(1, len(snaps) // 35)
    frame_snaps = snaps[::step]
    if frame_snaps[-1].tick != snaps[-1].tick:
        frame_snaps.append(snaps[-1])

    node_traces = _campus_node_traces(campus)
    init_snap = frame_snaps[0]
    init_data = _snapshot_edge_traces(campus, init_snap) + node_traces + _snapshot_agent_traces(campus, init_snap)

    frames = []
    slider_steps = []
    for snap in frame_snaps:
        fname = f"t{snap.tick}"
        fdata = _snapshot_edge_traces(campus, snap) + node_traces + _snapshot_agent_traces(campus, snap)
        frames.append(
            go.Frame(
                data=fdata,
                name=fname,
                layout={"title": f"{campus.scenario.title} — Tick {snap.tick} (t = {snap.time_sec:.0f}s) | Evacuated {snap.evacuated_count}"},
            )
        )
        slider_steps.append(
            {
                "args": [[fname], {"frame": {"duration": 350, "redraw": True}, "mode": "immediate"}],
                "label": f"{snap.tick}",
                "method": "animate",
            }
        )

    fig = go.Figure(data=init_data, frames=frames)
    fig.update_layout(
        title=f"{campus.scenario.title} — Tick {init_snap.tick} (t = {init_snap.time_sec:.0f}s)",
        xaxis={"title": "Campus X (meters)", "showgrid": True, "zeroline": False},
        yaxis={"title": "Campus Y (meters)", "showgrid": True, "zeroline": False, "scaleanchor": "x", "scaleratio": 1},
        height=580,
        margin={"l": 20, "r": 20, "t": 55, "b": 40},
        legend={"orientation": "h", "yanchor": "top", "y": -0.22, "x": 0},
        updatemenus=[
            {
                "type": "buttons",
                "showactive": False,
                "x": 0.0,
                "y": 1.13,
                "xanchor": "left",
                "direction": "left",
                "buttons": [
                    {
                        "label": "▶ Play",
                        "method": "animate",
                        "args": [None, {"frame": {"duration": 450, "redraw": True}, "fromcurrent": True}],
                    },
                    {
                        "label": "⏸ Pause",
                        "method": "animate",
                        "args": [[None], {"frame": {"duration": 0, "redraw": False}, "mode": "immediate"}],
                    },
                ],
            }
        ],
        sliders=[
            {
                "active": 0,
                "currentvalue": {"prefix": "Tick: "},
                "pad": {"t": 35},
                "steps": slider_steps,
            }
        ],
    )
    return fig


def _build_static_snapshot_figure(
    campus: CampusGraph,
    res: SimulationRunResult,
    tick_idx: int,
    title_prefix: str = "",
    height: int = 440,
) -> go.Figure:
    snap = res.snapshots[min(tick_idx, len(res.snapshots) - 1)]
    data = _snapshot_edge_traces(campus, snap) + _campus_node_traces(campus) + _snapshot_agent_traces(campus, snap)
    fig = go.Figure(data=data)
    fig.update_layout(
        title=f"{title_prefix}Tick {snap.tick} (t={snap.time_sec:.0f}s) | Evac: {snap.evacuated_count}/{res.metrics.total_agents}",
        xaxis={"title": "X (m)", "showgrid": True, "zeroline": False},
        yaxis={"title": "Y (m)", "showgrid": True, "zeroline": False, "scaleanchor": "x", "scaleratio": 1},
        height=height,
        margin={"l": 15, "r": 15, "t": 45, "b": 20},
        showlegend=False,
    )
    return fig


def _build_heatmap_figure(campus: CampusGraph, res: SimulationRunResult, mode: str = "danger") -> go.Figure:
    """Render a peak corridor Danger or Congestion heatmap over the campus graph."""
    scores = res.edge_danger_heatmap if mode == "danger" else res.edge_congestion_heatmap
    title = (
        "Peak Hazard & Danger Intensity Heatmap (0 = Safe, 1 = Fire/Blockage)"
        if mode == "danger"
        else "Peak Corridor Congestion Heatmap (Load / Capacity Ratio)"
    )
    fig = go.Figure()
    for edge in campus.scenario.edges:
        nu = campus.nodes_by_id[edge.u]
        nv = campus.nodes_by_id[edge.v]
        val = min(1.0, scores.get(edge.id, 0.0))
        if val >= 0.8:
            color, width = "#d00000", 7
        elif val >= 0.5:
            color, width = "#f77f00", 5.5
        elif val >= 0.25:
            color, width = "#fcbf49", 4
        else:
            color, width = "#2a9d8f", 2.5
        hover = f"<b>{edge.id}</b> ({edge.kind})<br>Peak {mode}: {val:.2f}"
        fig.add_trace(
            go.Scatter(
                x=[nu.x, nv.x, None],
                y=[nu.y, nv.y, None],
                mode="lines",
                line={"color": color, "width": width},
                hoverinfo="text",
                text=[hover, hover, ""],
                showlegend=False,
            )
        )
    for tr in _campus_node_traces(campus):
        fig.add_trace(tr)
    fig.update_layout(
        title=title,
        xaxis={"title": "Campus X (m)", "showgrid": True, "zeroline": False},
        yaxis={"title": "Campus Y (m)", "showgrid": True, "zeroline": False, "scaleanchor": "x", "scaleratio": 1},
        height=480,
        margin={"l": 20, "r": 20, "t": 50, "b": 20},
    )
    return fig


def main() -> None:
    st.title("🚨 A03: Multi-Agent Campus Emergency Routing Simulator")
    st.caption(
        "UMT School of AI — Intro to AI (CCP) | 100% Offline | "
        "PEAS Agents • A* Search • AC-3 / OR-Tools CSP • Bayesian Beliefs • MDP Value Iteration • Logic/KR Rules • SimPy"
    )

    scenario_names = _load_scenario_names()
    has_custom = "custom_scenario_json" in st.session_state
    available_names = (["[Custom Edited Scenario]"] + scenario_names) if has_custom else scenario_names

    with st.sidebar:
        st.header("🎬 Viva Demo Mode")
        preset_name = st.selectbox("One-Click Demo Preset", list(DEMO_PRESETS.keys()), index=0)
        preset = DEMO_PRESETS[preset_name]

        st.header("Simulation Controls")
        default_sc = str(preset.get("scenario", "umt_main_campus"))
        sc_idx = available_names.index(default_sc) if default_sc in available_names else 0
        scenario_choice = st.selectbox("Campus Scenario", available_names, index=sc_idx)

        if scenario_choice == "[Custom Edited Scenario]" and has_custom:
            sc = ScenarioSpec.model_validate(json.loads(st.session_state["custom_scenario_json"]))
        else:
            sc = load_scenario(scenario_choice)
        campus = CampusGraph(sc)
        st.info(sc.description)

        default_planner = str(preset.get("planner", "hybrid_full"))
        planner = st.selectbox("Active Planner", ALL_PLANNERS, index=ALL_PLANNERS.index(default_planner))
        seed = st.number_input("Random Seed", min_value=0, max_value=99999, value=int(preset.get("seed", 42)), step=1)

        st.subheader("🔥 Live Hazard & Fire Spread")
        manual_blocks = st.multiselect(
            "Inject corridor blockages live",
            options=[e.id for e in sc.edges],
            default=[],
        )
        enable_spread = st.checkbox(
            "Enable probabilistic fire/smoke spread",
            value=bool(preset.get("dynamic_spread", sc.config.enable_dynamic_spread)),
        )
        fire_prob = st.slider("Fire escalation prob/tick", 0.0, 0.40, float(preset.get("fire_prob", sc.config.fire_spread_prob)), 0.02)
        smoke_prob = st.slider("Smoke spread prob/tick", 0.0, 0.40, float(preset.get("smoke_prob", sc.config.smoke_spread_prob)), 0.02)

        st.subheader("⚙️ Capacity & Sensor Noise")
        capacity_mult = st.slider("Capacity Multiplier", 0.5, 1.5, float(preset.get("capacity_mult", 1.0)), 0.1)
        noise_std = st.slider("Travel-Time Uncertainty (σ)", 0.0, 0.5, float(sc.config.travel_time_noise_std), 0.02)
        sensor_tpr = st.slider("Sensor True Positive Rate", 0.55, 0.99, float(sc.config.sensor.true_positive_rate), 0.02)
        sensor_fpr = st.slider("Sensor False Positive Rate", 0.01, 0.30, float(sc.config.sensor.false_positive_rate), 0.01)

        st.subheader("🗣️ Optional Offline Narrator")
        ollama_url = st.text_input("Local Ollama URL (optional, leave blank for template)", value="")

    res = _run_simulation(
        sc, planner, int(seed), tuple(manual_blocks), capacity_mult, noise_std, sensor_tpr, sensor_fpr,
        enable_spread, fire_prob, smoke_prob,
    )
    baseline_res = (
        res
        if planner == "shortest_path_baseline"
        else _run_simulation(
            sc, "shortest_path_baseline", int(seed), tuple(manual_blocks), capacity_mult, noise_std, sensor_tpr, sensor_fpr,
            enable_spread, fire_prob, smoke_prob,
        )
    )
    m = res.metrics

    tab_live, tab_race, tab_compare, tab_ai, tab_editor = st.tabs(
        [
            "🗺️ Animated Map & Rules",
            "🏁 Planner Race",
            "📊 Benchmark & Export",
            "🧠 AI Inspector",
            "🛠️ Scenario Editor",
        ]
    )

    with tab_live:
        c1, c2, c3, c4, c5, c6 = st.columns(6)
        c1.metric("Evacuated", f"{m.evacuated_agents}/{m.total_agents}", f"{m.evacuation_rate_pct:.1f}%")
        c2.metric("Makespan", f"{m.completion_time_sec:.0f}s", f"Avg {m.avg_travel_time_sec:.1f}s")
        c3.metric("Congestion Waits", str(m.congestion_wait_events))
        c4.metric("Exit Cap Violations", str(m.capacity_violations))
        c5.metric("Hazard Exposures", str(m.hazard_exposures))
        c6.metric("Safety/Access Rules", f"{m.accessibility_compliance_pct:.0f}%", f"{m.rule_blocks_applied} blocks")

        view_mode = st.radio(
            "Map View Mode",
            ["Animated Playback (Play/Pause)", "Danger Heatmap", "Congestion Heatmap"],
            horizontal=True,
        )
        if view_mode == "Animated Playback (Play/Pause)":
            st.plotly_chart(_build_animated_campus_figure(campus, res), width="stretch")
        elif view_mode == "Danger Heatmap":
            st.plotly_chart(_build_heatmap_figure(campus, res, mode="danger"), width="stretch")
        else:
            st.plotly_chart(_build_heatmap_figure(campus, res, mode="congestion"), width="stretch")

        b_col, e_col = st.columns([1, 1])
        with b_col:
            st.subheader("🗣️ Plain-English Emergency Briefing")
            briefing = generate_briefing(res, baseline_res=baseline_res, ollama_url=ollama_url)
            st.markdown(briefing.text)
            st.caption(f"Narrator mode: {briefing.mode} ({briefing.note})")

            st.subheader("Dynamic Hazard & Spread Log")
            all_events = [ev for s in res.snapshots for ev in s.events]
            if all_events:
                for ev in all_events[:14]:
                    st.write(f"- {ev}")
            else:
                st.write("No dynamic hazard events triggered.")

        with e_col:
            st.subheader("⚖️ Explain This Route (Forward-Chaining Safety Rules)")
            agent_labels = [f"{a.agent_id} ({a.role} @ {a.start_node})" for a in res.agents]
            default_agent_idx = next(
                (i for i, a in enumerate(res.agents) if a.role == "mobility_impaired"), 0
            )
            chosen_lbl = st.selectbox("Select an evacuee to explain", agent_labels, index=default_agent_idx)
            chosen_aid = chosen_lbl.split(" ")[0]
            exp = res.route_explanations.get(chosen_aid)
            if exp is not None:
                st.success(exp.summary_text)
                if exp.fired_rules:
                    st.dataframe(
                        pd.DataFrame(
                            [
                                {
                                    "Rule": fr.rule_id,
                                    "Severity": fr.severity,
                                    "Target": fr.target_id,
                                    "Reason": fr.explanation,
                                }
                                for fr in exp.fired_rules
                            ]
                        ),
                        hide_index=True,
                        width="stretch",
                    )
                else:
                    st.write("No special safety rules restricted this agent's route.")

    with tab_race:
        st.subheader("🏁 Side-by-Side Planner Race (Same Seed & Identical Fire Spread)")
        rc1, rc2 = st.columns(2)
        left_planner = rc1.selectbox("Left Planner (Baseline)", ALL_PLANNERS, index=0, key="race_left")
        right_planner = rc2.selectbox("Right Planner (Challenger)", ALL_PLANNERS, index=ALL_PLANNERS.index("hybrid_full"), key="race_right")

        left_res = _run_simulation(
            sc, left_planner, int(seed), tuple(manual_blocks), capacity_mult, noise_std, sensor_tpr, sensor_fpr,
            enable_spread, fire_prob, smoke_prob,
        )
        right_res = _run_simulation(
            sc, right_planner, int(seed), tuple(manual_blocks), capacity_mult, noise_std, sensor_tpr, sensor_fpr,
            enable_spread, fire_prob, smoke_prob,
        )
        lm, rm = left_res.metrics, right_res.metrics

        d1, d2, d3, d4, d5 = st.columns(5)
        d1.metric("Makespan (Right vs Left)", f"{rm.completion_time_sec:.0f}s", f"{rm.completion_time_sec - lm.completion_time_sec:+.0f}s", delta_color="inverse")
        d2.metric("Evacuated %", f"{rm.evacuation_rate_pct:.1f}%", f"{rm.evacuation_rate_pct - lm.evacuation_rate_pct:+.1f}%")
        d3.metric("Congestion Waits", str(rm.congestion_wait_events), f"{rm.congestion_wait_events - lm.congestion_wait_events:+d}", delta_color="inverse")
        d4.metric("Hazard Exposures", str(rm.hazard_exposures), f"{rm.hazard_exposures - lm.hazard_exposures:+d}", delta_color="inverse")
        d5.metric("Cap Violations", str(rm.capacity_violations), f"{rm.capacity_violations - lm.capacity_violations:+d}", delta_color="inverse")

        max_race_tick = max(len(left_res.snapshots), len(right_res.snapshots)) - 1
        race_tick = st.slider("Synchronized Race Tick", 0, max(0, max_race_tick), max(0, max_race_tick), key="race_slider")

        mc1, mc2 = st.columns(2)
        with mc1:
            st.plotly_chart(_build_static_snapshot_figure(campus, left_res, race_tick, f"{left_planner} — "), width="stretch")
        with mc2:
            st.plotly_chart(_build_static_snapshot_figure(campus, right_res, race_tick, f"{right_planner} — "), width="stretch")

    with tab_compare:
        st.subheader("📊 Live 5-Planner Benchmark & Report Export")
        all_runs = [
            _run_simulation(
                sc, p, int(seed), tuple(manual_blocks), capacity_mult, noise_std, sensor_tpr, sensor_fpr,
                enable_spread, fire_prob, smoke_prob,
            )
            for p in ALL_PLANNERS
        ]
        all_metrics = [r.metrics for r in all_runs]
        df_comp = pd.DataFrame(
            [
                {
                    "Planner": rm.planner,
                    "Evac %": rm.evacuation_rate_pct,
                    "Makespan (s)": rm.completion_time_sec,
                    "Avg Travel (s)": rm.avg_travel_time_sec,
                    "Waits": rm.congestion_wait_events,
                    "Cap Violations": rm.capacity_violations,
                    "Hazard Exposures": rm.hazard_exposures,
                    "Compliance %": rm.accessibility_compliance_pct,
                    "Replans": rm.replans,
                    "Runtime (ms)": rm.planner_runtime_ms,
                }
                for rm in all_metrics
            ]
        )
        st.dataframe(df_comp, hide_index=True, width="stretch")

        ch1, ch2 = st.columns(2)
        with ch1:
            fig_time = go.Figure(
                data=[
                    go.Bar(name="Makespan (s)", x=df_comp["Planner"], y=df_comp["Makespan (s)"], marker_color="#3a86ff"),
                    go.Bar(name="Avg Travel (s)", x=df_comp["Planner"], y=df_comp["Avg Travel (s)"], marker_color="#06d6a0"),
                ]
            )
            fig_time.update_layout(title="Evacuation Time (Lower is Better)", barmode="group", height=350)
            st.plotly_chart(fig_time, width="stretch")
        with ch2:
            fig_risk = go.Figure(
                data=[
                    go.Bar(name="Congestion Waits", x=df_comp["Planner"], y=df_comp["Waits"], marker_color="#7209b7"),
                    go.Bar(name="Hazard Exposures", x=df_comp["Planner"], y=df_comp["Hazard Exposures"], marker_color="#e63946"),
                    go.Bar(name="Cap Violations", x=df_comp["Planner"], y=df_comp["Cap Violations"], marker_color="#f77f00"),
                ]
            )
            fig_risk.update_layout(title="Congestion, Hazard & Capacity Metrics", barmode="group", height=350)
            st.plotly_chart(fig_risk, width="stretch")

        st.subheader("📥 Export Run Evidence Report")
        rep_brief = generate_briefing(res, baseline_res=all_runs[0], ollama_url=ollama_url).text
        dl1, dl2, dl3, dl4 = st.columns(4)
        dl1.download_button("Download HTML Report", build_html_report(res, all_metrics, rep_brief), f"{sc.name}_report.html", "text/html")
        dl2.download_button("Download Markdown", build_markdown_report(res, all_metrics, rep_brief), f"{sc.name}_report.md", "text/markdown")
        dl3.download_button("Download CSV Metrics", metrics_to_csv(all_metrics), f"{sc.name}_metrics.csv", "text/csv")
        dl4.download_button("Download JSON Metrics", metrics_to_json(all_metrics), f"{sc.name}_metrics.json", "application/json")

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
            width="stretch",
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
            width="stretch",
        )

        st.subheader("3. MDP Value Iteration Convergence & Bayesian Edge Beliefs")
        mdp_res = solve_campus_mdp(campus, edge_beliefs=res.final_beliefs, hard_blocked_edges=set(manual_blocks))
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
                title=f"MDP Bellman Residual (Converged={mdp_res.converged} in {mdp_res.iterations} iters)",
                xaxis_title="Iteration",
                yaxis_title="max |V_{k+1}(s) - V_k(s)|",
                yaxis_type="log",
                height=310,
            )
            st.plotly_chart(fig_mdp, width="stretch")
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
                width="stretch",
            )

        st.subheader("4. SimPy Discrete-Event Queue Simulation (Continuous Time)")
        simpy_rows = []
        for strat in ("baseline", "csp_balanced"):
            sr = run_simpy_evacuation(
                campus, strategy=strat, seed=int(seed), capacity_multiplier=capacity_mult, blocked_edges=set(manual_blocks)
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
        st.dataframe(pd.DataFrame(simpy_rows), hide_index=True, width="stretch")

    with tab_editor:
        st.subheader("🛠️ In-App Scenario Editor (Edit, Validate, Apply Live, or Export JSON)")
        uploaded = st.file_uploader("Upload a Scenario JSON file (optional)", type=["json"])
        if uploaded is not None:
            raw_json_str = uploaded.read().decode("utf-8")
            editor_source = ("upload", raw_json_str)
        else:
            raw_json_str = json.dumps(sc.model_dump(), indent=2)
            editor_source = ("scenario", scenario_choice)

        base_dict = json.loads(raw_json_str)
        if (
            st.session_state.get("_scenario_editor_source") != editor_source
            or "scenario_json_editor" not in st.session_state
        ):
            st.session_state["scenario_json_editor"] = raw_json_str
            for reset_key in list(st.session_state.keys()):
                if reset_key.startswith("ed_cap_") or reset_key in {
                    "ed_grp_name", "ed_grp_node", "ed_grp_cnt", "ed_grp_role"
                }:
                    del st.session_state[reset_key]
            st.session_state["_scenario_editor_source"] = editor_source
            st.session_state["_scenario_editor_quick"] = {
                "caps": {n["id"]: int(n["exit_capacity"]) for n in base_dict["nodes"] if n["node_type"] == "exit"},
                "group": None,
            }

        st.markdown("**Quick Edit: Exit Capacities**")
        exit_nodes = [n for n in base_dict["nodes"] if n["node_type"] == "exit"]
        ex_cols = st.columns(max(1, len(exit_nodes)))
        caps = {}
        previous_quick = st.session_state["_scenario_editor_quick"]
        for idx, enode in enumerate(exit_nodes):
            caps[enode["id"]] = int(
                ex_cols[idx].number_input(
                    f"{enode['id']} cap",
                    min_value=1,
                    max_value=200,
                    value=int(previous_quick["caps"][enode["id"]]),
                    key=f"ed_cap_{enode['id']}",
                )
            )

        st.markdown("**Quick Edit: Add an Agent Group**")
        ag1, ag2, ag3, ag4 = st.columns(4)
        new_grp_name = ag1.text_input("Group Name", value="Extra_Group", key="ed_grp_name")
        new_grp_node = ag2.selectbox("Start Node", [n["id"] for n in base_dict["nodes"] if n["node_type"] != "exit"], key="ed_grp_node")
        new_grp_count = int(ag3.number_input("Count (0 = don't add)", min_value=0, max_value=50, value=0, key="ed_grp_cnt"))
        new_grp_role = ag4.selectbox("Role", ["standard", "mobility_impaired", "slow_walker", "fire_warden"], key="ed_grp_role")
        new_group = None
        if new_grp_count > 0:
            new_group = {
                "group_name": new_grp_name,
                "start_node": new_grp_node,
                "count": new_grp_count,
                "speed_factor": 1.0,
                "role": new_grp_role,
            }

        current_quick = {"caps": caps, "group": new_group}
        if current_quick != previous_quick:
            try:
                editor_data = json.loads(st.session_state["scenario_json_editor"])
                changed_caps = {
                    key: value for key, value in caps.items()
                    if value != previous_quick["caps"].get(key)
                }
                found_exits = set()
                for node in editor_data["nodes"]:
                    if node.get("node_type") == "exit" and node.get("id") in changed_caps:
                        node["exit_capacity"] = changed_caps[node["id"]]
                        found_exits.add(node["id"])
                if found_exits != set(changed_caps):
                    raise ValueError("The edited exit is missing from the scenario JSON.")
                if new_group != previous_quick["group"]:
                    groups = editor_data["agent_groups"]
                    if previous_quick["group"] is not None:
                        matches = [
                            i for i, group in enumerate(groups)
                            if group == previous_quick["group"]
                        ]
                        if not matches:
                            raise ValueError("The added group was changed directly in the scenario JSON.")
                        groups.pop(matches[-1])
                    if new_group is not None:
                        groups.append(new_group)
                st.session_state["scenario_json_editor"] = json.dumps(editor_data, indent=2)
                st.session_state["_scenario_editor_quick"] = current_quick
                st.session_state.pop("_scenario_editor_sync_error", None)
            except (ValueError, TypeError, KeyError, AttributeError) as exc:
                st.session_state["_scenario_editor_sync_error"] = (
                    f"Quick edit could not update the scenario JSON: {exc}"
                )

        edited_text = st.text_area(
            "Scenario JSON (full editable specification)",
            height=300,
            key="scenario_json_editor",
        )
        sync_error = st.session_state.get("_scenario_editor_sync_error")
        if sync_error:
            st.error(sync_error + " Correct the JSON or change the quick edit again before applying.")

        eb1, eb2, eb3 = st.columns(3)
        if eb1.button("✅ Validate Scenario JSON"):
            try:
                if sync_error:
                    raise ValueError(sync_error)
                validated = ScenarioSpec.model_validate(json.loads(edited_text))
                cg_v = CampusGraph(validated)
                st.success(
                    f"Valid! {len(validated.nodes)} nodes, {len(validated.edges)} edges, "
                    f"{sum(g.count for g in validated.agent_groups)} agents, connected={cg_v.is_connected()}, "
                    "A* admissibility verified."
                )
            except (ValidationError, ValueError, json.JSONDecodeError) as exc:
                st.error(f"Validation failed: {exc}")

        if eb2.button("🚀 Apply to Live Simulator"):
            try:
                if sync_error:
                    raise ValueError(sync_error)
                validated = ScenarioSpec.model_validate(json.loads(edited_text))
                CampusGraph(validated)
                st.session_state["custom_scenario_json"] = edited_text
                st.session_state["_scenario_editor_applied"] = True
            except (ValidationError, ValueError, json.JSONDecodeError) as exc:
                st.error(f"Validation failed: {exc}")
            else:
                st.rerun()

        if st.session_state.get("_scenario_editor_applied"):
            st.success("Applied! Select '[Custom Edited Scenario]' in the sidebar to run it across all tabs.")

        eb3.download_button(
            "💾 Download Scenario JSON",
            data=edited_text,
            file_name=f"{base_dict.get('name', 'custom_scenario')}.json",
            mime="application/json",
        )


if __name__ == "__main__":
    main()
