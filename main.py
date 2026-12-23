"""Entry point: connects the application startup, controller, and main window."""

import sys

from PySide6.QtWidgets import QApplication

from app.app_controller import AppController
from app.application import run
from ui.main_window import MainWindow


def create_window() -> MainWindow:
    """Create the main window with its controller."""
    controller = AppController()
    QApplication.instance().aboutToQuit.connect(controller.shutdown)
    return MainWindow(controller)


if __name__ == "__main__":
    sys.exit(run(sys.argv, create_window))
