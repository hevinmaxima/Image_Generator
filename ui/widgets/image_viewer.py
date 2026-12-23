"""Displays an image with zoom and pan."""

from PySide6.QtCore import QPoint, QPointF, QRect, QRectF, QSize, Qt, QTimer, Slot
from PySide6.QtGui import QImage, QPainter
from PySide6.QtWidgets import QWidget

from core.models.image_document import ImageDocument
from ui.widgets.zoomable_viewer import ZoomableViewer

_SMOOTH_DELAY_MS = 120
_MAX_OVERSAMPLING = 3  # source samples per output pixel, in each direction
_SHOW_PIXELS_SCALE = 4  # from this scale, draw sharp pixels instead of blending them


class ImageViewer(ZoomableViewer):
    """Shows an image document.

    The full-size image shares the document's pixel buffer. Zooming draws only the visible
    part, so no enlarged copy is ever made.
    """

    def __init__(self, message: str, parent: QWidget | None = None) -> None:
        super().__init__(message, parent)
        self._document: ImageDocument | None = None  # keeps the buffer behind _image alive
        self._image = QImage()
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
