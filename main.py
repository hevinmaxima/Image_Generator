"""Entry point: connects the application startup, controller, and main window."""

import sys
from pathlib import Path

from PySide6.QtWidgets import QApplication

from app.app_controller import AppController
from app.application import run
from app.logging_config import configure_logging
from app.self_test import run_self_test
from ui.main_window import MainWindow

_SELF_TEST = "--self-test"


def create_window() -> MainWindow:
    """Create the main window with its controller."""
    controller = AppController()
    QApplication.instance().aboutToQuit.connect(controller.shutdown)
    return MainWindow(controller)


def main(arguments: list[str]) -> int:
    if len(arguments) == 3 and arguments[1] == _SELF_TEST:
        configure_logging()
        return run_self_test(Path(arguments[2]))
    return run(arguments, create_window)


if __name__ == "__main__":
    sys.exit(main(sys.argv))
