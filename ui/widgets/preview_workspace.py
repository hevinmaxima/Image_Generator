"""Central workspace holding the source and generated previews."""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QGroupBox, QHBoxLayout, QLabel, QVBoxLayout, QWidget


class PreviewWorkspace(QWidget):
    """Shows equally sized source and generated areas side by side."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.source_area = _placeholder("Source image", "Image import is not implemented yet.")
        self.generated_area = _placeholder(
            "Generated line art", "Line-art generation is not implemented yet."
        )

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.source_area, stretch=1)
        layout.addWidget(self.generated_area, stretch=1)


def _placeholder(title: str, message: str) -> QGroupBox:
    area = QGroupBox(title)
    area.setMinimumWidth(200)
    label = QLabel(message)
    label.setWordWrap(True)
    label.setAlignment(Qt.AlignmentFlag.AlignCenter)
    QVBoxLayout(area).addWidget(label)
    return area
