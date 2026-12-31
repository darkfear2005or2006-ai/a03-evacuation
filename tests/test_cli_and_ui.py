"""Smoke tests for Click CLI commands and Streamlit AppTest UI."""

from __future__ import annotations

from pathlib import Path

from click.testing import CliRunner
from streamlit.testing.v1 import AppTest

from a03_evacuation.cli import main


def test_cli_all_subcommands_smoke() -> None:
    runner = CliRunner()
    for args in [
        ["validate"],
        ["run", "--scenario", "umt_main_campus", "--planner", "hybrid_full", "--seed", "42"],
        ["evaluate", "--scenario", "edge_over_capacity", "--seeds", "2"],
        ["search-compare", "--scenario", "umt_main_campus", "--start", "AI_LAB"],
        ["csp-compare", "--scenario", "edge_over_capacity"],
        ["simpy-run", "--scenario", "edge_over_capacity", "--seed", "42"],
    ]:
        res = runner.invoke(main, args)
        assert res.exit_code == 0, f"CLI failed for {args}: {res.output}"


def test_streamlit_ui_loads_and_handles_live_blockage() -> None:
    app_path = Path(__file__).resolve().parents[1] / "src" / "a03_evacuation" / "ui" / "app.py"
    at = AppTest.from_file(str(app_path), default_timeout=30)
    at.run()
    assert not at.exception
    assert len(at.tabs) == 3
    assert len(at.metric) == 6

    # Inject a live corridor blockage via sidebar multiselect and re-run
    at.sidebar.multiselect[0].select("E_E_EXIT").run()
    assert not at.exception
