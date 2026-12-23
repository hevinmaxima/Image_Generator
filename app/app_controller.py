"""Coordinates application workflows between the UI and the core."""

import logging
import time
from concurrent.futures import Future, ThreadPoolExecutor
from pathlib import Path

from PySide6.QtCore import QObject, Signal, Slot

from core.engines.assembly import GenerationError
from core.engines.generate import GenerationConfig, generate_line_art
from core.image.loader import SUPPORTED_EXTENSIONS, ImageLoadError, load_image
from core.models.image_document import ImageDocument
from core.models.line_art import LineArtResult

logger = logging.getLogger(__name__)


class AppController(QObject):
    """Runs workflows off the UI thread and reports their outcome through signals."""

    image_loading = Signal(str)  # file name
    image_loaded = Signal(object)  # ImageDocument
    image_failed = Signal(str)  # message for the user

    generation_started = Signal()
    generation_finished = Signal(object)  # LineArtResult
    generation_failed = Signal(str)  # message for the user

    _load_finished = Signal(int, object)  # request ID, ImageDocument or error message
    _generation_done = Signal(int, object)  # request ID, LineArtResult or error message

    supported_extensions = SUPPORTED_EXTENSIONS

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="worker")
        self._request_id = 0
        self._pending: Future[None] | None = None
        self._document: ImageDocument | None = None
        self._generation_id = 0
        self._pending_generation: Future[None] | None = None
        # Emitted on the worker thread; Qt queues them to this object's thread.
        self._load_finished.connect(self._on_load_finished)
        self._generation_done.connect(self._on_generation_done)

    def open_image(self, path: Path) -> None:
        """Load an image in the background. A newer request replaces an older one."""
        self._request_id += 1
        if self._pending is not None:
            self._pending.cancel()
        self.image_loading.emit(path.name)
        self._pending = self._executor.submit(self._load, self._request_id, path)

    def generate(self, config: GenerationConfig) -> None:
        """Generate line art from the open image in the background.

        A newer request, or opening another image, discards the result of an older one.
        """
        if self._document is None:
            return
        self._discard_generation()
        self.generation_started.emit()
        self._pending_generation = self._executor.submit(
            self._generate, self._generation_id, self._document, config
        )

    @Slot()
    def shutdown(self) -> None:
        """Discard queued work and wait for the current task to finish."""
        self._request_id += 1
        self._discard_generation()
        self._executor.shutdown(wait=True, cancel_futures=True)

    def _discard_generation(self) -> None:
        self._generation_id += 1
        if self._pending_generation is not None:
            self._pending_generation.cancel()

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

    def _generate(self, request_id: int, document: ImageDocument, config: GenerationConfig) -> None:
        result: LineArtResult | str
        start = time.perf_counter()
        try:
            result = generate_line_art(document, config)
            logger.info(
                "Generated %d paths with %d segments in %.0f ms (%s, %s)",
                len(result.paths),
                result.segment_count,
                (time.perf_counter() - start) * 1000,
                result.engine,
                config,
            )
        except GenerationError as error:
            logger.warning("Could not generate line art (%s)", config, exc_info=True)
            result = str(error)
        except Exception:
            logger.exception("Could not generate line art (%s)", config)
            result = "Line art could not be generated. See the log file for details."
        self._generation_done.emit(request_id, result)

    @Slot(int, object)
    def _on_load_finished(self, request_id: int, result: ImageDocument | str) -> None:
        if request_id != self._request_id:
            return
        if isinstance(result, str):
            self.image_failed.emit(result)
        else:
            self._discard_generation()
            self._document = result
            self.image_loaded.emit(result)

    @Slot(int, object)
    def _on_generation_done(self, request_id: int, result: LineArtResult | str) -> None:
        if request_id != self._generation_id:
            return
        if isinstance(result, str):
            self.generation_failed.emit(result)
        else:
            self.generation_finished.emit(result)
