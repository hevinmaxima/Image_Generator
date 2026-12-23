"""Main window shell."""

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QAction, QKeySequence
from PySide6.QtWidgets import QLabel, QMainWindow, QSplitter, QWidget

from ui.panels.settings_panel import SettingsPanel
from ui.widgets.preview_workspace import PreviewWorkspace

MINIMUM_SIZE = QSize(800, 500)
DEFAULT_SIZE = QSize(1200, 760)


class MainWindow(QMainWindow):
    """Arranges the actions, preview workspace, settings panel, and status area."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("LineArt Studio")
        self.setMinimumSize(MINIMUM_SIZE)
        self.resize(DEFAULT_SIZE)

        self.workspace = PreviewWorkspace()
        self.settings_panel = SettingsPanel()
        self._build_central_area()
        self._build_actions()

        self.status_label = QLabel()
        self.statusBar().addWidget(self.status_label, 1)
        self.show_status("Ready")

    def show_status(self, message: str) -> None:
        """Show a lasting message in the status area."""
        self.status_label.setText(message)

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
        self.open_action = self._unavailable_action("&Open…", QKeySequence.StandardKey.Open)
        self.save_action = self._unavailable_action("&Save Project", QKeySequence.StandardKey.Save)
        self.export_action = self._unavailable_action("&Export…")
        self.reset_action = self._unavailable_action("&Reset")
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

        toolbar = self.addToolBar("Main toolbar")
        toolbar.setMovable(False)
        toolbar.toggleViewAction().setEnabled(False)
        toolbar.addActions(
            [self.open_action, self.save_action, self.export_action, self.reset_action]
        )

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
