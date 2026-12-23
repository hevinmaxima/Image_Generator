"""Application startup."""

import logging
from collections.abc import Callable, Sequence

from PySide6.QtWidgets import QApplication, QWidget

from app.logging_config import configure_logging

APP_NAME = "LineArt Studio"

logger = logging.getLogger(__name__)


def create_application(argv: Sequence[str]) -> QApplication:
    """Create the Qt application with its metadata."""
    application = QApplication(list(argv))
    application.setApplicationName(APP_NAME)
    return application


def run(argv: Sequence[str], create_window: Callable[[], QWidget]) -> int:
    """Show the main window, run until it closes, and return a process exit code.

    The window is passed in as a factory so this layer does not depend on the UI package.
    """
    log_path = configure_logging()
    logger.info("Starting %s (log file: %s)", APP_NAME, log_path or "unavailable")
    try:
        application = create_application(argv)
        window = create_window()
        window.show()
    except Exception:
        logger.exception("Application startup failed")
        return 1
    exit_code = application.exec()
    logger.info("Application closed (exit code: %d)", exit_code)
    return exit_code
