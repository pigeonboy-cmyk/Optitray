"""Launcher: double-click (with the project's pythonw) or run `python OptiTray.pyw`."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from optitray.app import main  # noqa: E402

sys.exit(main())
