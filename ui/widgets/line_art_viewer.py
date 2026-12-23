"""Displays generated vector line art with zoom and pan."""

from PySide6.QtCore import QPointF, Qt, QTimer
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen, QPolygonF
from PySide6.QtWidgets import QWidget

from core.geometry.brush import make_brush_stroke, outline, uses_brush
from core.models.line_art import CubicSegment, LineArtResult, PathData
from core.models.line_style import LineStyle
from ui.widgets.zoomable_viewer import ZoomableViewer

_STYLE_DELAY_MS = 80
_BRUSH_PRECISION = 4  # brush outlines look smooth up to this zoom


class LineArtViewer(ZoomableViewer):
    """Draws the vector paths themselves, so lines stay sharp at every zoom level."""

    def __init__(self, message: str, parent: QWidget | None = None) -> None:
        super().__init__(message, parent)
        self._result: LineArtResult | None = None
        self._style = LineStyle()
        # Each with the width of its pen, or None for filled shapes.
        self._shapes: list[tuple[QPainterPath, float | None]] = []

        # Dragging a slider changes the style faster than many lines can be prepared. Therefore
        # the preview waits for a short pause.
        self._style_timer = QTimer(self)
        self._style_timer.setSingleShot(True)
        self._style_timer.setInterval(_STYLE_DELAY_MS)
        self._style_timer.timeout.connect(self._prepare_shapes)

    def set_result(self, result: LineArtResult) -> None:
        """Show the given line art, fitted to the view."""
        self._result = result
        self._prepare_shapes()
        self._set_content_size((result.width, result.height))

    def set_line_style(self, style: LineStyle) -> None:
        """Change how lines look, after a moment without further changes."""
        needs_shapes = (style.thickness, style.brush) != (self._style.thickness, self._style.brush)
        self._style = style
        if needs_shapes and self._result is not None:
            self._style_timer.start()
        self.update()

    def clear(self) -> None:
        """Show the message again."""
        self._result = None
        self._shapes = []
        self._style_timer.stop()
        self._set_content_size(None)

    def _prepare_shapes(self) -> None:
        self._style_timer.stop()
        if self._result is None:
            return
        paths = self._result.paths
        if uses_brush(self._result, self._style):
            self._shapes = [(_brush_shape(path, self._style), None) for path in paths]
        else:
            factor = self._style.thickness / 100
            self._shapes = [(_painter_path(path), path.stroke_width * factor) for path in paths]
        self.update()

    def _paint_content(self, painter: QPainter) -> None:
        paper = self.content_rect()
        painter.fillRect(paper, Qt.GlobalColor.white)
        painter.setClipRect(paper)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.translate(paper.topLeft())
        painter.scale(self._transform.scale, self._transform.scale)
        visible = painter.clipBoundingRect()
        color = QColor(self._style.color)
        for shape, width in self._shapes:
            margin = width or 0
            area = shape.controlPointRect().adjusted(-margin, -margin, margin, margin)
            if not area.intersects(visible):
                continue
            if width is None:
                painter.fillPath(shape, color)
            else:
                painter.strokePath(shape, _pen(color, width))


def _pen(color: QColor, width: float) -> QPen:
    return QPen(
        color,
        width,
        Qt.PenStyle.SolidLine,
        Qt.PenCapStyle.RoundCap,
        Qt.PenJoinStyle.RoundJoin,
    )


def _brush_shape(path: PathData, style: LineStyle) -> QPainterPath:
    shape = QPainterPath()
    shape.setFillRule(Qt.FillRule.WindingFill)
    for ring in outline(make_brush_stroke(path, style, _BRUSH_PRECISION)):
        shape.addPolygon(QPolygonF([QPointF(x, y) for x, y in ring.tolist()]))
        shape.closeSubpath()
    return shape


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
