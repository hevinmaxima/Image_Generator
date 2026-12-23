"""Generation settings."""

from enum import StrEnum

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor, QIcon, QPixmap
from PySide6.QtWidgets import (
    QCheckBox,
    QColorDialog,
    QComboBox,
    QDoubleSpinBox,
    QFrame,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QSlider,
    QVBoxLayout,
    QWidget,
)

from core.models.contour_config import ContourConfig
from core.models.emphasis_config import Area, EmphasisConfig
from core.models.line_style import LineStyle
from core.models.multi_line_config import MultiLineConfig
from core.models.shading_config import FlowConfig, HatchingConfig
from core.models.single_line_config import SingleLineConfig

_INITIAL_BRUSH = 50


class Mode(StrEnum):
    """Generation modes, named as shown to the user."""

    MULTI_LINE = "Artistic Multi-Line"
    SINGLE_LINE = "Single Continuous Line"


class Style(StrEnum):
    """Multi-line drawing styles, named as shown to the user."""

    CONTOURS = "Contours"
    FLOW = "Flow lines"
    HATCHING = "Hatching"


class SettingsPanel(QGroupBox):
    """Edits the settings of both modes and requests generation.

    Only the settings that affect the current selection are shown.
    """

    generate_requested = Signal(object)  # MultiLineConfig or SingleLineConfig
    marking_requested = Signal(bool)  # whether the user wants to mark the subject
    subject_area_changed = Signal(object)  # Area or None
    line_style_changed = Signal(object)  # LineStyle; needs no new generation

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__("Settings", parent)
        self.setMinimumWidth(220)
        contours, flow, hatching = ContourConfig(), FlowConfig(), HatchingConfig()
        single = SingleLineConfig()

        self.mode_box = QComboBox()
        self.mode_box.addItems(list(Mode))

        self.style_box = QComboBox()
        self.style_box.addItems(list(Style))

        self.density_slider = _slider(flow.density, "Higher values draw more strokes")
        self.max_length_box = _percent_box(1, 50, 1, flow.max_length_percent)
        self.max_length_box.setToolTip("Measured against the image's longest side")
        self.angle_slider = _slider(int(hatching.angle), "0 is horizontal, 90 is vertical", 180)
        self.cross_box = QCheckBox("&Cross-hatch dark areas")
        self.outlines_box = QCheckBox("Draw &outlines on top")
        self.outlines_box.setChecked(True)

        self.detail_slider = _slider(contours.detail, "Higher values also draw fainter edges")
        self.min_length_box = _percent_box(0, 25, 0.5, contours.min_length_percent)
        self.min_length_box.setToolTip(
            "Shorter outlines are removed. Measured against the image's longest side."
        )

        self.single_detail_slider = _slider(single.detail, "Higher values also draw fainter edges")
        self.min_piece_box = _percent_box(0, 50, 1, single.min_component_percent)
        self.min_piece_box.setToolTip(
            "Separate pieces with less line than this are left out, which saves connections.\n"
            "Measured against the image's longest side."
        )

        self.style_section = _section(_label("&Style", self.style_box), self.style_box)
        self.density_section = _section(*_slider_rows("De&nsity", self.density_slider))
        self.flow_section = _section(
            _label("Ma&ximum stroke length", self.max_length_box), self.max_length_box
        )
        self.hatching_section = _section(
            *_slider_rows("&Angle", self.angle_slider, "°"), self.cross_box
        )
        self.contour_section = _section(
            *_slider_rows("Outline &detail", self.detail_slider),
            _label("Minimum outline &length", self.min_length_box),
            self.min_length_box,
        )

        self.single_line_section = _section(
            *_slider_rows("&Detail", self.single_detail_slider),
            _label("Minimum &piece length", self.min_piece_box),
            self.min_piece_box,
        )

        emphasis = EmphasisConfig()
        self.texture_slider = _slider(
            emphasis.texture_reduction,
            "Higher values remove more fur, foliage, and similar texture",
        )
        self.focus_slider = _slider(
            emphasis.subject_focus,
            "Higher values simplify the background and emphasize the likely subject",
        )
        self.color_box = QCheckBox("Use color differences")
        self.color_box.setChecked(emphasis.color_edges)
        self.color_box.setToolTip("Also outlines areas that differ in color but not in brightness")
        self._subject_area: Area | None = None
        self.mark_button = QPushButton("Mark Su&bject")
        self.mark_button.setCheckable(True)
        self.mark_button.setToolTip("Then drag a box around the subject in the source image")
        self.mark_button.toggled.connect(self.marking_requested)
        self.clear_mark_button = QPushButton("Clea&r")
        self.clear_mark_button.clicked.connect(lambda: self.set_subject_area(None))
        self.subject_label = QLabel()
        self.subject_label.setWordWrap(True)
        mark_row = QWidget()
        mark_layout = QHBoxLayout(mark_row)
        mark_layout.setContentsMargins(0, 0, 0, 0)
        mark_layout.addWidget(self.mark_button)
        mark_layout.addWidget(self.clear_mark_button)
        self.focus_slider.valueChanged.connect(self._update_subject)
        self.emphasis_section = _section(
            *_slider_rows("&Texture reduction", self.texture_slider),
            *_slider_rows("Subject &focus", self.focus_slider),
            self.subject_label,
            mark_row,
            self.color_box,
        )

        self.generate_button = QPushButton("&Generate")
        self.generate_button.clicked.connect(self._request_generation)

        self.thickness_slider = _slider(100, "Compared with the automatic width", 300)
        self.thickness_slider.setMinimum(25)
        self.brush_slider = _slider(
            _INITIAL_BRUSH, "Lines taper and swell like brush strokes. 0 gives even lines."
        )
        self.color_button = QPushButton("Line &color…")
        self.color_button.clicked.connect(self._choose_color)
        self._set_color("#000000")
        self.brush_section = _section(*_slider_rows("&Brush effect", self.brush_slider))
        look_title = QLabel("<b>Line look</b> (applies immediately)")
        self.look_section = _section(
            look_title,
            *_slider_rows("Thic&kness", self.thickness_slider, " %"),
            self.color_button,
        )
        for slider in (self.thickness_slider, self.brush_slider):
            slider.valueChanged.connect(self._announce_line_style)

        # The settings scroll in low windows, while the button always stays visible.
        content = QWidget()
        self._scroll_area = QScrollArea()
        self._scroll_area.setWidgetResizable(True)
        self._scroll_area.setFrameShape(QFrame.Shape.NoFrame)
        self._scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        outer = QVBoxLayout(self)
        outer.addWidget(self._scroll_area)
        outer.addWidget(self.generate_button)

        layout = QVBoxLayout(content)
        layout.setContentsMargins(0, 0, 4, 0)
        for widget in (
            _label("&Mode", self.mode_box),
            self.mode_box,
            self.style_section,
            self.density_section,
            self.flow_section,
            self.hatching_section,
            self.outlines_box,
            self.contour_section,
            self.single_line_section,
            self.emphasis_section,
            self.look_section,
            self.brush_section,
        ):
            layout.addWidget(widget)
        layout.addStretch()
        self._scroll_area.setWidget(content)

        self.mode_box.currentIndexChanged.connect(self._update_sections)
        self.style_box.currentIndexChanged.connect(self._update_sections)
        self.outlines_box.toggled.connect(self._update_sections)
        self._update_sections()
        self.set_image_available(False)

    def set_image_available(self, is_available: bool) -> None:
        """Enable what needs a source image, and forget the area marked in the previous one."""
        self.generate_button.setEnabled(is_available)
        self.mark_button.setEnabled(is_available)
        self.set_subject_area(None)

    def set_subject_area(self, area: Area | None) -> None:
        """Use a marked area, or estimate the subject if there is none."""
        self._subject_area = area
        self.mark_button.setChecked(False)
        self._update_subject()
        self.subject_area_changed.emit(area)

    def config(self) -> MultiLineConfig | SingleLineConfig:
        """Return the settings currently shown."""
        emphasis = EmphasisConfig(
            texture_reduction=self.texture_slider.value(),
            subject_focus=self.focus_slider.value(),
            color_edges=self.color_box.isChecked(),
            subject_area=self._subject_area,
        )
        if self._is_single_line:
            return SingleLineConfig(
                detail=self.single_detail_slider.value(),
                min_component_percent=self.min_piece_box.value(),
                emphasis=emphasis,
            )
        shading: FlowConfig | HatchingConfig | None = None
        if self._style is Style.FLOW:
            shading = FlowConfig(
                density=self.density_slider.value(),
                max_length_percent=self.max_length_box.value(),
            )
        elif self._style is Style.HATCHING:
            shading = HatchingConfig(
                density=self.density_slider.value(),
                angle=self.angle_slider.value(),
                cross=self.cross_box.isChecked(),
            )
        contours = None
        if self._uses_contours:
            contours = ContourConfig(
                detail=self.detail_slider.value(), min_length_percent=self.min_length_box.value()
            )
        return MultiLineConfig(contours=contours, shading=shading, emphasis=emphasis)

    def set_config(self, config: MultiLineConfig | SingleLineConfig) -> None:
        """Show the given settings."""
        self.texture_slider.setValue(config.emphasis.texture_reduction)
        self.focus_slider.setValue(config.emphasis.subject_focus)
        self.color_box.setChecked(config.emphasis.color_edges)
        self.set_subject_area(config.emphasis.subject_area)
        if isinstance(config, SingleLineConfig):
            self.mode_box.setCurrentText(Mode.SINGLE_LINE)
            self.single_detail_slider.setValue(config.detail)
            self.min_piece_box.setValue(config.min_component_percent)
            return
        self.mode_box.setCurrentText(Mode.MULTI_LINE)
        shading, contours = config.shading, config.contours
        style = Style.CONTOURS
        if isinstance(shading, FlowConfig):
            style = Style.FLOW
            self.max_length_box.setValue(shading.max_length_percent)
        elif isinstance(shading, HatchingConfig):
            style = Style.HATCHING
            self.angle_slider.setValue(round(shading.angle))
            self.cross_box.setChecked(shading.cross)
        self.style_box.setCurrentText(style)
        if shading is not None:
            self.density_slider.setValue(shading.density)
            self.outlines_box.setChecked(contours is not None)
        if contours is not None:
            self.detail_slider.setValue(contours.detail)
            self.min_length_box.setValue(contours.min_length_percent)

    @property
    def _is_single_line(self) -> bool:
        return self.mode_box.currentText() == Mode.SINGLE_LINE

    @property
    def _style(self) -> Style:
        return Style(self.style_box.currentText())

    @property
    def _uses_contours(self) -> bool:
        return self._style is Style.CONTOURS or self.outlines_box.isChecked()

    def _update_sections(self) -> None:
        is_multi_line = not self._is_single_line
        has_shading = is_multi_line and self._style is not Style.CONTOURS
        self.single_line_section.setVisible(self._is_single_line)
        self.brush_section.setVisible(is_multi_line)  # single lines are always even
        self.style_section.setVisible(is_multi_line)
        self.density_section.setVisible(has_shading)
        self.flow_section.setVisible(is_multi_line and self._style is Style.FLOW)
        self.hatching_section.setVisible(is_multi_line and self._style is Style.HATCHING)
        self.outlines_box.setVisible(has_shading)
        self.contour_section.setVisible(is_multi_line and self._uses_contours)

    def line_style(self) -> LineStyle:
        """Return the line style currently shown."""
        return LineStyle(self.thickness_slider.value(), self._color, self.brush_slider.value())

    def set_line_style(self, style: LineStyle) -> None:
        """Show the given line style."""
        self.thickness_slider.setValue(style.thickness)
        self.brush_slider.setValue(style.brush)
        self._set_color(style.color)
        self._announce_line_style()

    def _choose_color(self) -> None:
        color = QColorDialog.getColor(QColor(self._color), self, "Line Color")
        if color.isValid():
            self._set_color(color.name())
            self._announce_line_style()

    def _set_color(self, color: str) -> None:
        self._color = color
        sample = QPixmap(16, 16)
        sample.fill(QColor(color))
        self.color_button.setIcon(QIcon(sample))

    def _announce_line_style(self) -> None:
        self.line_style_changed.emit(self.line_style())

    def _update_subject(self) -> None:
        self.clear_mark_button.setEnabled(self._subject_area is not None)
        if self._subject_area is None:
            text = "The subject is estimated."
        elif self.focus_slider.value() == 0:
            text = "Raise Subject focus to use the marked area."
        else:
            text = "The marked area is the subject."
        self.subject_label.setText(text)

    def _request_generation(self) -> None:
        self.generate_requested.emit(self.config())


def _slider(value: int, tool_tip: str, maximum: int = 100) -> QSlider:
    slider = QSlider(Qt.Orientation.Horizontal)
    slider.setRange(0, maximum)
    slider.setValue(value)
    slider.setToolTip(tool_tip)
    return slider


def _percent_box(minimum: float, maximum: float, step: float, value: float) -> QDoubleSpinBox:
    box = QDoubleSpinBox()
    box.setRange(minimum, maximum)
    box.setSingleStep(step)
    box.setDecimals(1)
    box.setSuffix(" %")
    box.setValue(value)
    return box


def _label(text: str, buddy: QWidget) -> QLabel:
    label = QLabel(text)
    label.setBuddy(buddy)
    return label


def _slider_rows(text: str, slider: QSlider, unit: str = "") -> tuple[QWidget, QWidget]:
    """Return a row with the name and current value, and the slider below it."""
    value = QLabel(f"{slider.value()}{unit}")
    slider.valueChanged.connect(lambda number: value.setText(f"{number}{unit}"))
    row = QWidget()
    layout = QHBoxLayout(row)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.addWidget(_label(text, slider))
    layout.addStretch()
    layout.addWidget(value)
    return row, slider


def _section(*widgets: QWidget) -> QWidget:
    section = QWidget()
    layout = QVBoxLayout(section)
    layout.setContentsMargins(0, 4, 0, 4)
    for widget in widgets:
        layout.addWidget(widget)
    return section
