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


def _read_log(log_root: Path) -> str:
    return (log_root / "LineArtStudio" / "logs" / "lineart-studio.log").read_text(encoding="utf-8")


def test_closing_main_window_ends_process_cleanly(tmp_path: Path) -> None:
    code = (
        "import sys\n"
        "from PySide6.QtCore import QTimer\n"
        "from app.application import run\n"
        "import main\n"
        "def create_window():\n"
        "    window = main.create_window()\n"
        "    QTimer.singleShot(0, window.close)\n"
        "    return window\n"
        "sys.exit(run(['test'], create_window))\n"
    )
    result = _run_python("-c", code, log_root=tmp_path)
    assert result.returncode == 0, result.stderr
    assert "Application closed (exit code: 0)" in _read_log(tmp_path)


def test_application_has_name_version_and_icon(tmp_path: Path) -> None:
    code = (
        "from app.application import create_application\n"
        "application = create_application(['test'])\n"
        "assert application.applicationVersion()\n"
        "assert not application.windowIcon().pixmap(32, 32).isNull()\n"
    )
    result = _run_python("-c", code, log_root=tmp_path)
    assert result.returncode == 0, result.stderr


def test_window_creation_failure_is_logged_and_reported(tmp_path: Path) -> None:
    code = (
        "import sys\n"
        "from app.application import run\n"
        "def create_window():\n"
        "    raise RuntimeError('broken window')\n"
        "sys.exit(run(['test'], create_window))\n"
    )
    result = _run_python("-c", code, log_root=tmp_path)
    assert result.returncode == 1
    assert "RuntimeError: broken window" in _read_log(tmp_path)


def test_unhandled_ui_error_is_logged(tmp_path: Path) -> None:
    code = (
        "import sys\n"
        "from PySide6.QtCore import QTimer\n"
        "from app.application import run\n"
        "import main\n"
        "def fail():\n"
        "    raise RuntimeError('broken slot')\n"
        "def create_window():\n"
        "    window = main.create_window()\n"
        "    QTimer.singleShot(0, fail)\n"
        "    QTimer.singleShot(50, window.close)\n"
        "    return window\n"
        "sys.exit(run(['test'], create_window))\n"
    )
    result = _run_python("-c", code, log_root=tmp_path)
    assert result.returncode == 0, result.stderr
    assert "RuntimeError: broken slot" in _read_log(tmp_path)
