"""Tests for logging configuration."""

import json
import logging
from collections.abc import Iterator
from pathlib import Path

import pytest

from app.logging_config import configure_logging


@pytest.fixture(autouse=True)
def restore_root_logger() -> Iterator[None]:
    root = logging.getLogger()
    handlers, level = list(root.handlers), root.level
    yield
    for handler in list(root.handlers):
        if handler not in handlers:
            root.removeHandler(handler)
            handler.close()
    root.setLevel(level)


def _entries(path: Path | None) -> list[dict[str, str]]:
    assert path is not None
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def test_reconfiguring_does_not_duplicate_entries(tmp_path: Path) -> None:
    configure_logging(tmp_path)
    path = configure_logging(tmp_path)
    logging.getLogger("test").info("Opened %s", "фото.jpg")
    entries = _entries(path)
    assert len(entries) == 1
    assert entries[0]["level"] == "INFO"
    assert entries[0]["logger"] == "test"
    assert entries[0]["message"] == "Opened фото.jpg"


def test_exception_traceback_is_one_json_entry(tmp_path: Path) -> None:
    path = configure_logging(tmp_path)
    try:
        raise ValueError("bad input")
    except ValueError:
        logging.getLogger("test").exception("Failed")
    entries = _entries(path)
    assert len(entries) == 1
    assert "ValueError: bad input" in entries[0]["exception"]


def test_unwritable_log_location_falls_back_to_console(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    blocker = tmp_path / "not-a-directory"
    blocker.write_text("x", encoding="utf-8")
    assert configure_logging(blocker) is None
    assert "Cannot write log file" in capsys.readouterr().err
