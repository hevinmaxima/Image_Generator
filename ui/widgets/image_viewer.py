"""Displays an image with zoom and pan."""

from PySide6.QtCore import QPoint, QPointF, QRect, QRectF, QSize, Qt, QTimer, Signal, Slot
from PySide6.QtGui import QColor, QImage, QMouseEvent, QPainter, QPen
from PySide6.QtWidgets import QWidget

from core.models.emphasis_config import Area
from core.models.image_document import ImageDocument
from ui.widgets.zoomable_viewer import ZoomableViewer

_SMOOTH_DELAY_MS = 120
_MAX_OVERSAMPLING = 3  # source samples per output pixel, in each direction
_MIN_MARKED_SIZE = 0.02  # of the image; smaller areas are accidental clicks
_SHOW_PIXELS_SCALE = 4  # from this scale, draw sharp pixels instead of blending them


class ImageViewer(ZoomableViewer):
    """Shows an image document, and lets the user mark an area of it.

    The full-size image shares the document's pixel buffer. Zooming draws only the visible
    part, so no enlarged copy is ever made.
    """

    area_marked = Signal(object)  # Area

    def __init__(self, message: str, parent: QWidget | None = None) -> None:
        super().__init__(message, parent)
        self._document: ImageDocument | None = None  # keeps the buffer behind _image alive
        self._image = QImage()
        self._area: Area | None = None
        self._is_marking = False
        self._mark_start: QPointF | None = None  # relative to the image, from 0 to 1
        # High-quality rendering of the visible part of a reduced image, and its position.
        self._smooth: tuple[QPoint, QImage] | None = None

        # High-quality reduction is too slow to repeat for every resize, zoom, or pan event.
        self._smooth_timer = QTimer(self)
        self._smooth_timer.setSingleShot(True)
        self._smooth_timer.setInterval(_SMOOTH_DELAY_MS)
        self._smooth_timer.timeout.connect(self._render_smooth)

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
        self._set_content_size((document.width, document.height))
        self._render_smooth()

    def set_area(self, area: Area | None) -> None:
        """Show a marked area, or none."""
        self._area = area
        self.update()

    @Slot(bool)
    def set_marking(self, is_marking: bool) -> None:
        """Let the user drag a rectangle instead of moving the image."""
        self._is_marking = is_marking
        self._mark_start = None
        self._update_cursor()

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if self._is_marking and event.button() == Qt.MouseButton.LeftButton and self._transform:
            self._mark_start = self._to_relative(event.position())
        else:
            super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if self._mark_start is None:
            super().mouseMoveEvent(event)
        else:
            self.set_area(self._area_to(event.position()))

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if self._mark_start is None or event.button() != Qt.MouseButton.LeftButton:
            super().mouseReleaseEvent(event)
            return
        area = self._area_to(event.position())
        self._mark_start = None
        self.set_area(area)
        if area is not None:
            self.area_marked.emit(area)

    def _to_relative(self, position: QPointF) -> QPointF:
        """Convert a widget position to a share of the image's width and height."""
        x, y = self._transform.to_image(*(position * self.devicePixelRatioF()).toTuple())
        return QPointF(
            min(max(x / self._image.width(), 0.0), 1.0),
            min(max(y / self._image.height(), 0.0), 1.0),
        )

    def _area_to(self, position: QPointF) -> Area | None:
        rectangle = QRectF(self._mark_start, self._to_relative(position)).normalized()
        if min(rectangle.width(), rectangle.height()) < _MIN_MARKED_SIZE:
            return None
        return rectangle.left(), rectangle.top(), rectangle.right(), rectangle.bottom()

    def _update_cursor(self) -> None:
        if self._is_marking and self._transform is not None:
            self.setCursor(Qt.CursorShape.CrossCursor)
        else:
            super()._update_cursor()

    def clear(self) -> None:
        """Show the message again."""
        self._image = QImage()
        self._document = None
        self._set_content_size(None)

    def _on_transform_changed(self) -> None:
        self._smooth = None
        if self._transform is not None and self._transform.scale < 1:
            self._smooth_timer.start()
        else:
            self._smooth_timer.stop()
        super()._on_transform_changed()

    def _paint_content(self, painter: QPainter) -> None:
        self._paint_image(painter)
        if self._area is None:
            return
        image = self.content_rect()
        left, top, right, bottom = self._area
        marked = QRectF(
            image.left() + left * image.width(),
            image.top() + top * image.height(),
            (right - left) * image.width(),
            (bottom - top) * image.height(),
        )
        # Two colors keep the frame visible on every background.
        for color, style in (("white", Qt.PenStyle.SolidLine), ("#0078d7", Qt.PenStyle.DashLine)):
            painter.setPen(QPen(QColor(color), 3, style))
            painter.drawRect(marked)

    def _paint_image(self, painter: QPainter) -> None:
        if self._smooth is not None:
            painter.drawImage(*self._smooth)
            return
        painter.setRenderHint(
            QPainter.RenderHint.SmoothPixmapTransform,
            self._transform.scale < _SHOW_PIXELS_SCALE,
        )
        source = self._visible_source()
        painter.drawImage(self._to_view(source), self._image, QRectF(source))

    def _visible_source(self) -> QRect:
        """Return the image pixels that are at least partly visible."""
        scale = self._transform.scale
        image = self.content_rect()
        visible = QRectF(0, 0, *self._physical_size()).translated(-image.topLeft())
        source = QRectF(visible.topLeft() / scale, visible.size() / scale)
        return source.toAlignedRect().intersected(self._image.rect())

    def _to_view(self, source: QRect) -> QRectF:
        scale = self._transform.scale
        top_left = self.content_rect().topLeft() + QPointF(source.topLeft()) * scale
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
