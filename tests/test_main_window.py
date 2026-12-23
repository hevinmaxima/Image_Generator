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
    assert window.workspace.source_viewer.content_rect().size().toTuple() == (60, 30)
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


def _open_shape(
    window: MainWindow, qtbot: QtBot, monkeypatch: pytest.MonkeyPatch, path: Path
) -> None:
    image = Image.new("RGB", (900, 600), "white")
    image.paste((30, 30, 30), (200, 150, 700, 450))
    image.save(path)
    _choose(monkeypatch, str(path))
    window.open_action.trigger()
    qtbot.waitUntil(lambda: path.name in window.workspace.source_details.text())


def test_generate_shows_line_art_with_linked_views(
    window: MainWindow, qtbot: QtBot, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    button = window.settings_panel.generate_button
    assert not button.isEnabled()
    _open_shape(window, qtbot, monkeypatch, tmp_path / "a.png")
    source = window.workspace.source_viewer
    generated = window.workspace.generated_viewer
    window.actual_size_action.trigger()

    button.click()
    assert not button.isEnabled()
    qtbot.waitUntil(button.isEnabled)

    assert window.workspace.generated_details.text() == "1 line"
    assert source.transform.scale == generated.transform.scale == 1.0
    generated.zoom_in()
    assert source.transform.scale == generated.transform.scale == 1.25
    window.reset_view_action.trigger()
    assert generated.transform.is_fitted


def test_settings_reach_the_engine_and_empty_result_is_explained(
    window: MainWindow, qtbot: QtBot, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    _open_shape(window, qtbot, monkeypatch, tmp_path / "a.png")
    panel = window.settings_panel
    panel.detail_slider.setValue(80)
    panel.min_length_box.setValue(3.5)
    config = panel.config().contours
    assert (config.detail, config.min_length_percent) == (80, 3.5)

    Image.new("RGB", (50, 50)).save(tmp_path / "flat.png")
    _choose(monkeypatch, str(tmp_path / "flat.png"))
    window.open_action.trigger()
    qtbot.waitUntil(lambda: "flat.png" in window.workspace.source_details.text())
    panel.generate_button.click()
    qtbot.waitUntil(panel.generate_button.isEnabled)
    assert "No lines found" in window.status_label.text()


def test_opening_another_image_discards_old_line_art(
    window: MainWindow, qtbot: QtBot, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    _open_shape(window, qtbot, monkeypatch, tmp_path / "a.png")
    window.settings_panel.generate_button.click()
    _open_shape(window, qtbot, monkeypatch, tmp_path / "b.png")
    qtbot.wait(300)
    assert window.workspace.generated_viewer.transform is None
    assert window.settings_panel.generate_button.isEnabled()


def test_generation_failure_is_reported(
    window: MainWindow, qtbot: QtBot, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    def fail(*args: object) -> None:
        raise RuntimeError("internal detail")

    monkeypatch.setattr("app.app_controller.generate_line_art", fail)
    _open_shape(window, qtbot, monkeypatch, tmp_path / "a.png")
    window.settings_panel.generate_button.click()
    qtbot.waitUntil(lambda: window.findChild(QMessageBox) is not None)
    assert "internal detail" not in window.findChild(QMessageBox).text()
    assert window.settings_panel.generate_button.isEnabled()


def test_selected_style_is_generated(
    window: MainWindow, qtbot: QtBot, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    _open_shape(window, qtbot, monkeypatch, tmp_path / "a.png")
    panel = window.settings_panel
    panel.style_box.setCurrentText("Hatching")
    panel.generate_button.click()
    qtbot.waitUntil(panel.generate_button.isEnabled)
    assert int(window.workspace.generated_details.text().split()[0]) > 20


def test_single_line_mode_shows_verified_result(
    window: MainWindow, qtbot: QtBot, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    _open_shape(window, qtbot, monkeypatch, tmp_path / "a.png")
    panel = window.settings_panel
    panel.mode_box.setCurrentText("Single Continuous Line")
    panel.generate_button.click()
    qtbot.waitUntil(panel.generate_button.isEnabled)
    details = window.workspace.generated_details
    assert "1 continuous line, verified" in details.text()
    assert "Added connections: 0" in details.toolTip()


def test_single_line_without_lines_explains_the_problem(
    window: MainWindow, qtbot: QtBot, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    Image.new("RGB", (50, 50)).save(tmp_path / "flat.png")
    _choose(monkeypatch, str(tmp_path / "flat.png"))
    window.open_action.trigger()
    qtbot.waitUntil(window.settings_panel.generate_button.isEnabled)
    window.settings_panel.mode_box.setCurrentText("Single Continuous Line")
    window.settings_panel.generate_button.click()
    qtbot.waitUntil(lambda: window.findChild(QMessageBox) is not None)
    assert "No lines were found" in window.findChild(QMessageBox).text()


def test_long_status_message_does_not_widen_window(window: MainWindow) -> None:
    width = window.minimumSizeHint().width()
    window.show_status("long message " * 60)
    assert window.minimumSizeHint().width() == width
