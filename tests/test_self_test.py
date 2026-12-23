"""Tests for the check of a finished installation."""

import json
from pathlib import Path

import pytest

from app import self_test
from main import main


def test_self_test_passes_and_writes_a_report(tmp_path: Path) -> None:
    assert main(["program", "--self-test", str(tmp_path)]) == 0
    report = json.loads((tmp_path / "self-test.json").read_text(encoding="utf-8"))
    assert report["passed"]
    assert len(report["checks"]) == 9
    assert report["checks"]["no network"] == "ok"


def test_self_test_reports_failures(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def fail(*args: object) -> None:
        raise OSError("disk full")

    monkeypatch.setattr(self_test, "export_line_art", fail)
    assert main(["program", "--self-test", str(tmp_path)]) == 1
    report = json.loads((tmp_path / "self-test.json").read_text(encoding="utf-8"))
    assert not report["passed"]
    assert report["checks"]["flow"] == "FAILED: OSError: disk full"
    assert report["checks"]["load png"].startswith("ok")
