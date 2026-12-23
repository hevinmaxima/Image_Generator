"""Application startup."""

import logging
import sys
from collections.abc import Callable, Sequence
from types import TracebackType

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
    sys.excepthook = _log_unhandled_exception  # also receives errors raised in Qt slots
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


def _log_unhandled_exception(
    kind: type[BaseException], error: BaseException, traceback: TracebackType | None
) -> None:
    if issubclass(kind, KeyboardInterrupt):
        sys.__excepthook__(kind, error, traceback)
        return
    logger.critical("Unhandled error", exc_info=(kind, error, traceback))
