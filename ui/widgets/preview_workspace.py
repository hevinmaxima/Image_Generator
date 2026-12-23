"""Central workspace holding the source and generated previews."""

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QGroupBox, QHBoxLayout, QLabel, QSizePolicy, QVBoxLayout, QWidget

from core.models.image_document import ImageDocument
from core.models.line_art import LineArtResult, SingleLineReport
from ui.widgets.image_viewer import ImageViewer
from ui.widgets.line_art_viewer import LineArtViewer
from ui.widgets.zoomable_viewer import ZoomableViewer

_NO_IMAGE = "No image open. Choose File > Open Image."


class PreviewWorkspace(QWidget):
    """Shows the source and generated previews side by side, zooming and panning together."""

    view_changed = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.source_viewer = ImageViewer(_NO_IMAGE)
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

    @property
    def active_viewer(self) -> ZoomableViewer:
        """The viewer to navigate with. The other one follows if it has content."""
        if self.source_viewer.transform is None and self.generated_viewer.transform is not None:
            return self.generated_viewer
        return self.source_viewer

    def show_missing_source(self, name: str) -> None:
        """Clear both previews, for a drawing whose source image is unavailable."""
        self.generated_viewer.clear()
        self.generated_details.clear()
        self.source_viewer.set_message(f"The source image “{name}” is unavailable.")
        self.source_viewer.clear()
        self.source_details.clear()
        self.source_details.setToolTip("")

    def show_source(self, document: ImageDocument) -> None:
        """Display a new source image and remove line art made from the previous one."""
        self.generated_viewer.clear()
        self.generated_details.clear()
        self.generated_details.setToolTip("")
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
        self._match_views(self.active_viewer, self.generated_viewer)
        self.view_changed.emit()
        if result.report is not None:
            text, tool_tip = _describe(result.report)
        else:
            count = len(result.paths)
            text, tool_tip = "1 line" if count == 1 else f"{count} lines", ""
        self.generated_details.setText(text)
        self.generated_details.setToolTip(tool_tip)

    def _match_views(self, changed: ZoomableViewer, other: ZoomableViewer) -> None:
        if self._is_matching:
            return
        if changed.transform is not None and changed is not other:
            self._is_matching = True
            other.match_view(changed.transform)
            self._is_matching = False
        self.view_changed.emit()


def _describe(report: SingleLineReport) -> tuple[str, str]:
    """Return a short description of a single-line drawing, and its details."""
    visible = report.path_length - report.retraced_length
    share = report.connector_length / visible
    summary = f"1 continuous line, verified · {share:.0%} added connections"
    details = [
        f"Total length: {report.path_length:.0f} px, of which {report.retraced_length:.0f} px "
        "are retraced",
        f"Added connections: {report.connector_count}, {report.connector_length:.0f} px in total, "
        f"longest {report.longest_connector:.0f} px",
        f"Separate pieces joined: {report.joined_components}",
        f"Left out as too short: {report.omitted_length:.0f} px",
        f"Left out as texture or background: {report.suppressed_length:.0f} px",
        f"Crossings and junctions: {report.intersections}",
        *(f"Note: {warning}" for warning in report.warnings),
    ]
    return summary, "\n".join(details)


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
