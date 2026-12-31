# AI_USAGE.md — AI-Assisted Development Log & Reflection

## Tooling Used
- **Primary AI Coding Agent:** Grok Bot (sandboxed agentic coding environment with file, shell, PyPI check, and test tools) alongside Cursor-style IDE review workflows.
- **Runtime API Cost:** **$0** — 100% offline classical AI core; optional local Ollama narrator is free and degrades cleanly to templates.

## Round 1 (Initial End-to-End Build)
- **Plan:** Mapped all 524 lines of the UMT CCP brief to 4 classical AI topics, 4 offline exploration tools, 5 validated scenarios, CLI, and Streamlit UI.
- **Explore:** Verified NetworkX 3.7, SimPy 4.1.2, OR-Tools 9.15 CP-SAT, and Streamlit 1.69 `AppTest`.
- **Build & Verify:** Caught and fixed three real bugs during verification: (1) asymmetric Bayesian clear-reading drift (fixed to symmetric Bayes updates, cutting `edge_east_wing_blocked` makespan 167s → 131s), (2) Streamlit 1.69 `use_container_width` deprecation warning, and (3) `AppTest` relative path resolution.

## Round 2 (Standout Viva Features & Windows/Cloud Hardening)
- **Representative Prompt:**
  > *"Add standout features for the live viva: probabilistic fire/smoke spread, animated Plotly Play/Pause playback + danger/congestion heatmaps, heterogeneous agents (mobility-impaired, slow walkers, fire wardens), a forward-chaining Logic/KR safety rule layer with 'Explain this route', side-by-side Planner Race, in-app Scenario Editor, HTML/MD/CSV/JSON report exports, optional local Ollama narrator with graceful fallback, Demo Mode presets, Streamlit Community Cloud readiness, and beginner-friendly Windows 10/11 one-click setup."*
- **Explore & Compatibility Check (Real Catch!):**
  - Queried PyPI wheel metadata across Python 3.11, 3.12, and 3.13 for Windows `win_amd64`.
  - **Caught:** `numpy==2.6.0` and `networkx==3.7` require Python >=3.12 (no `cp311` wheel!).
  - **Fixed:** Added Python-version markers in `requirements.txt` and `pyproject.toml` (`numpy==2.2.6` and `networkx==3.4.2` for Python 3.11; `2.6.0` / `3.7` for 3.12+) so Windows users on 3.11, 3.12, or 3.13 all get fast prebuilt wheels with zero C++ compiler needed.
- **Verify:** Expanded test suite from 20 → **26 passing pytest tests** covering forward-chaining rules, heterogeneous stair avoidance, fire/smoke spread, offline Ollama fallback, all 4 report formats, all 8 CLI subcommands, and all 5 Streamlit tabs + Demo Mode + Scenario Editor via `AppTest`.

## Reflect — What the Team Must Still Verify
1. Walk through `docs/SETUP_WINDOWS.md` on Umar's Windows laptop before the viva (with Wi-Fi turned off after initial `setup_windows.bat`).
2. Push individual commits from all 3 members' GitHub accounts (or upload via GitHub web) to satisfy Section 06.
3. Record the mandatory 2–3 minute live working demo video.
