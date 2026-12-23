"""Coordinates application workflows between the UI and the core."""

import logging
from concurrent.futures import Future, ThreadPoolExecutor
from pathlib import Path

from PySide6.QtCore import QObject, Signal, Slot

from core.image.loader import SUPPORTED_EXTENSIONS, ImageLoadError, load_image
from core.models.image_document import ImageDocument

logger = logging.getLogger(__name__)


class AppController(QObject):
    """Runs workflows off the UI thread and reports their outcome through signals."""

    image_loading = Signal(str)  # file name
    image_loaded = Signal(object)  # ImageDocument
    image_failed = Signal(str)  # message for the user

    _load_finished = Signal(int, object)  # request ID, ImageDocument or error message

    supported_extensions = SUPPORTED_EXTENSIONS

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="image-loader")
        self._request_id = 0
        self._pending: Future[None] | None = None
        # Emitted on the worker thread; Qt queues it to this object's thread.
        self._load_finished.connect(self._on_load_finished)

    def open_image(self, path: Path) -> None:
        """Load an image in the background. A newer request replaces an older one."""
        self._request_id += 1
        if self._pending is not None:
            self._pending.cancel()
        self.image_loading.emit(path.name)
        self._pending = self._executor.submit(self._load, self._request_id, path)

    @Slot()
    def shutdown(self) -> None:
        """Discard queued work and wait for the current load to finish."""
        self._request_id += 1
        self._executor.shutdown(wait=True, cancel_futures=True)

    def _load(self, request_id: int, path: Path) -> None:
        result: ImageDocument | str
        try:
            result = load_image(path)
            logger.info("Loaded %s (%d x %d)", path, result.width, result.height)
        except ImageLoadError as error:
            logger.warning("Could not load %s", path, exc_info=True)
            result = str(error)
        except Exception:
            logger.exception("Unexpected error while loading %s", path)
            result = f"“{path.name}” could not be opened. See the log file for details."
        self._load_finished.emit(request_id, result)

    @Slot(int, object)
    def _on_load_finished(self, request_id: int, result: ImageDocument | str) -> None:
        if request_id != self._request_id:
            return
        if isinstance(result, str):
            self.image_failed.emit(result)
        else:
            self.image_loaded.emit(result)
