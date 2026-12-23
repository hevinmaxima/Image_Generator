"""Displays generated vector line art with zoom and pan."""

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QWidget

from core.models.line_art import CubicSegment, LineArtResult, PathData
from ui.widgets.zoomable_viewer import ZoomableViewer


class LineArtViewer(ZoomableViewer):
    """Draws the vector paths themselves, so lines stay sharp at every zoom level."""

    def __init__(self, message: str, parent: QWidget | None = None) -> None:
        super().__init__(message, parent)
        self._strokes: list[tuple[QPen, QPainterPath]] = []

    def set_result(self, result: LineArtResult) -> None:
        """Show the given line art, fitted to the view."""
        self._strokes = [(_pen(path), _painter_path(path)) for path in result.paths]
        self._set_content_size((result.width, result.height))

    def clear(self) -> None:
        """Show the message again."""
        self._strokes = []
        self._set_content_size(None)

    def _paint_content(self, painter: QPainter) -> None:
        paper = self.content_rect()
        painter.fillRect(paper, Qt.GlobalColor.white)
        painter.setClipRect(paper)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.translate(paper.topLeft())
        painter.scale(self._transform.scale, self._transform.scale)
        visible = painter.clipBoundingRect()
        for pen, path in self._strokes:
            margin = pen.widthF()
            if (
                path.controlPointRect()
                .adjusted(-margin, -margin, margin, margin)
                .intersects(visible)
            ):
                painter.setPen(pen)
                painter.drawPath(path)


def _pen(path: PathData) -> QPen:
    return QPen(
        QColor("black"),
        path.stroke_width,
        Qt.PenStyle.SolidLine,
        Qt.PenCapStyle.RoundCap,
        Qt.PenJoinStyle.RoundJoin,
    )


def _painter_path(path: PathData) -> QPainterPath:
    drawn = QPainterPath()
    drawn.moveTo(*path.start)
    for segment in path.segments:
        if isinstance(segment, CubicSegment):
            drawn.cubicTo(*segment.control1, *segment.control2, *segment.end)
        else:
            drawn.lineTo(*segment.end)
    if path.closed:
        drawn.closeSubpath()
    return drawn
