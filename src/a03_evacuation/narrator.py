"""Course Topic 6 (Optional Component): Offline Local LLM Narrator via Ollama with Graceful Fallback."""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from dataclasses import dataclass

from a03_evacuation.simulator import SimulationRunResult


@dataclass
class BriefingResult:
    """Plain-English evacuation briefing and provenance metadata."""

    text: str
    mode: str  # "ollama_local" | "classical_template"
    model_used: str
    note: str


def _build_classical_briefing(
    res: SimulationRunResult,
    baseline_res: SimulationRunResult | None = None,
) -> str:
    m = res.metrics
    lines = [
        f"Emergency Evacuation Briefing — Scenario '{m.scenario}' ({m.planner}, seed={m.seed}):",
        (
            f"- Outcome: {m.evacuated_agents}/{m.total_agents} evacuees safely exited "
            f"({m.evacuation_rate_pct:.1f}%) in {m.completion_time_sec:.0f}s "
            f"(avg travel {m.avg_travel_time_sec:.1f}s, {m.trapped_agents} trapped)."
        ),
        (
            f"- Safety & Capacity: {m.capacity_violations} exit capacity violation(s), "
            f"{m.hazard_exposures} hazard exposure(s), {m.congestion_wait_events} queue wait event(s), "
            f"and {m.accessibility_compliance_pct:.1f}% accessibility/elevator safety compliance."
        ),
        (
            f"- Adaptive Replanning: {m.replans} dynamic replan(s) executed "
            f"({m.replan_success_rate_pct:.1f}% success), with {m.rule_blocks_applied} "
            "forward-chaining safety rule constraint applications."
        ),
    ]

    if baseline_res is not None:
        bm = baseline_res.metrics
        time_diff = bm.completion_time_sec - m.completion_time_sec
        haz_diff = bm.hazard_exposures - m.hazard_exposures
        wait_diff = bm.congestion_wait_events - m.congestion_wait_events
        lines.append(
            f"- vs. Shortest-Path Baseline: {time_diff:+.0f}s makespan saved, "
            f"{haz_diff:+d} fewer hazard exposures, {wait_diff:+d} fewer queue waits, "
            f"and {bm.capacity_violations - m.capacity_violations:+d} fewer exit capacity violations."
        )

    for exp in res.route_explanations.values():
        if exp.role == "mobility_impaired" and exp.fired_rules:
            lines.append(f"- Sample Rule Explanation: {exp.summary_text}")
            break

    return "\n".join(lines)


def generate_briefing(
    res: SimulationRunResult,
    baseline_res: SimulationRunResult | None = None,
    ollama_url: str | None = None,
    model: str = "llama3.2",
    timeout_sec: float = 3.0,
) -> BriefingResult:
    """Generate a plain-English briefing via local Ollama if available, else classical template."""
    classical = _build_classical_briefing(res, baseline_res)
    url = (ollama_url if ollama_url is not None else os.environ.get("A03_LOCAL_OLLAMA_URL", "")).strip()

    if not url:
        return BriefingResult(
            text=classical,
            mode="classical_template",
            model_used="deterministic-template",
            note="Running 100% offline with classical template narrator (no local Ollama URL configured).",
        )

    endpoint = url.rstrip("/") + "/api/generate"
    prompt = (
        "Summarize this campus emergency evacuation simulation in 4 concise bullet points for a "
        "safety officer. Stick strictly to the provided verified numbers and rules:\n\n"
        + classical
    )
    payload = json.dumps({"model": model, "prompt": prompt, "stream": False}).encode("utf-8")
    req = urllib.request.Request(
        endpoint,
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )

    try:
        with urllib.request.urlopen(req, timeout=timeout_sec) as resp:
            body = json.loads(resp.read().decode("utf-8"))
            text = str(body.get("response", "")).strip()
            if text:
                return BriefingResult(
                    text=text,
                    mode="ollama_local",
                    model_used=model,
                    note=f"Generated offline via local Ollama at {url}.",
                )
    except (urllib.error.URLError, TimeoutError, ValueError, OSError) as exc:
        return BriefingResult(
            text=classical,
            mode="classical_template",
            model_used="deterministic-template",
            note=f"Local Ollama unreachable ({exc.__class__.__name__}); fell back cleanly to classical template.",
        )

    return BriefingResult(
        text=classical,
        mode="classical_template",
        model_used="deterministic-template",
        note="Empty response from local Ollama; fell back cleanly to classical template.",
    )
