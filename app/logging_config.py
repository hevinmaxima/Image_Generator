"""Logging setup: readable console output and a structured JSON Lines file."""

import json
import logging
import os
from datetime import UTC, datetime
from logging.handlers import RotatingFileHandler
from pathlib import Path

LOG_FILE_NAME = "lineart-studio.log"
_MAX_BYTES = 1_000_000
_BACKUP_COUNT = 3
_HANDLER_PREFIX = "lineart-studio-"


class JsonLinesFormatter(logging.Formatter):
    """Format each log record as one JSON object."""

    def format(self, record: logging.LogRecord) -> str:
        entry = {
            "time": datetime.fromtimestamp(record.created, UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        if record.exc_info:
            entry["exception"] = self.formatException(record.exc_info)
        return json.dumps(entry, ensure_ascii=False)


def default_log_dir() -> Path:
    """Return the per-user log directory, outside the source tree."""
    local_app_data = os.environ.get("LOCALAPPDATA")
    base = Path(local_app_data) if local_app_data else Path.home() / ".local" / "state"
    return base / "LineArtStudio" / "logs"


def configure_logging(log_dir: Path | None = None, level: int = logging.INFO) -> Path | None:
    """Configure root logging and return the log file path.

    Calling this again replaces the handlers it installed earlier and leaves others alone.
    If the log file cannot be opened, logging continues on the console and None is returned.
    """
    root = logging.getLogger()
    for handler in list(root.handlers):
        if (handler.get_name() or "").startswith(_HANDLER_PREFIX):
            root.removeHandler(handler)
            handler.close()
    root.setLevel(level)

    console = logging.StreamHandler()
    console.set_name(f"{_HANDLER_PREFIX}console")
    console.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
    root.addHandler(console)

    log_path = (log_dir or default_log_dir()) / LOG_FILE_NAME
    try:
        log_path.parent.mkdir(parents=True, exist_ok=True)
        file_handler = RotatingFileHandler(
            log_path, maxBytes=_MAX_BYTES, backupCount=_BACKUP_COUNT, encoding="utf-8"
        )
    except OSError as error:
        logging.getLogger(__name__).warning("Cannot write log file %s: %s", log_path, error)
        return None
    file_handler.set_name(f"{_HANDLER_PREFIX}file")
    file_handler.setFormatter(JsonLinesFormatter())
    root.addHandler(file_handler)
    return log_path
