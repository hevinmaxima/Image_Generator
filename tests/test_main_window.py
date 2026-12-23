"""Headless tests for the main window."""

from collections.abc import Iterator
from pathlib import Path

import pytest
from PIL import Image
from PySide6.QtWidgets import QFileDialog, QMessageBox
from pytestqt.qtbot import QtBot

from app.app_controller import AppController
from ui.main_window import MINIMUM_SIZE, MainWindow


@pytest.fixture
def window(qtbot: QtBot) -> Iterator[MainWindow]:
    controller = AppController()
    main_window = MainWindow(controller)
    qtbot.addWidget(main_window)
    with qtbot.waitExposed(main_window):
        main_window.show()
    yield main_window
    controller.shutdown()


def test_unimplemented_actions_are_disabled_and_explained(window: MainWindow) -> None:
    for action in (
        window.save_action,
        window.export_action,
        window.reset_action,
    ):
        assert not action.isEnabled(), action.text()
        assert "not implemented yet" in action.toolTip()


def test_exit_action_closes_window(window: MainWindow) -> None:
    window.exit_action.trigger()
    assert not window.isVisible()


def test_window_cannot_shrink_below_minimum(window: MainWindow) -> None:
    window.resize(100, 100)
    assert window.size() == MINIMUM_SIZE


def test_extra_width_goes_to_equal_previews(window: MainWindow, qtbot: QtBot) -> None:
    window.resize(1000, 600)
    qtbot.waitUntil(lambda: window.centralWidget().width() == 1000)
    settings_width = window.settings_panel.width()
    workspace_width = window.workspace.width()

    window.resize(1500, 900)
    qtbot.waitUntil(lambda: window.centralWidget().width() == 1500)

    assert window.settings_panel.width() == settings_width
    assert window.workspace.width() == workspace_width + 500
    source, generated = window.workspace.source_area, window.workspace.generated_area
    assert abs(source.width() - generated.width()) <= 1


def test_status_message_is_displayed(window: MainWindow) -> None:
    window.show_status("Loading")
    assert window.status_label.text() == "Loading"
    assert window.status_label.isVisible()


def _choose(monkeypatch: pytest.MonkeyPatch, path: str) -> None:
    monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *args: (path, ""))


def test_open_action_displays_image_and_details(
    window: MainWindow, qtbot: QtBot, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    path = tmp_path / ("long name " * 15 + ".png")
    Image.new("RGB", (60, 30), "red").save(path)
    _choose(monkeypatch, str(path))
    window_width = window.width()

    window.open_action.trigger()
    qtbot.waitUntil(lambda: window.status_label.text() == f"Opened {path.name}")

    details = window.workspace.source_details.text()
    assert "60 × 30 px" in details
    assert path.name in details
    assert window.workspace.source_viewer.image_rect().size().toTuple() == (60, 30)
    assert window.width() == window_width


def test_failed_open_shows_message_and_keeps_current_image(
    window: MainWindow, qtbot: QtBot, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    good, bad = tmp_path / "good.png", tmp_path / "bad.png"
    Image.new("RGB", (60, 30)).save(good)
    bad.write_bytes(b"not an image")
    _choose(monkeypatch, str(good))
    window.open_action.trigger()
    qtbot.waitUntil(lambda: "good.png" in window.workspace.source_details.text())

    _choose(monkeypatch, str(bad))
    window.open_action.trigger()
    qtbot.waitUntil(lambda: window.findChild(QMessageBox) is not None)

    assert "bad.png" in window.findChild(QMessageBox).text()
    assert "could not be opened" in window.status_label.text()
    assert "good.png" in window.workspace.source_details.text()


def test_cancelled_dialog_does_nothing(window: MainWindow, monkeypatch: pytest.MonkeyPatch) -> None:
    _choose(monkeypatch, "")
    window.open_action.trigger()
    assert window.status_label.text() == "Ready"


def test_view_actions_follow_viewer_state(
    window: MainWindow, qtbot: QtBot, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    actions = (
        window.zoom_in_action,
        window.zoom_out_action,
        window.actual_size_action,
        window.reset_view_action,
    )
    assert not any(action.isEnabled() for action in actions)
    assert window.zoom_label.text() == ""

    path = tmp_path / "a.png"
    Image.new("RGB", (3000, 2000)).save(path)
    _choose(monkeypatch, str(path))
    window.open_action.trigger()
    qtbot.waitUntil(window.zoom_in_action.isEnabled)
    fitted = window.zoom_label.text()
    assert not window.zoom_out_action.isEnabled()

    window.actual_size_action.trigger()
    assert window.zoom_label.text() == "Zoom: 100%"
    window.zoom_in_action.trigger()
    assert window.zoom_label.text() == "Zoom: 125%"
    window.zoom_out_action.trigger()
    assert window.zoom_label.text() == "Zoom: 100%"
    window.reset_view_action.trigger()
    assert window.zoom_label.text() == fitted
    assert not window.zoom_out_action.isEnabled()
