"""Export structured run & comparison reports in JSON, CSV, Markdown, and HTML formats."""

from __future__ import annotations

import csv
import html
import io
import json
from typing import Sequence

from a03_evacuation.models import EvaluationMetrics
from a03_evacuation.simulator import SimulationRunResult


def metrics_to_json(metrics: Sequence[EvaluationMetrics]) -> str:
    return json.dumps([m.model_dump() for m in metrics], indent=2) + "\n"


def metrics_to_csv(metrics: Sequence[EvaluationMetrics]) -> str:
    if not metrics:
        return ""
    buf = io.StringIO()
    fields = list(metrics[0].model_dump().keys())
    writer = csv.DictWriter(buf, fieldnames=fields)
    writer.writeheader()
    for m in metrics:
        writer.writerow(m.model_dump())
    return buf.getvalue()


def build_markdown_report(
    primary_run: SimulationRunResult,
    comparison_metrics: Sequence[EvaluationMetrics] | None = None,
    briefing_text: str = "",
) -> str:
    m = primary_run.metrics
    rows = list(comparison_metrics) if comparison_metrics else [m]
    lines = [
        f"# A03 Evacuation Run Report — `{m.scenario}`",
        "",
        f"- **Primary Planner:** `{m.planner}` | **Seed:** `{m.seed}`",
        f"- **Evacuated:** {m.evacuated_agents}/{m.total_agents} ({m.evacuation_rate_pct:.1f}%) | **Trapped:** {m.trapped_agents}",
        f"- **Makespan:** {m.completion_time_sec:.1f}s | **Avg Travel:** {m.avg_travel_time_sec:.1f}s | **Accessibility Compliance:** {m.accessibility_compliance_pct:.1f}%",
        "",
    ]
    if briefing_text:
        lines.extend(["## Executive Briefing", "", briefing_text, ""])

    lines.extend([
        "## Planner Comparison Metrics",
        "",
        "| Planner | Evac % | Makespan (s) | Avg Travel (s) | Waits | Cap Viol | Hazards | Replans | Compliance % | Runtime (ms) |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ])
    for r in rows:
        lines.append(
            f"| `{r.planner}` | {r.evacuation_rate_pct:.1f}% | {r.completion_time_sec:.1f} | "
            f"{r.avg_travel_time_sec:.1f} | {r.congestion_wait_events} | {r.capacity_violations} | "
            f"{r.hazard_exposures} | {r.replans} | {r.accessibility_compliance_pct:.1f}% | {r.planner_runtime_ms:.2f} |"
        )

    lines.extend(["", "## Sample Forward-Chaining Route Explanations", ""])
    shown = 0
    for exp in primary_run.route_explanations.values():
        if exp.fired_rules and shown < 5:
            lines.append(f"- **{exp.agent_id} ({exp.role}):** {exp.summary_text}")
            shown += 1
    if shown == 0:
        lines.append("- No safety rule restrictions were triggered in this run.")

    lines.append("")
    return "\n".join(lines)


def build_html_report(
    primary_run: SimulationRunResult,
    comparison_metrics: Sequence[EvaluationMetrics] | None = None,
    briefing_text: str = "",
) -> str:
    m = primary_run.metrics
    rows = list(comparison_metrics) if comparison_metrics else [m]

    tr_html = []
    for r in rows:
        tr_html.append(
            "<tr>"
            f"<td><code>{html.escape(r.planner)}</code></td>"
            f"<td>{r.evacuation_rate_pct:.1f}%</td>"
            f"<td>{r.completion_time_sec:.1f}</td>"
            f"<td>{r.avg_travel_time_sec:.1f}</td>"
            f"<td>{r.congestion_wait_events}</td>"
            f"<td>{r.capacity_violations}</td>"
            f"<td>{r.hazard_exposures}</td>"
            f"<td>{r.replans}</td>"
            f"<td>{r.accessibility_compliance_pct:.1f}%</td>"
            f"<td>{r.planner_runtime_ms:.2f}</td>"
            "</tr>"
        )

    exp_items = []
    for exp in list(primary_run.route_explanations.values())[:6]:
        exp_items.append(f"<li><b>{html.escape(exp.agent_id)} ({html.escape(exp.role)})</b>: {html.escape(exp.summary_text)}</li>")

    brief_html = f"<pre>{html.escape(briefing_text)}</pre>" if briefing_text else ""

    return (
        "<!DOCTYPE html>\n<html lang='en'>\n<head>\n<meta charset='utf-8'>\n"
        f"<title>A03 Evacuation Report — {html.escape(m.scenario)}</title>\n"
        "<style>"
        "body{font-family:system-ui,Segoe UI,Arial,sans-serif;max-width:980px;margin:24px auto;padding:0 16px;color:#1e293b;}"
        "h1,h2{color:#0f172a;} table{border-collapse:collapse;width:100%;margin:16px 0;font-size:14px;}"
        "th,td{border:1px solid #cbd5e1;padding:8px 10px;text-align:right;} th:first-child,td:first-child{text-align:left;}"
        "th{background:#f1f5f9;} pre{background:#f8fafc;border:1px solid #e2e8f0;padding:12px;border-radius:6px;white-space:pre-wrap;}"
        "</style>\n</head>\n<body>\n"
        f"<h1>A03 Campus Emergency Routing — Run Report ({html.escape(m.scenario)})</h1>\n"
        f"<p><b>Primary Planner:</b> <code>{html.escape(m.planner)}</code> | <b>Seed:</b> {m.seed} | "
        f"<b>Evacuated:</b> {m.evacuated_agents}/{m.total_agents} ({m.evacuation_rate_pct:.1f}%) | "
        f"<b>Accessibility Compliance:</b> {m.accessibility_compliance_pct:.1f}%</p>\n"
        f"{brief_html}\n"
        "<h2>Planner Comparison</h2>\n"
        "<table><thead><tr><th>Planner</th><th>Evac %</th><th>Makespan (s)</th><th>Avg Travel (s)</th>"
        "<th>Waits</th><th>Cap Viol</th><th>Hazards</th><th>Replans</th><th>Compliance %</th><th>Runtime (ms)</th></tr></thead>"
        f"<tbody>{''.join(tr_html)}</tbody></table>\n"
        f"<h2>Route Safety Explanations</h2><ul>{''.join(exp_items)}</ul>\n"
        "</body>\n</html>\n"
    )
