"""Smoke tests for all Click CLI commands and all 5 Streamlit UI tabs."""

from __future__ import annotations

from pathlib import Path

from click.testing import CliRunner
from streamlit.testing.v1 import AppTest

from a03_evacuation.cli import main


def test_cli_all_subcommands_smoke(tmp_path: Path) -> None:
    runner = CliRunner()
    out_html = tmp_path / "report.html"
    out_csv = tmp_path / "metrics.csv"
    for args in [
        ["validate"],
        ["run", "--scenario", "umt_main_campus", "--planner", "hybrid_full", "--dynamic-spread", "--seed", "42"],
        ["explain", "--scenario", "umt_main_campus", "--planner", "hybrid_full", "--seed", "42"],
        ["report", "--scenario", "umt_main_campus", "--format", "html", "--output", str(out_html)],
        ["report", "--scenario", "edge_over_capacity", "--format", "csv", "--output", str(out_csv)],
        ["evaluate", "--scenario", "edge_over_capacity", "--seeds", "2"],
        ["search-compare", "--scenario", "umt_main_campus", "--start", "AI_LAB"],
        ["csp-compare", "--scenario", "edge_over_capacity"],
        ["simpy-run", "--scenario", "edge_over_capacity", "--seed", "42"],
    ]:
        res = runner.invoke(main, args)
        assert res.exit_code == 0, f"CLI failed for {args}: {res.output}"
    assert out_html.exists() and out_html.stat().st_size > 200
    assert out_csv.exists() and out_csv.stat().st_size > 100


def test_streamlit_ui_all_tabs_demo_mode_heatmap_and_editor() -> None:
    app_path = Path(__file__).resolve().parents[1] / "streamlit_app.py"
    at = AppTest.from_file(str(app_path), default_timeout=45)
    at.run()
    assert not at.exception
    assert len(at.tabs) == 5

    # Switch to Demo Mode 1 (Spreading Fire & Accessibility Rules)
    at.sidebar.selectbox[0].select("Demo 1: Spreading Fire & Accessibility Rules").run()
    assert not at.exception

    # Switch map view to Danger Heatmap
    at.radio[0].set_value("Danger Heatmap").run()
    assert not at.exception

    # Inject a live corridor blockage via sidebar multiselect
    at.sidebar.multiselect[0].select("E_E_EXIT").run()
    assert not at.exception

    # Click Validate Scenario JSON and Apply to Live Simulator in Tab 5
    at.button[0].click().run()
    assert not at.exception
    at.button[1].click().run()
    assert not at.exception


def test_streamlit_editor_applies_quick_edits_immediately() -> None:
    import json

    app_path = Path(__file__).resolve().parents[1] / "streamlit_app.py"
    at = AppTest.from_file(str(app_path), default_timeout=45).run()
    at.number_input(key="ed_cap_EXIT_N").set_value(5).run()
    at.number_input(key="ed_grp_cnt").set_value(2).run()
    edited = json.loads(at.text_area(key="scenario_json_editor").value)
    assert next(n for n in edited["nodes"] if n["id"] == "EXIT_N")["exit_capacity"] == 5
    assert sum(g["count"] for g in edited["agent_groups"]) == 50

    next(b for b in at.button if "Apply to Live" in b.label).click().run()
    assert not at.exception
    assert "[Custom Edited Scenario]" in at.sidebar.selectbox[1].options
    assert json.loads(at.session_state["custom_scenario_json"]) == edited
    at.sidebar.selectbox[1].select("[Custom Edited Scenario]").run()
    assert not at.exception
    assert at.metric[0].value == "50/50"

    at.sidebar.selectbox[1].select("library_night_drill").run()
    assert json.loads(at.text_area(key="scenario_json_editor").value)["name"] == "library_night_drill"
