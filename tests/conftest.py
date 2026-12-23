"""Shared test configuration."""

import os

# Must be set before Qt starts, so that tests never open real windows.
os.environ["QT_QPA_PLATFORM"] = "offscreen"

import pytest  # noqa: E402
from PySide6.QtWidgets import QMessageBox  # noqa: E402

from ui.main_window import MainWindow  # noqa: E402


@pytest.fixture(autouse=True)
def _discard_unsaved_work(monkeypatch: pytest.MonkeyPatch) -> None:
    """Keep windows that are closed after a test from waiting for an answer."""
    discard = QMessageBox.StandardButton.Discard
    monkeypatch.setattr(MainWindow, "_ask_about_unsaved_work", lambda window: discard)
