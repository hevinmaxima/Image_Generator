"""Base for widgets that show content with zoom and pan."""

from math import floor

from PySide6.QtCore import QEvent, QPointF, QRectF, Qt, Signal, Slot
from PySide6.QtGui import QMouseEvent, QPainter, QPaintEvent, QResizeEvent, QWheelEvent
from PySide6.QtWidgets import QSizePolicy, QWidget

from ui.widgets.view_transform import ViewTransform

ZOOM_STEP = 1.25
_WHEEL_NOTCH = 120


class ZoomableViewer(QWidget):
    """Handles navigation, and paints a message when there is no content.

    Subclasses call `_set_content_size` and implement `_paint_content`.
    """

    view_changed = Signal()

    def __init__(self, message: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._message = message
        self._transform: ViewTransform | None = None
        self._drag_position: QPointF | None = None
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

    def set_message(self, message: str) -> None:
        """Change the text shown when there is no content."""
        self._message = message
        self.update()

    @property
    def transform(self) -> ViewTransform | None:
        """The current view, or None when nothing is shown. Treat it as read-only."""
        return self._transform

    @Slot()
    def zoom_in(self) -> None:
        self._zoom_by(ZOOM_STEP)

    @Slot()
    def zoom_out(self) -> None:
        self._zoom_by(1 / ZOOM_STEP)

    @Slot()
    def show_actual_size(self) -> None:
        """Show one content pixel per screen pixel."""
        if self._transform is not None:
            self._transform.zoom_to(1.0)
            self._on_transform_changed()

    @Slot()
    def reset_view(self) -> None:
        """Fit the whole content in the view."""
        if self._transform is not None:
            self._transform.fit()
            self._on_transform_changed()

    def match_view(self, other: ViewTransform) -> None:
        """Show the same region as another viewer whose content has the same size."""
        if self._transform is not None:
            self._transform.match(other)
            self._on_transform_changed()

    def content_rect(self) -> QRectF:
        """Return where the whole content lies, in physical pixels."""
        if self._transform is None:
            return QRectF()
        x, y = self._transform.offset
        # A whole-pixel position keeps the image sharp at actual size. Halves always round up:
        # round() would alternate, making drags uneven by a pixel.
        return QRectF(floor(x + 0.5), floor(y + 0.5), *self._transform.scaled_size)

    def paintEvent(self, event: QPaintEvent) -> None:
        painter = QPainter(self)
        if self._transform is None:
            painter.drawText(
                self.rect(),
                Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap,
                self._message,
            )
            return
        ratio = self.devicePixelRatioF()
        painter.scale(1 / ratio, 1 / ratio)
        self._paint_content(painter)

    def event(self, event: QEvent) -> bool:
        if event.type() == QEvent.Type.DevicePixelRatioChange:
            self._sync_view_size()
        return super().event(event)

    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        self._sync_view_size()

    def wheelEvent(self, event: QWheelEvent) -> None:
        if self._transform is None or event.angleDelta().y() == 0:
            event.ignore()
            return
        position = event.position() * self.devicePixelRatioF()
        factor = ZOOM_STEP ** (event.angleDelta().y() / _WHEEL_NOTCH)
        self._zoom_by(factor, position.toTuple())
        event.accept()

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if (
            event.button() == Qt.MouseButton.LeftButton
            and self._transform is not None
            and self._transform.can_pan
        ):
            self._drag_position = event.position()
            self._update_cursor()
        else:
            super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if self._drag_position is None or self._transform is None:
            super().mouseMoveEvent(event)
            return
        delta = (event.position() - self._drag_position) * self.devicePixelRatioF()
        self._drag_position = event.position()
        self._transform.pan_by(delta.x(), delta.y())
        self._on_transform_changed()

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton and self._drag_position is not None:
            self._drag_position = None
            self._update_cursor()
        else:
            super().mouseReleaseEvent(event)

    def _zoom_by(self, factor: float, anchor: tuple[float, float] | None = None) -> None:
        if self._transform is not None:
            self._transform.zoom_by(factor, anchor)
            self._on_transform_changed()

    def _sync_view_size(self) -> None:
        if self._transform is not None:
            self._transform.resize_view(self._physical_size())
            self._on_transform_changed()

    def _on_transform_changed(self) -> None:
        self._update_cursor()
        self.update()
        self.view_changed.emit()

    def _update_cursor(self) -> None:
        if self._drag_position is not None:
            self.setCursor(Qt.CursorShape.ClosedHandCursor)
        elif self._transform is not None and self._transform.can_pan:
            self.setCursor(Qt.CursorShape.OpenHandCursor)
        else:
            self.unsetCursor()

    def _physical_size(self) -> tuple[int, int]:
        ratio = self.devicePixelRatioF()
        return round(self.width() * ratio), round(self.height() * ratio)

    def _paint_content(self, painter: QPainter) -> None:
        """Paint the content at `content_rect`, in physical pixels."""
        raise NotImplementedError

    def _set_content_size(self, size: tuple[int, int] | None) -> None:
        """Start showing content of the given size, fitted, or the message if None."""
        self._drag_position = None
        self._transform = None if size is None else ViewTransform(size, self._physical_size())
        self._on_transform_changed()
