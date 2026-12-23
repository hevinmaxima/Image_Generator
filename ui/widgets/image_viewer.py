"""Displays an image fitted to the available space."""

from PySide6.QtCore import QRect, QSize, Qt, QTimer
from PySide6.QtGui import QImage, QPainter, QPaintEvent, QResizeEvent
from PySide6.QtWidgets import QSizePolicy, QWidget

from core.models.image_document import ImageDocument

_SMOOTH_DELAY_MS = 120


def fitted_rect(image: QSize, view: QSize) -> QRect:
    """Return the centered rectangle that shows the whole image, never enlarging it."""
    size = QSize(image)
    if image.width() > view.width() or image.height() > view.height():
        size = image.scaled(view, Qt.AspectRatioMode.KeepAspectRatio).expandedTo(QSize(1, 1))
    x = (view.width() - size.width()) // 2
    y = (view.height() - size.height()) // 2
    return QRect(x, y, size.width(), size.height())


class ImageViewer(QWidget):
    """Paints an image, or a message when there is none.

    The full-size image shares the document's pixel buffer. Only a view-sized copy is cached.
    """

    def __init__(self, message: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._message = message
        self._document: ImageDocument | None = None  # keeps the buffer behind _image alive
        self._image = QImage()
        self._scaled = QImage()
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

        # Smooth scaling of large photos is too slow to repeat for every resize event.
        self._smooth_timer = QTimer(self)
        self._smooth_timer.setSingleShot(True)
        self._smooth_timer.setInterval(_SMOOTH_DELAY_MS)
        self._smooth_timer.timeout.connect(self._update_scaled)

    def set_document(self, document: ImageDocument) -> None:
        """Show the given image."""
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
        self._update_scaled()

    def image_rect(self) -> QRect:
        """Return where the image is drawn, in physical pixels."""
        return fitted_rect(self._image.size(), self._physical_size())

    def paintEvent(self, event: QPaintEvent) -> None:
        painter = QPainter(self)
        if self._image.isNull():
            painter.drawText(
                self.rect(),
                Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap,
                self._message,
            )
            return
        ratio = self.devicePixelRatioF()
        painter.scale(1 / ratio, 1 / ratio)
        target = self.image_rect()
        is_current = self._scaled.size() == target.size()
        painter.drawImage(target, self._scaled if is_current else self._image)

    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        if not self._image.isNull():
            self._smooth_timer.start()

    def _physical_size(self) -> QSize:
        return self.size() * self.devicePixelRatioF()

    def _update_scaled(self) -> None:
        size = self.image_rect().size()
        if size == self._image.size():
            self._scaled = self._image
        else:
            self._scaled = self._image.scaled(
                size,
                Qt.AspectRatioMode.IgnoreAspectRatio,  # fitted_rect already preserved it
                Qt.TransformationMode.SmoothTransformation,
            )
        self.update()
