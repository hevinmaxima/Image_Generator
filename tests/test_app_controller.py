"""Tests for background image loading."""

import threading
from collections.abc import Iterator
from pathlib import Path

import numpy as np
import pytest
from pytestqt.qtbot import QtBot

from app import app_controller
from app.app_controller import AppController
from core.models.image_document import ImageDocument


@pytest.fixture
def controller(qtbot: QtBot) -> Iterator[AppController]:
    instance = AppController()
    yield instance
    instance.shutdown()


def _document(path: Path) -> ImageDocument:
    return ImageDocument(np.zeros((1, 1, 3), dtype=np.uint8), path, "PNG")


def test_loads_off_ui_thread_and_reports_on_it(
    controller: AppController, qtbot: QtBot, monkeypatch: pytest.MonkeyPatch
) -> None:
    threads = {}

    def load(path: Path) -> ImageDocument:
        threads["load"] = threading.current_thread()
        return _document(path)

    monkeypatch.setattr(app_controller, "load_image", load)
    controller.image_loaded.connect(lambda _: threads.update(report=threading.current_thread()))
    with qtbot.waitSignal(controller.image_loaded):
        controller.open_image(Path("a.png"))
    assert threads["load"] is not threading.main_thread()
    assert threads["report"] is threading.main_thread()


def test_newer_request_replaces_older_one(
    controller: AppController, qtbot: QtBot, monkeypatch: pytest.MonkeyPatch
) -> None:
    started, release = threading.Event(), threading.Event()

    def load(path: Path) -> ImageDocument:
        if path.name == "old.png":
            started.set()
            release.wait(5)
        return _document(path)

    monkeypatch.setattr(app_controller, "load_image", load)
    loaded = []
    controller.image_loaded.connect(lambda document: loaded.append(document.source_path.name))
    controller.open_image(Path("old.png"))
    assert started.wait(5)
    controller.open_image(Path("new.png"))
    release.set()
    qtbot.waitUntil(lambda: bool(loaded))
    assert loaded == ["new.png"]


def test_unexpected_error_is_reported(
    controller: AppController, qtbot: QtBot, monkeypatch: pytest.MonkeyPatch
) -> None:
    def load(path: Path) -> ImageDocument:
        raise RuntimeError("internal detail")

    monkeypatch.setattr(app_controller, "load_image", load)
    with qtbot.waitSignal(controller.image_failed) as signal:
        controller.open_image(Path("a.png"))
    assert "a.png" in signal.args[0]
    assert "internal detail" not in signal.args[0]
