# Windows 10 / 11 Setup & Live Viva Guide (Beginner-Friendly)

This guide gets the A03 Multi-Agent Campus Emergency Routing Simulator running on a single Windows 10/11 laptop with VS Code — **100% offline** after the one-time package install, with **zero paid API keys**.

---

## 1. Software Required on Your Laptop

### Required
1. **Python 3.12 (Recommended)** — Python 3.11 and 3.13 also work (all dependencies have prebuilt Windows 64-bit wheels).
   - Download from: `https://www.python.org/downloads/`
   - **IMPORTANT:** On the first installer screen, **tick the checkbox "Add python.exe to PATH"** before clicking *Install Now*.
   - Verify in Command Prompt or PowerShell: `python --version` (should print `Python 3.12.x`).
2. **Visual Studio Code** (already installed).

### Optional (NOT Required)
- **Git / GitHub Desktop:** Optional — you can upload commits and files directly through the GitHub website if you prefer.
- **Ollama (local offline LLM):** Optional — only if you want to demo the local LLM briefing narrator. Without Ollama, the app automatically uses its deterministic offline template narrator.

---

## 2. VS Code Extensions

Open VS Code -> Extensions (`Ctrl+Shift+X`):
- **Required:**
  - **Python** (`ms-python.python` by Microsoft)
  - **Pylance** (`ms-python.vscode-pylance` by Microsoft — usually installed automatically with Python)
- **Optional (nice to have):**
  - **Python Debugger** (`ms-python.debugpy`)
  - **Error Lens** (`usernamehw.errorlens`)
- **NOT Needed:** Jupyter (`ms-toolsai.jupyter`) is **not** required because this project runs as a clean Python package + CLI + Streamlit web app.

---

## 3. One-Click Setup & Launch (Easiest Way)

1. Extract `a03-evacuation.zip` to a simple folder without spaces or OneDrive sync, e.g. `C:\Projects\a03-evacuation`.
2. Double-click **`setup_windows.bat`** (requires internet **once** to download Python wheels into `.venv`). Wait until you see `[SUCCESS] Setup complete!`.
3. Double-click **`run_tests.bat`** to confirm all automated tests pass.
4. Double-click **`run_app.bat`** to launch the interactive Streamlit dashboard at `http://localhost:8501`.

> Once `.venv` is created, you can turn off Wi-Fi completely — everything runs **100% offline**.

---

## 4. Opening & Running Inside VS Code

1. Open VS Code -> **File -> Open Folder...** -> select `C:\Projects\a03-evacuation`.
2. Press `Ctrl+Shift+P`, type **`Python: Select Interpreter`**, and pick **`.venv\Scripts\python.exe`**.
3. Open a terminal in VS Code (`Ctrl+``) and run:
   ```powershell
   # Activate virtual environment
   .\.venv\Scripts\Activate.ps1

   # Run full test suite
   pytest -v

   # Run CLI commands
   a03-evac validate
   a03-evac run --scenario umt_main_campus --planner hybrid_full --dynamic-spread --seed 42
   a03-evac explain --scenario umt_main_campus --planner hybrid_full
   a03-evac evaluate --all --seeds 5
   a03-evac report --scenario umt_main_campus --format html --output report.html

   # Launch Streamlit Web UI
   streamlit run streamlit_app.py
   ```

---

## 5. Troubleshooting (Windows)

- **PowerShell says `running scripts is disabled on this system` when activating `.venv`:**
  - Fix once in PowerShell: `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`
  - Or switch VS Code's terminal to **Command Prompt (cmd)** and run `.venv\Scripts\activate.bat`, or just use `run_app.bat` / `run_tests.bat`.
- **Port 8501 is already in use:**
  - Close any older Streamlit window, or run on another port:
    `.venv\Scripts\streamlit.exe run streamlit_app.py --server.port 8502`
- **Windows Defender Firewall popup when launching Streamlit:**
  - Click **Allow access** (Private networks is enough; Streamlit only listens locally on `localhost`).
- **Antivirus slows down or flags `.venv` creation:**
  - Add `C:\Projects\a03-evacuation\.venv` to Windows Security exclusions if needed, and avoid placing the project inside OneDrive-synced folders.

---

## 6. Pre-Viva Checklist (Do This the Night Before!)

- [ ] Run `run_tests.bat` — confirm **100% tests pass**.
- [ ] Turn **Wi-Fi OFF** and double-click `run_app.bat` — confirm the dashboard opens offline at `http://localhost:8501`.
- [ ] Test all 3 **Viva Demo Mode** presets in the sidebar:
  - *Demo 1: Spreading Fire & Accessibility Rules* -> click **▶ Play** on the map, inspect **Danger Heatmap**, and check **"Explain This Route"** for a `mobility_impaired` agent.
  - *Demo 2: Blocked East Wing Race* -> open **🏁 Planner Race** tab and show `shortest_path_baseline` vs `hybrid_full` side by side.
  - *Demo 3: Over-Capacity Crush* -> open **📊 Benchmark & Export** tab and download an HTML report.
- [ ] Test **🛠️ Scenario Editor**: change an exit capacity, click **Validate**, and click **Apply to Live Simulator**.
- [ ] Have a terminal window ready to run `a03-evac evaluate --scenario edge_east_wing_blocked --seeds 5` and `a03-evac explain` if the examiner asks for CLI evidence.
- [ ] Keep laptop plugged into power (or >80% battery) and keep `a03-evacuation.zip` backed up on a USB drive.
