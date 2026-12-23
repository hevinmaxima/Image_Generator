"""Main window."""

from collections.abc import Callable
from dataclasses import replace
from pathlib import Path

from PySide6.QtCore import QSize, Qt, Slot
from PySide6.QtGui import QAction, QCloseEvent, QKeySequence
from PySide6.QtWidgets import (
    QApplication,
    QFileDialog,
    QLabel,
    QMainWindow,
    QMessageBox,
    QSizePolicy,
    QSplitter,
    QWidget,
)

from app.app_controller import AppController
from app.projects import OpenedProject
from core.models.image_document import ImageDocument
from core.models.line_art import LineArtResult
from ui.dialogs.export_dialog import ExportDialog
from ui.panels.settings_panel import SettingsPanel
from ui.widgets.preview_workspace import PreviewWorkspace

MINIMUM_SIZE = QSize(800, 500)
DEFAULT_SIZE = QSize(1200, 760)


class MainWindow(QMainWindow):
    """Arranges the actions, preview workspace, settings panel, and status area."""

    def __init__(self, controller: AppController, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._controller = controller
        self._last_folder = ""
        self._saved_settings: tuple[object, object] | None = None  # None without a saved project
        self._after_saving: Callable[[], None] | None = None
        self._may_close = False
        self.setMinimumSize(MINIMUM_SIZE)
        self.resize(DEFAULT_SIZE)

        self.workspace = PreviewWorkspace()
        self.settings_panel = SettingsPanel()
        self._build_central_area()
        self._build_actions()

        self.status_label = QLabel()
        # A long message is clipped instead of widening the window. The tool tip shows all of it.
        self.status_label.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.statusBar().addWidget(self.status_label, 1)
        self.zoom_label = QLabel()
        self.statusBar().addPermanentWidget(self.zoom_label)
        self.show_status("Ready")
        self.workspace.view_changed.connect(self._update_view_state)
        self._update_view_state()
        self._update_work_state()

        controller.image_loading.connect(self._on_image_loading)
        controller.image_loaded.connect(self._on_image_loaded)
        controller.image_failed.connect(self._on_image_failed)
        self.settings_panel.generate_requested.connect(controller.generate)
        source_viewer = self.workspace.source_viewer
        generated_viewer = self.workspace.generated_viewer
        generated_viewer.set_line_style(self.settings_panel.line_style())
        self.settings_panel.line_style_changed.connect(generated_viewer.set_line_style)
        self.settings_panel.marking_requested.connect(source_viewer.set_marking)
        self.settings_panel.subject_area_changed.connect(source_viewer.set_area)
        source_viewer.area_marked.connect(self.settings_panel.set_subject_area)
        controller.generation_started.connect(self._on_generation_started)
        controller.generation_finished.connect(self._on_generation_finished)
        controller.generation_failed.connect(self._on_generation_failed)
        controller.export_finished.connect(self._on_export_finished)
        controller.export_failed.connect(self._on_export_failed)
        controller.project_opened.connect(self._on_project_opened)
        controller.project_open_failed.connect(self._on_project_open_failed)
        controller.project_saved.connect(self._on_project_saved)
        controller.project_save_failed.connect(self._on_project_save_failed)

    def show_status(self, message: str) -> None:
        """Show a lasting message in the status area."""
        self.status_label.setText(message)
        self.status_label.setToolTip(message)

    def closeEvent(self, event: QCloseEvent) -> None:
        if self._may_close or not self._has_unsaved_work():
            event.accept()
            return
        self._protect_work(self._close_now)
        event.setAccepted(self._may_close)

    def _close_now(self) -> None:
        self._may_close = True
        self.close()  # has no effect while the window is already closing

    def _current_settings(self) -> tuple[object, object]:
        return self.settings_panel.config(), self.settings_panel.line_style()

    def _has_unsaved_work(self) -> bool:
        """An exported drawing counts as kept. A saved project also has to match its settings."""
        if self._controller.has_unsaved_drawing:
            return True
        return self._saved_settings is not None and self._saved_settings != self._current_settings()

    def _protect_work(self, action: Callable[[], None]) -> None:
        """Offer to save unsaved work before an action that would lose it."""
        if not self._has_unsaved_work():
            action()
            return
        answer = self._ask_about_unsaved_work()
        if answer == QMessageBox.StandardButton.Discard:
            action()
        elif answer == QMessageBox.StandardButton.Save:
            self._after_saving = action  # runs once the file is written, and not on failure
            if not self._save_project():
                self._after_saving = None

    def _ask_about_unsaved_work(self) -> QMessageBox.StandardButton:
        return QMessageBox.question(
            self,
            "Unsaved Work",
            "Your current work has not been saved. Do you want to save it as a project?",
            QMessageBox.StandardButton.Save
            | QMessageBox.StandardButton.Discard
            | QMessageBox.StandardButton.Cancel,
            QMessageBox.StandardButton.Save,
        )

    @Slot()
    def _choose_image(self) -> None:
        patterns = " ".join(f"*{extension}" for extension in self._controller.supported_extensions)
        file_name, _ = QFileDialog.getOpenFileName(
            self, "Open Image", self._last_folder, f"Images ({patterns})"
        )
        if file_name:
            path = Path(file_name)
            self._last_folder = str(path.parent)
            self._protect_work(lambda: self._controller.open_image(path))

    @Slot()
    def _choose_project(self) -> None:
        extension = self._controller.project_extension
        file_name, _ = QFileDialog.getOpenFileName(
            self, "Open Project", self._last_folder, f"LineArt Studio projects (*{extension})"
        )
        if file_name:
            path = Path(file_name)
            self._last_folder = str(path.parent)
            self._protect_work(lambda: self._controller.open_project(path))

    @Slot()
    def _save_project(self) -> bool:
        """Save, asking for a file name if necessary. Return whether saving has begun."""
        path = self._controller.project_path
        if path is None:
            return self._save_project_as()
        self._save_project_to(path)
        return True

    @Slot()
    def _save_project_as(self) -> bool:
        extension = self._controller.project_extension
        path = self._ask_save_path("Save Project", "LineArt Studio project", extension)
        if path is None:
            return False
        self._save_project_to(path)
        return True

    def _save_project_to(self, path: Path) -> None:
        self.show_status(f"Saving {path.name}…")
        self._controller.save_project(
            path, self.settings_panel.config(), self.settings_panel.line_style()
        )

    @Slot()
    def _export(self) -> None:
        result = self._controller.result
        if result is None:
            return
        dialog = ExportDialog(result, self)
        is_accepted = dialog.exec() == ExportDialog.DialogCode.Accepted
        options = replace(dialog.options(), style=self.settings_panel.line_style())
        dialog.deleteLater()
        if not is_accepted:
            return
        name = options.format.upper()
        path = self._ask_save_path("Export", f"{name} file", f".{options.format}")
        if path is not None:
            self.show_status(f"Exporting {path.name}…")
            self._controller.export(path, options)

    def _ask_save_path(self, title: str, description: str, extension: str) -> Path | None:
        """Ask where to save, suggesting the name of the project or image."""
        base = self._controller.project_path or self._controller.source_path
        suggestion = "" if base is None else f"{base.stem}{extension}"
        file_name, _ = QFileDialog.getSaveFileName(
            self, title, str(Path(self._last_folder, suggestion)), f"{description} (*{extension})"
        )
        if not file_name:
            return None
        path = Path(file_name)
        if path.suffix.lower() != extension:
            path = path.with_name(path.name + extension)
            # The file dialog only asked about the name without the extension.
            if path.exists() and not self._confirm_replacing(path):
                return None
        self._last_folder = str(path.parent)
        return path

    def _confirm_replacing(self, path: Path) -> bool:
        answer = QMessageBox.question(
            self, "Replace File", f"“{path.name}” already exists. Do you want to replace it?"
        )
        return answer == QMessageBox.StandardButton.Yes

    @Slot(object)
    def _on_export_finished(self, path: Path) -> None:
        self.show_status(f"Exported {path}")

    @Slot(str)
    def _on_export_failed(self, message: str) -> None:
        self.show_status("The drawing could not be exported")
        self._show_warning("Export", message)

    @Slot(object)
    def _on_project_opened(self, opened: OpenedProject) -> None:
        project = opened.project
        if opened.document is None:
            self.workspace.show_missing_source(project.source.path.name)
        else:
            self.workspace.show_source(opened.document)
        if project.result is not None:
            self.workspace.show_result(project.result)
        self.settings_panel.set_image_available(opened.document is not None)
        self.settings_panel.set_config(project.settings)
        self.settings_panel.set_line_style(project.style)
        self._saved_settings = self._current_settings()
        self._update_work_state()
        self.show_status(f"Opened {opened.path.name}")
        if opened.warning:
            self._show_warning("Open Project", opened.warning)

    @Slot(str)
    def _on_project_open_failed(self, message: str) -> None:
        self.show_status("The project could not be opened")
        self._show_warning("Open Project", message)

    @Slot(object)
    def _on_project_saved(self, path: Path) -> None:
        self._saved_settings = self._current_settings()
        self._update_work_state()
        self.show_status(f"Saved {path}")
        action, self._after_saving = self._after_saving, None
        if action is not None:
            action()

    @Slot(str)
    def _on_project_save_failed(self, message: str) -> None:
        self._after_saving = None
        self.show_status("The project could not be saved")
        self._show_warning("Save Project", message)

    @Slot(str)
    def _on_image_loading(self, name: str) -> None:
        self.show_status(f"Opening {name}…")

    @Slot(object)
    def _on_image_loaded(self, document: ImageDocument) -> None:
        self._saved_settings = None
        self.workspace.show_source(document)
        self.settings_panel.set_image_available(True)
        self._update_work_state()
        self.show_status(f"Opened {document.source_path.name}")

    @Slot(str)
    def _on_image_failed(self, message: str) -> None:
        self.show_status("The image could not be opened")
        self._show_warning("Open Image", message)

    @Slot()
    def _on_generation_started(self) -> None:
        self.settings_panel.generate_button.setEnabled(False)
        self.show_status("Generating line art…")

    @Slot(object)
    def _on_generation_finished(self, result: LineArtResult) -> None:
        self.settings_panel.generate_button.setEnabled(True)
        self.workspace.show_result(result)
        self._update_work_state()
        if result.paths:
            self.show_status(" ".join(("Line art generated.", *result.notes)))
        else:
            self.show_status(
                "No lines found. Try more detail or density, or a shorter minimum length."
            )

    @Slot(str)
    def _on_generation_failed(self, message: str) -> None:
        self.settings_panel.generate_button.setEnabled(True)
        self.show_status("Line art could not be generated")
        self._show_warning("Generate", message)

    @Slot()
    def _show_about(self) -> None:
        QMessageBox.about(
            self,
            "About LineArt Studio",
            f"<h3>LineArt Studio {QApplication.applicationVersion()}</h3>"
            "<p>Turns photographs into editable vector line art. Everything runs on this "
            "computer; nothing is uploaded.</p>"
            "<p>Uses Qt and PySide6 (LGPL), OpenCV, NumPy, Pillow, and Python. The licenses are "
            "in THIRD_PARTY_NOTICES.txt next to the program.</p>",
        )

    def _show_warning(self, title: str, message: str) -> None:
        dialog = QMessageBox(
            QMessageBox.Icon.Warning,
            title,
            message,
            QMessageBox.StandardButton.Ok,
            self,
        )
        dialog.setTextFormat(Qt.TextFormat.PlainText)
        dialog.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        dialog.open()

    def _update_work_state(self) -> None:
        """Match the title and file actions to the current work."""
        base = self._controller.project_path or self._controller.source_path
        self.setWindowTitle(f"{base.name} – LineArt Studio" if base else "LineArt Studio")
        self.save_action.setEnabled(base is not None)
        self.save_as_action.setEnabled(base is not None)
        result = self._controller.result
        self.export_action.setEnabled(result is not None and bool(result.paths))

    @Slot()
    def _update_view_state(self) -> None:
        """Match the zoom display and view actions to the preview."""
        view = self.workspace.active_viewer.transform
        self.zoom_label.setText("" if view is None else f"Zoom: {view.scale:.0%}")
        self.zoom_in_action.setEnabled(view is not None and view.can_zoom_in)
        self.zoom_out_action.setEnabled(view is not None and view.can_zoom_out)
        self.actual_size_action.setEnabled(view is not None)
        self.reset_view_action.setEnabled(view is not None)

    def _build_central_area(self) -> None:
        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.setContentsMargins(8, 8, 8, 8)
        splitter.setChildrenCollapsible(False)
        splitter.addWidget(self.workspace)
        splitter.addWidget(self.settings_panel)
        # Extra width goes to the previews; the settings panel keeps its size.
        splitter.setStretchFactor(0, 1)
        splitter.setStretchFactor(1, 0)
        self.setCentralWidget(splitter)

    def _build_actions(self) -> None:
        self.open_action = QAction("&Open Image…", self)
        self.open_action.setShortcut(QKeySequence(QKeySequence.StandardKey.Open))
        self.open_action.triggered.connect(self._choose_image)
        self.open_project_action = self._action(
            "Open &Project…", self._choose_project, "Ctrl+Shift+O"
        )
        self.save_action = self._action("&Save Project", self._save_project, "Ctrl+S")
        self.save_as_action = self._action(
            "Save Project &As…", self._save_project_as, "Ctrl+Shift+S"
        )
        self.export_action = self._action("&Export…", self._export, "Ctrl+E")
        self.reset_action = self._unavailable_action("&Reset")
        self.zoom_in_action = self._action(
            "Zoom &In", lambda: self.workspace.active_viewer.zoom_in(), "Ctrl++", "Ctrl+="
        )
        self.zoom_out_action = self._action(
            "Zoom &Out", lambda: self.workspace.active_viewer.zoom_out(), "Ctrl+-"
        )
        self.actual_size_action = self._action(
            "&Actual Size (100%)", lambda: self.workspace.active_viewer.show_actual_size(), "Ctrl+1"
        )
        self.reset_view_action = self._action(
            "&Reset View (Fit)", lambda: self.workspace.active_viewer.reset_view(), "Ctrl+0"
        )
        view_actions = [
            self.zoom_in_action,
            self.zoom_out_action,
            self.actual_size_action,
            self.reset_view_action,
        ]
        self.exit_action = QAction("E&xit", self)
        self.exit_action.setShortcut(QKeySequence("Ctrl+Q"))
        self.exit_action.triggered.connect(self.close)

        file_menu = self.menuBar().addMenu("&File")
        file_menu.setToolTipsVisible(True)
        file_menu.addActions([self.open_action, self.open_project_action])
        file_menu.addSeparator()
        file_menu.addActions([self.save_action, self.save_as_action])
        file_menu.addSeparator()
        file_menu.addAction(self.export_action)
        file_menu.addSeparator()
        file_menu.addAction(self.exit_action)
        edit_menu = self.menuBar().addMenu("&Edit")
        edit_menu.setToolTipsVisible(True)
        edit_menu.addAction(self.reset_action)
        self.menuBar().addMenu("&View").addActions(view_actions)
        help_menu = self.menuBar().addMenu("&Help")
        help_menu.addAction(self._action("&About LineArt Studio", self._show_about))

        toolbar = self.addToolBar("Main toolbar")
        toolbar.setMovable(False)
        toolbar.toggleViewAction().setEnabled(False)
        toolbar.addActions(
            [self.open_action, self.save_action, self.export_action, self.reset_action]
        )

        toolbar.addSeparator()
        toolbar.addActions(view_actions)

    def _action(self, text: str, slot: Callable[[], None], *shortcuts: str) -> QAction:
        action = QAction(text, self)
        action.setShortcuts([QKeySequence(shortcut) for shortcut in shortcuts])
        action.triggered.connect(slot)
        return action

    def _unavailable_action(self, text: str) -> QAction:
        """Create a disabled action for a feature that does not exist yet."""
        action = QAction(text, self)
        action.setToolTip(f"{text.replace('&', '')} is not implemented yet")
        action.setEnabled(False)
        return action
