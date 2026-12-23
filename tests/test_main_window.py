"""Headless tests for the main-window shell."""

import pytest
from pytestqt.qtbot import QtBot

from ui.main_window import MINIMUM_SIZE, MainWindow


@pytest.fixture
def window(qtbot: QtBot) -> MainWindow:
    main_window = MainWindow()
    qtbot.addWidget(main_window)
    with qtbot.waitExposed(main_window):
        main_window.show()
    return main_window


def test_unimplemented_actions_are_disabled_and_explained(window: MainWindow) -> None:
    for action in (
        window.open_action,
        window.save_action,
        window.export_action,
        window.reset_action,
    ):
        assert not action.isEnabled(), action.text()
        assert "not implemented yet" in action.toolTip()


def test_exit_action_closes_window(window: MainWindow) -> None:
    window.exit_action.trigger()
    assert not window.isVisible()


def test_window_cannot_shrink_below_minimum(window: MainWindow) -> None:
    window.resize(100, 100)
    assert window.size() == MINIMUM_SIZE


def test_extra_width_goes_to_equal_previews(window: MainWindow, qtbot: QtBot) -> None:
    window.resize(1000, 600)
    qtbot.waitUntil(lambda: window.centralWidget().width() == 1000)
    settings_width = window.settings_panel.width()
    workspace_width = window.workspace.width()

    window.resize(1500, 900)
    qtbot.waitUntil(lambda: window.centralWidget().width() == 1500)

    assert window.settings_panel.width() == settings_width
    assert window.workspace.width() == workspace_width + 500
    source, generated = window.workspace.source_area, window.workspace.generated_area
    assert abs(source.width() - generated.width()) <= 1


def test_status_message_is_displayed(window: MainWindow) -> None:
    window.show_status("Loading")
    assert window.status_label.text() == "Loading"
    assert window.status_label.isVisible()
