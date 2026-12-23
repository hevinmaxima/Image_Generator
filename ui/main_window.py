"""Main window."""

from collections.abc import Callable
from pathlib import Path

from PySide6.QtCore import QSize, Qt, Slot
from PySide6.QtGui import QAction, QKeySequence
from PySide6.QtWidgets import (
    QFileDialog,
    QLabel,
    QMainWindow,
    QMessageBox,
    QSizePolicy,
    QSplitter,
    QWidget,
)

from app.app_controller import AppController
from core.models.image_document import ImageDocument
from core.models.line_art import LineArtResult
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
        self.setWindowTitle("LineArt Studio")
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
        self.workspace.source_viewer.view_changed.connect(self._update_view_state)
        self._update_view_state()

        controller.image_loading.connect(self._on_image_loading)
        controller.image_loaded.connect(self._on_image_loaded)
        controller.image_failed.connect(self._on_image_failed)
        self.settings_panel.generate_requested.connect(controller.generate)
        controller.generation_started.connect(self._on_generation_started)
        controller.generation_finished.connect(self._on_generation_finished)
        controller.generation_failed.connect(self._on_generation_failed)

    def show_status(self, message: str) -> None:
        """Show a lasting message in the status area."""
        self.status_label.setText(message)
        self.status_label.setToolTip(message)

    @Slot()
    def _choose_image(self) -> None:
        patterns = " ".join(f"*{extension}" for extension in self._controller.supported_extensions)
        file_name, _ = QFileDialog.getOpenFileName(
            self, "Open Image", self._last_folder, f"Images ({patterns})"
        )
        if file_name:
            path = Path(file_name)
            self._last_folder = str(path.parent)
            self._controller.open_image(path)

    @Slot(str)
    def _on_image_loading(self, name: str) -> None:
        self.show_status(f"Opening {name}…")

    @Slot(object)
    def _on_image_loaded(self, document: ImageDocument) -> None:
        self.workspace.show_source(document)
        self.settings_panel.generate_button.setEnabled(True)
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

    @Slot()
    def _update_view_state(self) -> None:
        """Match the zoom display and view actions to the source viewer."""
        view = self.workspace.source_viewer.transform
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
        self.save_action = self._unavailable_action("&Save Project", QKeySequence.StandardKey.Save)
        self.export_action = self._unavailable_action("&Export…")
        self.reset_action = self._unavailable_action("&Reset")
        viewer = self.workspace.source_viewer
        self.zoom_in_action = self._view_action("Zoom &In", viewer.zoom_in, "Ctrl++", "Ctrl+=")
        self.zoom_out_action = self._view_action("Zoom &Out", viewer.zoom_out, "Ctrl+-")
        self.actual_size_action = self._view_action(
            "&Actual Size (100%)", viewer.show_actual_size, "Ctrl+1"
        )
        self.reset_view_action = self._view_action("&Reset View (Fit)", viewer.reset_view, "Ctrl+0")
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
        file_menu.addActions([self.open_action, self.save_action, self.export_action])
        file_menu.addSeparator()
        file_menu.addAction(self.exit_action)
        edit_menu = self.menuBar().addMenu("&Edit")
        edit_menu.setToolTipsVisible(True)
        edit_menu.addAction(self.reset_action)
        self.menuBar().addMenu("&View").addActions(view_actions)

        toolbar = self.addToolBar("Main toolbar")
        toolbar.setMovable(False)
        toolbar.toggleViewAction().setEnabled(False)
        toolbar.addActions(
            [self.open_action, self.save_action, self.export_action, self.reset_action]
        )

        toolbar.addSeparator()
        toolbar.addActions(view_actions)

    def _view_action(self, text: str, slot: Callable[[], None], *shortcuts: str) -> QAction:
        action = QAction(text, self)
        action.setShortcuts([QKeySequence(shortcut) for shortcut in shortcuts])
        action.triggered.connect(slot)
        return action

    def _unavailable_action(
        self, text: str, shortcut: QKeySequence.StandardKey | None = None
    ) -> QAction:
        """Create a disabled action for a feature that does not exist yet."""
        action = QAction(text, self)
        if shortcut is not None:
            action.setShortcut(QKeySequence(shortcut))
        name = text.replace("&", "").rstrip("…")
        action.setToolTip(f"{name} is not implemented yet")
        action.setEnabled(False)
        return action
