"""Smoke tests for application startup."""

import os
import subprocess
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]


def _run_python(*args: str, log_root: Path) -> subprocess.CompletedProcess[str]:
    env = os.environ | {"QT_QPA_PLATFORM": "offscreen", "LOCALAPPDATA": str(log_root)}
    return subprocess.run(
        [sys.executable, *args],
        cwd=PROJECT_ROOT,
        env=env,
        capture_output=True,
        text=True,
        timeout=30,
    )


def test_importing_startup_modules_has_no_side_effects(tmp_path: Path) -> None:
    code = (
        "import main, app.application, app.logging_config, logging\n"
        "from PySide6.QtCore import QCoreApplication\n"
        "assert QCoreApplication.instance() is None\n"
        "assert not logging.getLogger().handlers\n"
    )
    result = _run_python("-c", code, log_root=tmp_path)
    assert result.returncode == 0, result.stderr
    assert list(tmp_path.iterdir()) == []


def test_entry_point_starts_qt_and_exits_cleanly(tmp_path: Path) -> None:
    result = _run_python("main.py", log_root=tmp_path)
    assert result.returncode == 0, result.stderr
    log_file = tmp_path / "LineArtStudio" / "logs" / "lineart-studio.log"
    assert "Startup check passed" in log_file.read_text(encoding="utf-8")
