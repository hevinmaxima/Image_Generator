"""Central workspace holding the source and generated previews."""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QGroupBox, QHBoxLayout, QLabel, QSizePolicy, QVBoxLayout, QWidget

from core.models.image_document import ImageDocument
from ui.widgets.image_viewer import ImageViewer


class PreviewWorkspace(QWidget):
    """Shows equally sized source and generated areas side by side."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.source_viewer = ImageViewer("No image open. Choose File > Open Image.")
        self.source_details = QLabel()
        self.source_details.setTextFormat(Qt.TextFormat.PlainText)
        # A long file name is clipped instead of widening the window.
        self.source_details.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)

        self.source_area = _area("Source image", self.source_viewer, self.source_details)
        self.generated_area = _area(
            "Generated line art", ImageViewer("Line-art generation is not implemented yet.")
        )

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.source_area, stretch=1)
        layout.addWidget(self.generated_area, stretch=1)

    def show_source(self, document: ImageDocument) -> None:
        """Display the source image and its details."""
        self.source_viewer.set_document(document)
        self.source_details.setText(
            f"{document.width} × {document.height} px · {document.source_format} · "
            f"{document.source_path.name}"
        )
        self.source_details.setToolTip(str(document.source_path))


def _area(title: str, *widgets: QWidget) -> QGroupBox:
    area = QGroupBox(title)
    area.setMinimumWidth(200)
    layout = QVBoxLayout(area)
    for widget in widgets:
        layout.addWidget(widget)
    return area
