"""Central workspace holding the source and generated previews."""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QGroupBox, QHBoxLayout, QLabel, QSizePolicy, QVBoxLayout, QWidget

from core.models.image_document import ImageDocument
from core.models.line_art import LineArtResult
from ui.widgets.image_viewer import ImageViewer
from ui.widgets.line_art_viewer import LineArtViewer
from ui.widgets.zoomable_viewer import ZoomableViewer


class PreviewWorkspace(QWidget):
    """Shows the source and generated previews side by side, zooming and panning together."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.source_viewer = ImageViewer("No image open. Choose File > Open Image.")
        self.source_details = _details_label()
        self.generated_viewer = LineArtViewer("Open an image, then choose Generate.")
        self.generated_details = _details_label()

        self.source_area = _area("Source image", self.source_viewer, self.source_details)
        self.generated_area = _area(
            "Generated line art", self.generated_viewer, self.generated_details
        )
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.source_area, stretch=1)
        layout.addWidget(self.generated_area, stretch=1)

        self._is_matching = False
        self.source_viewer.view_changed.connect(
            lambda: self._match_views(self.source_viewer, self.generated_viewer)
        )
        self.generated_viewer.view_changed.connect(
            lambda: self._match_views(self.generated_viewer, self.source_viewer)
        )

    def show_source(self, document: ImageDocument) -> None:
        """Display a new source image and remove line art made from the previous one."""
        self.generated_viewer.clear()
        self.generated_details.clear()
        self.source_viewer.set_document(document)
        self.source_details.setText(
            f"{document.width} × {document.height} px · {document.source_format} · "
            f"{document.source_path.name}"
        )
        self.source_details.setToolTip(str(document.source_path))

    def show_result(self, result: LineArtResult) -> None:
        """Display line art for the current source image, keeping the current view."""
        self._is_matching = True  # the new content must not reset the source view
        self.generated_viewer.set_result(result)
        self._is_matching = False
        self._match_views(self.source_viewer, self.generated_viewer)
        count = len(result.paths)
        self.generated_details.setText("1 line" if count == 1 else f"{count} lines")

    def _match_views(self, changed: ZoomableViewer, other: ZoomableViewer) -> None:
        if self._is_matching or changed.transform is None:
            return
        self._is_matching = True
        other.match_view(changed.transform)
        self._is_matching = False


def _details_label() -> QLabel:
    label = QLabel()
    label.setTextFormat(Qt.TextFormat.PlainText)
    # Long text is clipped instead of widening the window.
    label.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
    return label


def _area(title: str, *widgets: QWidget) -> QGroupBox:
    area = QGroupBox(title)
    area.setMinimumWidth(200)
    layout = QVBoxLayout(area)
    for widget in widgets:
        layout.addWidget(widget)
    return area
