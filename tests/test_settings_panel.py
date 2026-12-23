"""Tests for the generation settings."""

import pytest
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QColorDialog
from pytestqt.qtbot import QtBot

from core.models.contour_config import ContourConfig
from core.models.emphasis_config import EmphasisConfig
from core.models.line_style import LineStyle
from core.models.multi_line_config import MultiLineConfig
from core.models.shading_config import FlowConfig, HatchingConfig
from core.models.single_line_config import SingleLineConfig
from ui.panels.settings_panel import Mode, SettingsPanel, Style


@pytest.fixture
def panel(qtbot: QtBot) -> SettingsPanel:
    widget = SettingsPanel()
    qtbot.addWidget(widget)
    widget.show()
    return widget


@pytest.mark.parametrize(
    ("style", "shading"),
    [
        (Style.CONTOURS, None),
        (Style.FLOW, FlowConfig()),
        (Style.HATCHING, HatchingConfig()),
    ],
)
def test_each_style_starts_with_engine_defaults(
    panel: SettingsPanel, style: Style, shading: FlowConfig | HatchingConfig | None
) -> None:
    panel.style_box.setCurrentText(style)
    assert panel.config() == MultiLineConfig(ContourConfig(), shading)
    assert panel.texture_slider.isVisible()
    assert panel.focus_slider.isVisible()


def test_every_visible_control_changes_the_settings(panel: SettingsPanel) -> None:
    panel.style_box.setCurrentText(Style.FLOW)
    panel.density_slider.setValue(70)
    panel.max_length_box.setValue(5)
    panel.outlines_box.setChecked(False)
    assert panel.config() == MultiLineConfig(None, FlowConfig(density=70, max_length_percent=5))

    panel.style_box.setCurrentText(Style.HATCHING)
    panel.angle_slider.setValue(120)
    panel.cross_box.setChecked(True)
    panel.outlines_box.setChecked(True)
    panel.detail_slider.setValue(30)
    panel.min_length_box.setValue(4)
    assert panel.config() == MultiLineConfig(
        ContourConfig(detail=30, min_length_percent=4),
        HatchingConfig(density=70, angle=120, cross=True),
    )


def test_only_relevant_controls_are_visible(panel: SettingsPanel) -> None:
    controls = {
        "density": panel.density_slider,
        "length": panel.max_length_box,
        "angle": panel.angle_slider,
        "outlines": panel.outlines_box,
        "detail": panel.detail_slider,
    }

    def visible() -> set[str]:
        return {name for name, control in controls.items() if control.isVisible()}

    assert visible() == {"detail"}
    panel.style_box.setCurrentText(Style.FLOW)
    assert visible() == {"density", "length", "outlines", "detail"}
    panel.outlines_box.setChecked(False)
    assert visible() == {"density", "length", "outlines"}
    panel.style_box.setCurrentText(Style.HATCHING)
    assert visible() == {"density", "angle", "outlines"}
    panel.style_box.setCurrentText(Style.CONTOURS)  # outlines are the drawing itself here
    assert visible() == {"detail"}


def test_single_line_mode_has_its_own_settings(panel: SettingsPanel) -> None:
    panel.style_box.setCurrentText(Style.HATCHING)
    panel.mode_box.setCurrentText(Mode.SINGLE_LINE)
    assert panel.config() == SingleLineConfig()
    panel.single_detail_slider.setValue(45)
    panel.min_piece_box.setValue(8)
    panel.texture_slider.setValue(20)
    panel.focus_slider.setValue(90)
    panel.color_box.setChecked(False)
    emphasis = EmphasisConfig(texture_reduction=20, subject_focus=90, color_edges=False)
    assert panel.config() == SingleLineConfig(detail=45, min_component_percent=8, emphasis=emphasis)
    for control in (panel.style_box, panel.density_slider, panel.outlines_box, panel.detail_slider):
        assert not control.isVisible()
    panel.mode_box.setCurrentText(Mode.MULTI_LINE)
    assert isinstance(panel.config(), MultiLineConfig)
    assert panel.style_box.isVisible()
    assert not panel.min_piece_box.isVisible()


def test_marked_subject_is_used_until_cleared_or_another_image(panel: SettingsPanel) -> None:
    area = (0.1, 0.2, 0.5, 0.6)
    assert not panel.mark_button.isEnabled()
    panel.set_image_available(True)
    panel.mark_button.click()
    panel.set_subject_area(area)
    assert not panel.mark_button.isChecked()
    assert panel.config().emphasis.subject_area == area
    assert "marked area is the subject" in panel.subject_label.text()
    panel.focus_slider.setValue(0)
    assert "Raise Subject focus" in panel.subject_label.text()
    panel.clear_mark_button.click()
    assert panel.config().emphasis.subject_area is None
    panel.set_subject_area(area)
    panel.set_image_available(True)
    assert panel.config().emphasis.subject_area is None


def test_line_style_is_announced_without_generating(panel: SettingsPanel, qtbot: QtBot) -> None:
    generated, styles = [], []
    panel.generate_requested.connect(generated.append)
    panel.line_style_changed.connect(styles.append)
    panel.thickness_slider.setValue(180)
    panel.brush_slider.setValue(20)
    panel.set_line_style(LineStyle(60, "#aa3300", 90))
    assert LineStyle(180, "#000000", 20) in styles
    assert styles[-1] == panel.line_style() == LineStyle(60, "#aa3300", 90)
    assert generated == []


def test_color_dialog_sets_line_color(
    panel: SettingsPanel, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(QColorDialog, "getColor", lambda *args: QColor("#1E90FF"))
    panel.color_button.click()
    assert panel.line_style().color == "#1e90ff"
    monkeypatch.setattr(QColorDialog, "getColor", lambda *args: QColor())  # cancelled
    panel.color_button.click()
    assert panel.line_style().color == "#1e90ff"


def test_brush_is_only_offered_for_multiple_lines(panel: SettingsPanel) -> None:
    assert panel.brush_slider.isVisibleTo(panel)
    panel.mode_box.setCurrentText(Mode.SINGLE_LINE)
    assert not panel.brush_slider.isVisibleTo(panel)
    assert panel.thickness_slider.isVisibleTo(panel)
