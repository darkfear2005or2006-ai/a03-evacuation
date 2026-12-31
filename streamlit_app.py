"""Root entry point for 1-click Streamlit Community Cloud deployment.

Ensures src/ is on sys.path when deployed without an editable install step.
"""

from __future__ import annotations

import sys
from pathlib import Path

SRC_DIR = Path(__file__).resolve().parent / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from a03_evacuation.ui.app import main  # noqa: E402

if __name__ == "__main__":
    main()
