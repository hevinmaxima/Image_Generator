"""Generation settings."""

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QDoubleSpinBox,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSlider,
    QVBoxLayout,
    QWidget,
)

from core.models.contour_config import ContourConfig


class SettingsPanel(QGroupBox):
    """Edits the settings of the contour engine and requests generation."""

    generate_requested = Signal(object)  # ContourConfig

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__("Settings", parent)
        self.setMinimumWidth(220)
        defaults = ContourConfig()

        mode = QLabel("Artistic Multi-Line: contours")
        mode.setWordWrap(True)

        self.detail_slider = QSlider(Qt.Orientation.Horizontal)
        self.detail_slider.setRange(0, 100)
        self.detail_slider.setValue(defaults.detail)
        self.detail_slider.setToolTip("Higher values also draw fainter edges")
        detail_label = QLabel("&Detail")
        detail_label.setBuddy(self.detail_slider)
        detail_value = QLabel(str(defaults.detail))
        self.detail_slider.valueChanged.connect(detail_value.setNum)
        detail_row = QHBoxLayout()
        detail_row.addWidget(detail_label)
        detail_row.addStretch()
        detail_row.addWidget(detail_value)

        self.min_length_box = QDoubleSpinBox()
        self.min_length_box.setRange(0, 25)
        self.min_length_box.setSingleStep(0.5)
        self.min_length_box.setDecimals(1)
        self.min_length_box.setSuffix(" %")
        self.min_length_box.setValue(defaults.min_length_percent)
        self.min_length_box.setToolTip(
            "Shorter lines are removed. Measured against the image's longest side."
        )
        min_length_label = QLabel("&Minimum line length")
        min_length_label.setBuddy(self.min_length_box)

        self.generate_button = QPushButton("&Generate")
        self.generate_button.setEnabled(False)
        self.generate_button.clicked.connect(self._request_generation)

        layout = QVBoxLayout(self)
        layout.addWidget(mode)
        layout.addSpacing(8)
        layout.addLayout(detail_row)
        layout.addWidget(self.detail_slider)
        layout.addSpacing(8)
        layout.addWidget(min_length_label)
        layout.addWidget(self.min_length_box)
        layout.addSpacing(8)
        layout.addWidget(self.generate_button)
        layout.addStretch()

    def config(self) -> ContourConfig:
        """Return the settings currently shown."""
        return ContourConfig(
            detail=self.detail_slider.value(), min_length_percent=self.min_length_box.value()
        )

    def _request_generation(self) -> None:
        self.generate_requested.emit(self.config())
