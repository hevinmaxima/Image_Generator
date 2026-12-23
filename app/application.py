"""Application startup."""

import logging
from collections.abc import Sequence

from PySide6.QtWidgets import QApplication

from app.logging_config import configure_logging

APP_NAME = "LineArt Studio"

logger = logging.getLogger(__name__)


def create_application(argv: Sequence[str]) -> QApplication:
    """Create the Qt application with its metadata."""
    application = QApplication(list(argv))
    application.setApplicationName(APP_NAME)
    return application


def run(argv: Sequence[str]) -> int:
    """Start the application and return a process exit code.

    There is no main window yet, so this checks that Qt starts and then exits.
    """
    log_path = configure_logging()
    logger.info("Starting %s (log file: %s)", APP_NAME, log_path or "unavailable")
    try:
        create_application(argv)
    except Exception:
        logger.exception("Application startup failed")
        return 1
    logger.info("Startup check passed; the main window is not implemented yet. Exiting.")
    return 0
