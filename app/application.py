"""Application startup."""

import logging
import sys
from collections.abc import Callable, Sequence
from pathlib import Path
from types import TracebackType

from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication, QWidget

from app import __version__
from app.logging_config import configure_logging

APP_NAME = "LineArt Studio"
_ICON = Path(__file__).with_name("icon.png")

logger = logging.getLogger(__name__)


def create_application(argv: Sequence[str]) -> QApplication:
    """Create the Qt application with its metadata."""
    application = QApplication(list(argv))
    application.setApplicationName(APP_NAME)
    application.setApplicationVersion(__version__)
    application.setWindowIcon(QIcon(str(_ICON)))
    return application


def run(argv: Sequence[str], create_window: Callable[[], QWidget]) -> int:
    """Show the main window, run until it closes, and return a process exit code.

    The window is passed in as a factory so this layer does not depend on the UI package.
    """
    log_path = configure_logging()
    sys.excepthook = _log_unhandled_exception  # also receives errors raised in Qt slots
    logger.info("Starting %s %s (log file: %s)", APP_NAME, __version__, log_path or "unavailable")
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
