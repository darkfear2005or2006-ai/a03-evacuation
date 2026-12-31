# GitHub Guide: Publishing the Repo and Team Contributions

The brief (Section 06) requires **at least 20 meaningful commits for the repository as a whole**, with
**meaningful contributions from all three members using their own GitHub accounts**, plus branches, issues
and pull requests where appropriate. Artificially splitting changes to reach the count is not allowed.

The project already has **15 local commits** (author `A03 Team`, the AI-assisted build). Uploading the zip
through the GitHub website would **lose that history**, so publish it with Git using the bundle file
`a03-evacuation.bundle` (a single file containing the full history).

## 1. One-time setup (each member, Windows)
1. Install **Git for Windows** from https://git-scm.com/download/win (default options are fine).
2. Open a terminal (VS Code: *Terminal > New Terminal*) and set your identity **to match your GitHub account**:
   ```
   git config --global user.name "Your Name"
   git config --global user.email "the-email-on-your-github-account@example.com"
   ```
   GitHub links commits to your account by this email.

## 2. Publish the history (one member, once, e.g. Malik Umar Awan)
1. On GitHub: **New repository** named `a03-evacuation`, **empty** (no README, no .gitignore, no license).
2. *Settings > Collaborators*: add Khizar Rehman and Muhammad Abdullah.
3. In a terminal, in the folder holding `a03-evacuation.bundle`:
   ```
   git clone a03-evacuation.bundle a03-evacuation
   cd a03-evacuation
   git remote set-url origin https://github.com/<your-username>/a03-evacuation.git
   git push -u origin main
   ```
   Git opens a browser window to sign in to GitHub the first time.
4. Check on GitHub that the *Commits* page shows all 15 commits.

## 3. Everyone else: get the repo
```
git clone https://github.com/<owner-username>/a03-evacuation.git
cd a03-evacuation
setup_windows.bat
```

## 4. Workflow for each contribution (branch, issue, pull request)
1. On GitHub create an **Issue** describing the change.
2. `git checkout main && git pull`
3. `git checkout -b <short-branch-name>`
4. Make the change, then run the tests: `run_tests.bat` (all must pass).
5. `git add -A` then `git commit -m "feat(scope): clear description (closes #<issue>)"`
6. `git push -u origin <short-branch-name>`
7. On GitHub open a **Pull Request**; a teammate reviews and merges it.

## 5. Contribution plan (real improvements, at least 6 more commits needed; this plan gives 9)
Each item is a genuine, self-contained improvement in the member's own area, so each member can explain it
in the viva. Small follow-up fixes found during review are also legitimate commits.

**Malik Umar Awan (search, campus, UI)**
- Add a new campus scenario in `data/scenarios/` (e.g. a night-time hostel or library drill) and confirm `a03-evac validate` passes.
- Improve the UI map legend/tooltips in `ui/app.py` so each agent role and hazard colour is labelled.
- Add screenshots (or a GIF) of the Streamlit app to the README.

**Khizar Rehman (CSP, OR-Tools, SimPy, evaluation)**
- Add a test in `tests/test_csp.py` that checks the custom CSP and OR-Tools CP-SAT agree on a new seeded instance.
- Add a capacity sensitivity run (e.g. capacity multipliers 0.5, 1.0, 1.5) to the evaluation and save it with the report export.
- Update `docs/EVALUATION.md` with the sensitivity results you actually produced.

**Muhammad Abdullah (agents, rules, hazards, Bayes/MDP)**
- Add one new safety rule in `rules.py` (e.g. send people to the nearest assembly point once outside, or keep slow walkers off corridors next to smoke) with a test.
- Expose the fire-spread probability as a sidebar slider and add a test that a higher value spreads fire faster.
- Add a test for the fire warden's 2-hop hazard sweep in `tests/test_rules_spread_and_reports.py`.

After every change: run the tests, and if the change affects behaviour, update `README.md` / `docs/VIVA_PREP.md`.
Record any AI prompts used for these changes in `AI_USAGE.md` (the brief requires it).
