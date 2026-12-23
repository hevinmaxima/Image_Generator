"""Displays an image with zoom and pan."""

from math import floor

from PySide6.QtCore import QEvent, QPoint, QPointF, QRect, QRectF, QSize, Qt, QTimer, Signal, Slot
from PySide6.QtGui import QImage, QMouseEvent, QPainter, QPaintEvent, QResizeEvent, QWheelEvent
from PySide6.QtWidgets import QSizePolicy, QWidget

from core.models.image_document import ImageDocument
from ui.widgets.view_transform import ViewTransform

ZOOM_STEP = 1.25
_WHEEL_NOTCH = 120
_SMOOTH_DELAY_MS = 120
_MAX_OVERSAMPLING = 3  # source samples per output pixel, in each direction
_SHOW_PIXELS_SCALE = 4  # from this scale, draw sharp pixels instead of blending them


class ImageViewer(QWidget):
    """Paints an image, or a message when there is none.

    The full-size image shares the document's pixel buffer. Zooming draws only the visible
    part, so no enlarged copy is ever made.
    """

    view_changed = Signal()

    def __init__(self, message: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._message = message
        self._document: ImageDocument | None = None  # keeps the buffer behind _image alive
        self._image = QImage()
        self._transform: ViewTransform | None = None
        self._drag_position: QPointF | None = None
        # High-quality rendering of the visible part of a reduced image, and its position.
        self._smooth: tuple[QPoint, QImage] | None = None
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

        # High-quality reduction is too slow to repeat for every resize, zoom, or pan event.
        self._smooth_timer = QTimer(self)
        self._smooth_timer.setSingleShot(True)
        self._smooth_timer.setInterval(_SMOOTH_DELAY_MS)
        self._smooth_timer.timeout.connect(self._render_smooth)

    @property
    def transform(self) -> ViewTransform | None:
        """The current view, or None when no image is shown. Treat it as read-only."""
        return self._transform

    def set_document(self, document: ImageDocument) -> None:
        """Show the given image, fitted to the view."""
        image_format = (
            QImage.Format.Format_RGBA8888 if document.has_alpha else QImage.Format.Format_RGB888
        )
        self._image = QImage(
            document.pixels.data,
            document.width,
            document.height,
            document.pixels.strides[0],
            image_format,
        )
        self._document = document
        self._drag_position = None
        self._transform = ViewTransform((document.width, document.height), self._physical_size())
        self._on_transform_changed()
        self._render_smooth()

    @Slot()
    def zoom_in(self) -> None:
        self._zoom_by(ZOOM_STEP)

    @Slot()
    def zoom_out(self) -> None:
        self._zoom_by(1 / ZOOM_STEP)

    @Slot()
    def show_actual_size(self) -> None:
        """Show one image pixel per screen pixel."""
        if self._transform is not None:
            self._transform.zoom_to(1.0)
            self._on_transform_changed()

    @Slot()
    def reset_view(self) -> None:
        """Fit the whole image in the view."""
        if self._transform is not None:
            self._transform.fit()
            self._on_transform_changed()

    def image_rect(self) -> QRectF:
        """Return where the whole image lies, in physical pixels."""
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
        if self._smooth is not None:
            painter.drawImage(*self._smooth)
            return
        painter.setRenderHint(
            QPainter.RenderHint.SmoothPixmapTransform,
            self._transform.scale < _SHOW_PIXELS_SCALE,
        )
        source = self._visible_source()
        painter.drawImage(self._to_view(source), self._image, QRectF(source))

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
        self._smooth = None
        if self._transform is not None and self._transform.scale < 1:
            self._smooth_timer.start()
        else:
            self._smooth_timer.stop()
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

    def _visible_source(self) -> QRect:
        """Return the image pixels that are at least partly visible."""
        scale = self._transform.scale
        image = self.image_rect()
        visible = QRectF(0, 0, *self._physical_size()).translated(-image.topLeft())
        source = QRectF(visible.topLeft() / scale, visible.size() / scale)
        return source.toAlignedRect().intersected(self._image.rect())

    def _to_view(self, source: QRect) -> QRectF:
        scale = self._transform.scale
        top_left = self.image_rect().topLeft() + QPointF(source.topLeft()) * scale
        return QRectF(top_left, QRectF(source).size() * scale)

    @Slot()
    def _render_smooth(self) -> None:
        """Render the visible part of a reduced image in high quality.

        The image is first sampled at a small multiple of the output size, then averaged. The
        cost therefore depends on the view size, so huge images do not freeze the window.
        """
        self._smooth_timer.stop()
        if self._transform is None or self._transform.scale >= 1:
            return
        source = self._visible_source()
        target = self._to_view(source)
        size = target.size().toSize().expandedTo(QSize(1, 1))
        oversampling = min(1 / self._transform.scale, _MAX_OVERSAMPLING)
        samples = QImage(
            (target.size() * oversampling).toSize().expandedTo(size),
            QImage.Format.Format_ARGB32_Premultiplied
            if self._image.hasAlphaChannel()
            else QImage.Format.Format_RGB32,
        )
        painter = QPainter(samples)
        painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_Source)
        painter.drawImage(samples.rect(), self._image, source)
        painter.end()
        smooth = samples.scaled(
            size,
            Qt.AspectRatioMode.IgnoreAspectRatio,  # the target already has the right shape
            Qt.TransformationMode.SmoothTransformation,
        )
        self._smooth = (target.topLeft().toPoint(), smooth)
        self.update()
