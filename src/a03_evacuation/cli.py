"""Rich Click CLI for A03 Multi-Agent Campus Emergency Routing Simulator."""

from __future__ import annotations

import json
from pathlib import Path

import click
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from a03_evacuation.campus import CampusGraph, list_scenarios, load_scenario
from a03_evacuation.csp_ortools import compare_csp_solvers
from a03_evacuation.evaluation import evaluate_scenario
from a03_evacuation.narrator import generate_briefing
from a03_evacuation.reporting import (
    build_html_report,
    build_markdown_report,
    metrics_to_csv,
    metrics_to_json,
)
from a03_evacuation.search import compare_search_algorithms
from a03_evacuation.simpy_engine import run_simpy_evacuation
from a03_evacuation.simulator import ALL_PLANNERS, EvacuationSimulator

console = Console()


@click.group()
def main() -> None:
    """A03 Multi-Agent Campus Emergency Routing Simulator (100% offline)."""


@main.command()
@click.option("--scenario", default=None, help="Specific scenario name or JSON path (default: all).")
def validate(scenario: str | None) -> None:
    """Validate campus scenario JSON files and print NetworkX topology diagnostics."""
    paths = [Path(scenario)] if scenario and Path(scenario).exists() else (
        [scenario] if scenario else list_scenarios()
    )
    table = Table(title="Campus Scenario Validation")
    table.add_column("Scenario", style="cyan")
    table.add_column("Nodes", justify="right")
    table.add_column("Edges", justify="right")
    table.add_column("Exits", justify="right")
    table.add_column("Agents", justify="right")
    table.add_column("Events", justify="right")
    table.add_column("Connected", justify="center")
    table.add_column("Top Bottleneck (Betweenness)")

    for item in paths:
        sc = load_scenario(item)
        cg = CampusGraph(sc)
        bn_edge, bn_score = cg.bottleneck_edges(1)[0]
        table.add_row(
            sc.name,
            str(len(sc.nodes)),
            str(len(sc.edges)),
            str(len(cg.exit_ids)),
            str(sum(g.count for g in sc.agent_groups)),
            str(len(sc.hazard_events)),
            "Yes" if cg.is_connected() else "No",
            f"{bn_edge} ({bn_score:.3f})",
        )
    console.print(table)


@main.command()
@click.option("--scenario", default="umt_main_campus", show_default=True)
@click.option("--planner", type=click.Choice(ALL_PLANNERS), default="hybrid_full", show_default=True)
@click.option("--seed", default=42, type=int, show_default=True)
@click.option("--block", "blocked", multiple=True, help="Manual blocked edge ID (repeatable).")
@click.option("--capacity-mult", default=1.0, type=float, show_default=True)
@click.option("--dynamic-spread", is_flag=True, help="Enable probabilistic fire/smoke spread.")
def run(
    scenario: str,
    planner: str,
    seed: int,
    blocked: tuple[str, ...],
    capacity_mult: float,
    dynamic_spread: bool,
) -> None:
    """Run a single evacuation simulation and display detailed metrics & events."""
    sc = load_scenario(scenario)
    sim = EvacuationSimulator(
        sc,
        planner=planner,  # type: ignore[arg-type]
        seed=seed,
        manual_blocked_edges=set(blocked),
        capacity_multiplier=capacity_mult,
        enable_dynamic_spread=dynamic_spread if dynamic_spread else None,
    )
    res = sim.run()
    m = res.metrics

    summary = "\n".join([
        f"Scenario: [bold]{sc.title}[/bold] ({sc.name})",
        f"Planner: [cyan]{m.planner}[/cyan] | Seed: {m.seed} | Dynamic Fire Spread: {dynamic_spread}",
        f"Evacuated: [green]{m.evacuated_agents}/{m.total_agents}[/green] ({m.evacuation_rate_pct:.1f}%) | Trapped: {m.trapped_agents}",
        f"Completion Time: {m.completion_time_sec:.1f}s | Avg Travel: {m.avg_travel_time_sec:.1f}s | Max Travel: {m.max_travel_time_sec:.1f}s",
        f"Congestion Waits: {m.congestion_wait_events} | Exit Cap Violations: {m.capacity_violations} | Accessibility Compliance: {m.accessibility_compliance_pct:.1f}%",
        f"Hazard Exposures: {m.hazard_exposures} | Blocked Encounters: {m.blocked_encounters} | Rule Blocks Applied: {m.rule_blocks_applied}",
        f"Replans: {m.replans} (Success: {m.replan_success_rate_pct:.1f}%) | Nodes Expanded: {m.nodes_expanded} | Planner Time: {m.planner_runtime_ms:.2f}ms",
        f"Exit Arrivals: {res.exit_arrivals}",
    ])
    console.print(Panel(summary, title="Simulation Summary", expand=False))

    events = [ev for snap in res.snapshots for ev in snap.events]
    if events:
        console.print("[bold]Key Dynamic Events:[/bold]")
        for ev in events[:12]:
            console.print(f"  - {ev}")


@main.command()
@click.option("--scenario", default="umt_main_campus", show_default=True)
@click.option("--planner", type=click.Choice(ALL_PLANNERS), default="hybrid_full", show_default=True)
@click.option("--agent", "agent_id", default=None, help="Agent ID to explain (default: first mobility-impaired or A000).")
@click.option("--seed", default=42, type=int, show_default=True)
def explain(scenario: str, planner: str, agent_id: str | None, seed: int) -> None:
    """Explain WHY a specific agent's route was chosen via forward-chaining safety rules."""
    sc = load_scenario(scenario)
    res = EvacuationSimulator(sc, planner=planner, seed=seed).run()  # type: ignore[arg-type]
    base_res = EvacuationSimulator(sc, planner="shortest_path_baseline", seed=seed).run()

    if agent_id is None:
        mi = [a.agent_id for a in res.agents if a.role == "mobility_impaired"]
        agent_id = mi[0] if mi else res.agents[0].agent_id

    exp = res.route_explanations.get(agent_id)
    if exp is None:
        raise click.ClickException(f"Agent '{agent_id}' not found in scenario '{scenario}'.")

    console.print(Panel(exp.summary_text, title=f"Route Explanation: {exp.agent_id} ({exp.role})"))
    if exp.fired_rules:
        table = Table(title="Fired Forward-Chaining Safety Rules")
        table.add_column("Rule ID", style="cyan")
        table.add_column("Severity")
        table.add_column("Target")
        table.add_column("Explanation")
        for fr in exp.fired_rules[:12]:
            table.add_row(fr.rule_id, fr.severity, fr.target_id, fr.explanation)
        console.print(table)

    briefing = generate_briefing(res, baseline_res=base_res)
    console.print(Panel(briefing.text, title=f"Plain-English Briefing ({briefing.mode})", subtitle=briefing.note))


@main.command()
@click.option("--scenario", default="umt_main_campus", show_default=True)
@click.option("--planner", type=click.Choice(ALL_PLANNERS), default="hybrid_full", show_default=True)
@click.option("--seed", default=42, type=int, show_default=True)
@click.option("--format", "fmt", type=click.Choice(["html", "md", "csv", "json"]), default="html", show_default=True)
@click.option("--output", type=click.Path(), required=True, help="Output file path.")
def report(scenario: str, planner: str, seed: int, fmt: str, output: str) -> None:
    """Export a run comparison report in HTML, Markdown, CSV, or JSON format."""
    sc = load_scenario(scenario)
    primary = EvacuationSimulator(sc, planner=planner, seed=seed).run()  # type: ignore[arg-type]
    all_runs = [EvacuationSimulator(sc, planner=p, seed=seed).run() for p in ALL_PLANNERS]
    all_metrics = [r.metrics for r in all_runs]
    briefing = generate_briefing(primary, baseline_res=all_runs[0])

    if fmt == "json":
        content = metrics_to_json(all_metrics)
    elif fmt == "csv":
        content = metrics_to_csv(all_metrics)
    elif fmt == "md":
        content = build_markdown_report(primary, all_metrics, briefing.text)
    else:
        content = build_html_report(primary, all_metrics, briefing.text)

    out_path = Path(output)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(content, encoding="utf-8")
    console.print(f"[green]Exported {fmt.upper()} report to {out_path}[/green]")


@main.command()
@click.option("--scenario", default="umt_main_campus", help="Scenario name (ignored if --all is set).")
@click.option("--all", "run_all", is_flag=True, help="Evaluate across all built-in scenarios.")
@click.option("--seeds", default=5, type=int, show_default=True, help="Number of Monte Carlo seeds.")
@click.option("--base-seed", default=42, type=int, show_default=True)
@click.option("--export-json", default=None, type=click.Path(), help="Optional JSON output path.")
def evaluate(
    scenario: str,
    run_all: bool,
    seeds: int,
    base_seed: int,
    export_json: str | None,
) -> None:
    """Benchmark all planners vs shortest_path_baseline with Monte Carlo seeds."""
    seed_list = [base_seed + i for i in range(seeds)]
    targets = [load_scenario(p) for p in list_scenarios()] if run_all else [load_scenario(scenario)]
    all_exported: list[dict[str, object]] = []

    for sc in targets:
        _, agg = evaluate_scenario(sc, seeds=seed_list)
        table = Table(title=f"Evaluation: {sc.name} ({len(seed_list)}-seed Monte Carlo)")
        table.add_column("Planner", style="cyan")
        table.add_column("Evac %", justify="right")
        table.add_column("Makespan (s)", justify="right")
        table.add_column("Avg Time (s)", justify="right")
        table.add_column("Waits", justify="right")
        table.add_column("Cap Viol", justify="right")
        table.add_column("Hazards", justify="right")
        table.add_column("Replans", justify="right")
        table.add_column("Nodes", justify="right")
        table.add_column("ms", justify="right")

        for a in agg:
            table.add_row(
                a.planner,
                f"{a.evacuation_rate_pct:.1f}%",
                f"{a.completion_time_sec:.1f}±{a.completion_time_std:.1f}",
                f"{a.avg_travel_time_sec:.1f}",
                f"{a.congestion_wait_events:.1f}",
                f"{a.capacity_violations:.1f}",
                f"{a.hazard_exposures:.1f}",
                f"{a.replans:.1f}",
                f"{a.nodes_expanded:.0f}",
                f"{a.planner_runtime_ms:.1f}",
            )
            all_exported.append(a.__dict__)
        console.print(table)

    if export_json:
        Path(export_json).write_text(json.dumps(all_exported, indent=2) + "\n", encoding="utf-8")
        console.print(f"[green]Exported metrics to {export_json}[/green]")


@main.command("search-compare")
@click.option("--scenario", default="umt_main_campus", show_default=True)
@click.option("--start", default="AI_LAB", show_default=True, help="Start node ID.")
@click.option("--goal", default=None, help="Optional single target exit ID (default: any exit).")
def search_compare(scenario: str, start: str, goal: str | None) -> None:
    """Compare BFS, UCS, Greedy Best-First, and A* on the campus graph."""
    sc = load_scenario(scenario)
    cg = CampusGraph(sc)
    goals = [goal] if goal else cg.exit_ids
    results = compare_search_algorithms(cg, start, goals)

    table = Table(title=f"Search Comparison: {sc.name} ({start} -> {goals})")
    table.add_column("Algorithm", style="cyan")
    table.add_column("Found", justify="center")
    table.add_column("Path Cost (s)", justify="right")
    table.add_column("Hops", justify="right")
    table.add_column("Nodes Expanded", justify="right")
    table.add_column("Runtime (ms)", justify="right")
    table.add_column("Path")

    for r in results:
        table.add_row(
            r.algorithm,
            "Yes" if r.found else "No",
            f"{r.cost:.2f}" if r.found else "inf",
            str(max(0, len(r.path) - 1)),
            str(r.nodes_expanded),
            f"{r.runtime_ms:.3f}",
            " -> ".join(r.path),
        )
    console.print(table)


@main.command("csp-compare")
@click.option("--scenario", default="edge_over_capacity", show_default=True)
@click.option("--capacity-mult", default=1.0, type=float, show_default=True)
def csp_compare(scenario: str, capacity_mult: float) -> None:
    """Compare Custom AC-3/Backtracking CSP vs Google OR-Tools CP-SAT."""
    sc = load_scenario(scenario)
    cg = CampusGraph(sc)
    positions: dict[str, str] = {}
    idx = 0
    for grp in sc.agent_groups:
        for _ in range(grp.count):
            positions[f"A{idx:03d}"] = grp.start_node
            idx += 1

    results = compare_csp_solvers(cg, positions, capacity_multiplier=capacity_mult)
    table = Table(title=f"CSP Solver Comparison: {sc.name}")
    table.add_column("Solver", style="cyan")
    table.add_column("Feasible", justify="center")
    table.add_column("Total Cost (s)", justify="right")
    table.add_column("Cap Violations", justify="right")
    table.add_column("Backtracks", justify="right")
    table.add_column("Runtime (ms)", justify="right")
    table.add_column("Exit Loads")

    for r in results:
        table.add_row(
            r.solver,
            "Yes" if r.feasible else "No",
            f"{r.total_estimated_cost:.1f}",
            str(r.capacity_violations),
            str(r.backtracks),
            f"{r.runtime_ms:.2f}",
            str(r.exit_loads),
        )
    console.print(table)


@main.command("simpy-run")
@click.option("--scenario", default="edge_over_capacity", show_default=True)
@click.option("--seed", default=42, type=int, show_default=True)
def simpy_run(scenario: str, seed: int) -> None:
    """Run SimPy continuous-time discrete-event corridor queue comparison."""
    sc = load_scenario(scenario)
    cg = CampusGraph(sc)
    table = Table(title=f"SimPy Discrete-Event Queue Simulation: {sc.name} (seed={seed})")
    table.add_column("Strategy", style="cyan")
    table.add_column("Evacuated", justify="right")
    table.add_column("Makespan (s)", justify="right")
    table.add_column("Avg Travel (s)", justify="right")
    table.add_column("Avg Queue Wait (s)", justify="right")
    table.add_column("Max Queue Wait (s)", justify="right")
    table.add_column("Exit Throughput")

    for strat in ("baseline", "csp_balanced"):
        r = run_simpy_evacuation(cg, strategy=strat, seed=seed)
        table.add_row(
            r.strategy,
            f"{r.evacuated_agents}/{r.total_agents}",
            f"{r.makespan_sec:.1f}",
            f"{r.avg_travel_time_sec:.1f}",
            f"{r.avg_queue_wait_sec:.1f}",
            f"{r.max_queue_wait_sec:.1f}",
            str(r.exit_throughput),
        )
    console.print(table)


if __name__ == "__main__":
    main()
