"""Tests for exporting, saving, and reopening work through the main window."""

from collections.abc import Callable, Iterator
from pathlib import Path

import pytest
from PIL import Image
from PySide6.QtWidgets import QDialog, QFileDialog, QMessageBox
from pytestqt.qtbot import QtBot

from app.app_controller import AppController
from core.exporters.export import ExportFormat
from core.models.line_style import LineStyle
from core.models.single_line_config import SingleLineConfig
from ui.dialogs.export_dialog import ExportDialog
from ui.main_window import MainWindow
from ui.panels.settings_panel import Mode


class Studio:
    """Operates the main window like a user."""

    def __init__(self, qtbot: QtBot, monkeypatch: pytest.MonkeyPatch, folder: Path) -> None:
        self.qtbot, self.monkeypatch, self.folder = qtbot, monkeypatch, folder
        self.controller = AppController()
        self.window = MainWindow(self.controller)
        qtbot.addWidget(self.window)
        self.window.show()

    def choose_file(self, name: str) -> None:
        for dialog in ("getOpenFileName", "getSaveFileName"):
            path = str(self.folder / name)
            self.monkeypatch.setattr(QFileDialog, dialog, lambda *args, path=path: (path, ""))

    def wait_for(self, text: str) -> None:
        self.qtbot.waitUntil(lambda: text in self.window.status_label.text())

    def open_image(self, name: str = "photo.png") -> None:
        self.choose_file(name)
        self.window.open_action.trigger()
        self.wait_for(f"Opened {name}")

    def generate(self, mode: Mode = Mode.SINGLE_LINE) -> None:
        self.window.settings_panel.mode_box.setCurrentText(mode)
        self.window.settings_panel.generate_button.click()
        self.wait_for("Line art generated")

    def save(self, name: str = "work.lineart") -> None:
        self.choose_file(name)
        self.window.save_action.trigger()
        self.wait_for("Saved")

    def open_project(self, name: str = "work.lineart") -> None:
        self.choose_file(name)
        self.window.open_project_action.trigger()
        self.wait_for(f"Opened {name}")

    def warning(self) -> str:
        self.qtbot.waitUntil(lambda: self.window.findChild(QMessageBox) is not None)
        return self.window.findChild(QMessageBox).text()


@pytest.fixture
def studios(
    qtbot: QtBot, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> Iterator[Callable[[], Studio]]:
    created = []

    def create() -> Studio:
        created.append(Studio(qtbot, monkeypatch, tmp_path))
        return created[-1]

    image = Image.new("RGB", (300, 200), "white")
    image.paste("black", (60, 50, 200, 150))
    image.save(tmp_path / "photo.png")
    yield create
    for studio in created:
        studio.controller.shutdown()


def _accept_export(monkeypatch: pytest.MonkeyPatch, format_index: int) -> None:
    def accept(dialog: ExportDialog) -> int:
        dialog.format_box.setCurrentIndex(format_index)
        dialog.size_box.setValue(600)
        return QDialog.DialogCode.Accepted

    monkeypatch.setattr(ExportDialog, "exec", accept)


def test_file_actions_follow_the_work(studios: Callable[[], Studio]) -> None:
    studio = studios()
    window = studio.window
    actions = (window.save_action, window.save_as_action, window.export_action)
    assert [action.isEnabled() for action in actions] == [False, False, False]
    studio.open_image()
    assert [action.isEnabled() for action in actions] == [True, True, False]
    assert window.windowTitle().startswith("photo.png")
    studio.generate()
    assert window.export_action.isEnabled()
    studio.open_image()
    assert not window.export_action.isEnabled()


def test_export_writes_both_formats(
    studios: Callable[[], Studio], monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    studio = studios()
    studio.open_image()
    studio.generate()
    _accept_export(monkeypatch, 0)
    studio.choose_file("art")  # the extension is added
    studio.window.export_action.trigger()
    studio.wait_for("Exported")
    assert "<svg" in (tmp_path / "art.svg").read_text(encoding="utf-8")
    _accept_export(monkeypatch, 1)
    studio.choose_file("art.png")
    studio.window.export_action.trigger()
    studio.wait_for("art.png")
    studio.qtbot.waitUntil((tmp_path / "art.png").exists)
    with Image.open(tmp_path / "art.png") as image:
        assert image.size == (600, 400)


def test_source_image_is_never_overwritten(
    studios: Callable[[], Studio], monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    studio = studios()
    studio.open_image()
    studio.generate()
    before = (tmp_path / "photo.png").read_bytes()
    _accept_export(monkeypatch, 1)
    studio.choose_file("photo.png")
    studio.window.export_action.trigger()
    assert "must not be overwritten" in studio.warning()
    studio.controller.save_project(tmp_path / "photo.png", SingleLineConfig())
    studio.controller.shutdown()
    assert (tmp_path / "photo.png").read_bytes() == before


def test_added_extension_does_not_silently_replace_a_file(
    studios: Callable[[], Studio], monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    studio = studios()
    studio.open_image()
    (tmp_path / "work.lineart").write_text("precious")
    monkeypatch.setattr(QMessageBox, "question", lambda *args: QMessageBox.StandardButton.No)
    studio.choose_file("work")
    studio.window.save_action.trigger()
    studio.controller.shutdown()
    assert (tmp_path / "work.lineart").read_text() == "precious"


def test_project_restores_image_drawing_and_settings(studios: Callable[[], Studio]) -> None:
    studio = studios()
    studio.open_image()
    studio.window.settings_panel.single_detail_slider.setValue(44)
    studio.generate()
    studio.window.settings_panel.single_detail_slider.setValue(55)  # not generated yet
    studio.save()
    assert studio.window.windowTitle().startswith("work.lineart")

    other = studios()
    other.open_project()
    workspace = other.window.workspace
    assert "photo.png" in workspace.source_details.text()
    assert "1 continuous line, verified" in workspace.generated_details.text()
    assert other.controller.result == studio.controller.result
    assert other.window.settings_panel.config() == SingleLineConfig(detail=55)
    assert other.window.windowTitle().startswith("work.lineart")
    assert other.window.findChild(QMessageBox) is None
    other.generate(Mode.MULTI_LINE)
    other.save()  # to the same file, without asking


@pytest.mark.parametrize("change", ["missing", "changed"])
def test_unavailable_source_is_explained_and_drawing_stays_usable(
    studios: Callable[[], Studio], monkeypatch: pytest.MonkeyPatch, tmp_path: Path, change: str
) -> None:
    studio = studios()
    studio.open_image()
    studio.generate()
    studio.save()
    if change == "missing":
        (tmp_path / "photo.png").unlink()
    else:
        Image.new("RGB", (300, 200), "red").save(tmp_path / "photo.png")

    other = studios()
    other.open_project()
    warning = other.warning()
    assert ("unavailable" if change == "missing" else "has changed") in warning
    assert "photo.png" in warning
    window = other.window
    assert not window.settings_panel.generate_button.isEnabled()
    assert window.workspace.source_viewer.transform is None
    window.zoom_in_action.trigger()
    assert window.workspace.generated_viewer.transform.scale > 1
    assert window.zoom_label.text() == "Zoom: 125%"

    _accept_export(monkeypatch, 0)
    other.choose_file("art.svg")
    window.export_action.trigger()
    other.wait_for("Exported")
    window.save_action.trigger()
    other.wait_for("Saved")
    other.open_project()  # the reference survives saving without the image
    assert other.controller.source_path == tmp_path / "photo.png"


def test_unreadable_project_keeps_current_work(
    studios: Callable[[], Studio], tmp_path: Path
) -> None:
    studio = studios()
    studio.open_image()
    (tmp_path / "bad.lineart").write_bytes(b"nonsense" * 100)
    studio.choose_file("bad.lineart")
    studio.window.open_project_action.trigger()
    assert "damaged" in studio.warning()
    assert studio.window.workspace.source_viewer.transform is not None
    assert studio.window.windowTitle().startswith("photo.png")


def test_save_requested_before_closing_is_completed(
    studios: Callable[[], Studio], tmp_path: Path
) -> None:
    studio = studios()
    studio.open_image()
    studio.controller.save_project(tmp_path / "late.lineart", SingleLineConfig())
    studio.controller.shutdown()
    assert (tmp_path / "late.lineart").exists()


def test_export_dialog_shows_relevant_settings(studios: Callable[[], Studio]) -> None:
    studio = studios()
    studio.open_image()
    studio.generate()
    dialog = ExportDialog(studio.controller.result, studio.window)
    dialog.show()
    assert dialog.options().format is ExportFormat.SVG
    assert not dialog.size_box.isVisible()
    dialog.format_box.setCurrentIndex(1)
    dialog.background_box.setCurrentIndex(1)
    dialog.size_box.setValue(1500)
    assert dialog.size_box.isVisible()
    assert dialog.dimensions_label.text() == "1500 × 1000 px"
    options = dialog.options()
    assert (options.format, options.transparent, options.longest_side) == (
        ExportFormat.PNG,
        True,
        1500,
    )


def test_marked_subject_reaches_the_drawing_and_the_project(studios: Callable[[], Studio]) -> None:
    studio = studios()
    studio.open_image()
    window = studio.window
    area = (0.2, 0.25, 0.7, 0.75)
    window.settings_panel.mark_button.click()
    window.workspace.source_viewer.area_marked.emit(area)
    studio.generate()
    studio.save()
    other = studios()
    other.open_project()
    assert other.window.settings_panel.config().emphasis.subject_area == area
    other.open_image()  # a new image starts without a marked subject
    assert other.window.settings_panel.config().emphasis.subject_area is None


def test_line_style_reaches_exports_and_projects(
    studios: Callable[[], Studio], monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    studio = studios()
    studio.open_image()
    studio.generate(Mode.MULTI_LINE)
    style = LineStyle(150, "#336699", 80)
    studio.window.settings_panel.set_line_style(style)
    _accept_export(monkeypatch, 0)
    studio.choose_file("art.svg")
    studio.window.export_action.trigger()
    studio.wait_for("Exported")
    text = (tmp_path / "art.svg").read_text(encoding="utf-8")
    assert 'fill="#336699"' in text
    assert "stroke-width" not in text  # brush lines are filled shapes
    studio.save()
    other = studios()
    other.open_project()
    assert other.window.settings_panel.line_style() == style


# --- unsaved work


def _answer(monkeypatch: pytest.MonkeyPatch, answer: QMessageBox.StandardButton) -> list[int]:
    """Answer the question about unsaved work, and record how often it was asked."""
    asked: list[int] = []

    def reply(window: MainWindow) -> QMessageBox.StandardButton:
        asked.append(1)
        return answer

    monkeypatch.setattr(MainWindow, "_ask_about_unsaved_work", reply)
    return asked


def test_nothing_is_asked_without_unsaved_work(
    studios: Callable[[], Studio], monkeypatch: pytest.MonkeyPatch
) -> None:
    asked = _answer(monkeypatch, QMessageBox.StandardButton.Cancel)
    studio = studios()
    studio.open_image()
    studio.open_image()  # an image alone is no work
    studio.generate()
    studio.save()
    studio.open_project()
    assert studio.window.close()
    assert asked == []


def test_exported_drawing_counts_as_kept(
    studios: Callable[[], Studio], monkeypatch: pytest.MonkeyPatch
) -> None:
    asked = _answer(monkeypatch, QMessageBox.StandardButton.Cancel)
    studio = studios()
    studio.open_image()
    studio.generate()
    _accept_export(monkeypatch, 0)
    studio.choose_file("art.svg")
    studio.window.export_action.trigger()
    studio.wait_for("Exported")
    assert studio.window.close()
    assert asked == []


def test_cancel_keeps_window_and_work(
    studios: Callable[[], Studio], monkeypatch: pytest.MonkeyPatch
) -> None:
    asked = _answer(monkeypatch, QMessageBox.StandardButton.Cancel)
    studio = studios()
    studio.open_image()
    studio.generate()
    assert not studio.window.close()
    assert studio.window.isVisible()
    result = studio.controller.result
    studio.choose_file("photo.png")
    studio.window.open_action.trigger()
    assert studio.controller.result is result
    assert len(asked) == 2


def test_changed_settings_of_a_saved_project_are_unsaved_work(
    studios: Callable[[], Studio], monkeypatch: pytest.MonkeyPatch
) -> None:
    asked = _answer(monkeypatch, QMessageBox.StandardButton.Discard)
    studio = studios()
    studio.open_image()
    studio.generate()
    studio.save()
    studio.window.settings_panel.thickness_slider.setValue(170)
    assert studio.window.close()
    assert not studio.window.isVisible()
    assert asked == [1]


def test_save_on_close_writes_the_project_first(
    studios: Callable[[], Studio], monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    _answer(monkeypatch, QMessageBox.StandardButton.Save)
    studio = studios()
    studio.open_image()
    studio.generate()
    studio.choose_file("kept.lineart")
    studio.window.close()
    studio.qtbot.waitUntil(lambda: not studio.window.isVisible())
    assert (tmp_path / "kept.lineart").exists()


@pytest.mark.parametrize("name", ["", "missing/folder.lineart"])
def test_window_stays_open_if_saving_is_cancelled_or_fails(
    studios: Callable[[], Studio], monkeypatch: pytest.MonkeyPatch, tmp_path: Path, name: str
) -> None:
    _answer(monkeypatch, QMessageBox.StandardButton.Save)
    studio = studios()
    studio.open_image()
    studio.generate()
    path = str(tmp_path / name) if name else ""
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *args: (path, ""))
    studio.window.close()
    if name:
        assert "could not be saved" in studio.warning()
    assert studio.window.isVisible()
    assert studio.controller.has_unsaved_drawing
