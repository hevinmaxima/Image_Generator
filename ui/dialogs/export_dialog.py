"""Asks for the format and appearance of an exported drawing."""

from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QLabel,
    QSpinBox,
    QWidget,
)

from core.exporters.export import MAX_LONGEST_SIDE, ExportFormat, ExportOptions
from core.exporters.png_renderer import output_size
from core.models.line_art import LineArtResult

_FORMATS = {
    "SVG (editable vector file)": ExportFormat.SVG,
    "PNG (pixel image)": ExportFormat.PNG,
}


class ExportDialog(QDialog):
    """Shows only the settings that affect the chosen format."""

    def __init__(self, result: LineArtResult, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Export")
        self._result = result

        self.format_box = QComboBox()
        self.format_box.addItems(list(_FORMATS))
        self.background_box = QComboBox()
        self.background_box.addItems(["White", "Transparent"])
        self.size_box = QSpinBox()
        self.size_box.setRange(100, MAX_LONGEST_SIDE)
        self.size_box.setSingleStep(100)
        self.size_box.setSuffix(" px")
        self.size_box.setValue(ExportOptions().longest_side)
        self.dimensions_label = QLabel()

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Cancel)
        buttons.addButton("Choose File…", QDialogButtonBox.ButtonRole.AcceptRole)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)

        self._form = QFormLayout(self)
        self._form.addRow("&Format", self.format_box)
        self._form.addRow("&Background", self.background_box)
        self._form.addRow("&Longest side", self.size_box)
        self._form.addRow("Image size", self.dimensions_label)
        self._form.addRow(buttons)

        self.format_box.currentIndexChanged.connect(self._update)
        self.size_box.valueChanged.connect(self._update)
        self._update()

    def options(self) -> ExportOptions:
        """Return the settings currently shown."""
        return ExportOptions(
            format=_FORMATS[self.format_box.currentText()],
            transparent=self.background_box.currentText() == "Transparent",
            longest_side=self.size_box.value(),
        )

    def _update(self) -> None:
        options = self.options()
        is_png = options.format is ExportFormat.PNG
        self._form.setRowVisible(self.size_box, is_png)
        self._form.setRowVisible(self.dimensions_label, is_png)
        width, height = output_size(self._result, options.longest_side)
        self.dimensions_label.setText(f"{width} × {height} px")
