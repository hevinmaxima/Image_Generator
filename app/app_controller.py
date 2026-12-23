"""Coordinates application workflows between the UI and the core."""

import logging
import time
import uuid
from collections.abc import Callable
from concurrent.futures import Future, ThreadPoolExecutor
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path

from PySide6.QtCore import QObject, Signal, Slot

from app.projects import OpenedProject, open_with_source
from core.engines.assembly import GenerationError
from core.engines.generate import GenerationConfig, generate_line_art
from core.exporters.export import ExportError, ExportOptions, export_line_art
from core.files import is_same_file
from core.image.loader import SUPPORTED_EXTENSIONS, ImageLoadError, load_image
from core.models.image_document import ImageDocument
from core.models.line_art import LineArtResult
from core.models.line_style import LineStyle
from core.models.project import ExportRecord, Project, SourceReference
from core.storage.project_store import PROJECT_EXTENSION, ProjectError, save_project

logger = logging.getLogger(__name__)

_EXPECTED_ERRORS = (ImageLoadError, GenerationError, ExportError, ProjectError)


class AppController(QObject):
    """Runs workflows off the UI thread and reports their outcome through signals.

    It also owns the state of the current work: the image, the drawing, and the project. Text
    arguments of the `failed` signals are messages for the user.
    """

    image_loading = Signal(str)  # file name
    image_loaded = Signal(object)  # ImageDocument
    image_failed = Signal(str)

    generation_started = Signal()
    generation_finished = Signal(object)  # LineArtResult
    generation_failed = Signal(str)

    export_finished = Signal(object)  # Path
    export_failed = Signal(str)

    project_opened = Signal(object)  # OpenedProject
    project_open_failed = Signal(str)
    project_saved = Signal(object)  # Path
    project_save_failed = Signal(str)

    _task_finished = Signal(object, object)  # callback for the UI thread, and its argument

    supported_extensions = SUPPORTED_EXTENSIONS
    project_extension = PROJECT_EXTENSION

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="worker")
        # Opening something new, or generating again, makes earlier requests of that kind obsolete.
        self._open_id = 0
        self._pending_open: Future[None] | None = None
        self._generation_id = 0
        self._pending_generation: Future[None] | None = None

        self._document: ImageDocument | None = None
        self._project: Project | None = None
        self._project_path: Path | None = None
        self._kept_result: LineArtResult | None = None  # last one saved or exported
        # Emitted on the worker thread; Qt queues it to this object's thread.
        self._task_finished.connect(self._finish_task)

    @property
    def result(self) -> LineArtResult | None:
        """The current drawing."""
        return None if self._project is None else self._project.result

    @property
    def project_path(self) -> Path | None:
        """Where the current work was last saved, or None if it never was."""
        return self._project_path

    @property
    def source_path(self) -> Path | None:
        return None if self._project is None else self._project.source.path

    @property
    def has_unsaved_drawing(self) -> bool:
        """Whether the current drawing exists nowhere but in memory."""
        return self.result is not None and self.result is not self._kept_result

    def open_image(self, path: Path) -> None:
        """Start new work with an image. A newer request replaces an older one."""
        self.image_loading.emit(path.name)
        self._open(lambda: load_image(path), self._use_image, self.image_failed, path)

    def open_project(self, path: Path) -> None:
        """Open saved work. A newer request replaces an older one."""
        self.image_loading.emit(path.name)
        self._open(
            lambda: open_with_source(path), self._use_project, self.project_open_failed, path
        )

    def generate(self, config: GenerationConfig) -> None:
        """Generate line art from the open image.

        A newer request, or opening something else, discards the result of an older one.
        """
        if self._document is None:
            return
        self._discard_generation()
        document, request = self._document, self._generation_id

        def work() -> LineArtResult:
            start = time.perf_counter()
            result = generate_line_art(document, config)
            logger.info(
                "Generated %d paths with %d segments in %.0f ms (%s, %s)",
                len(result.paths),
                result.segment_count,
                (time.perf_counter() - start) * 1000,
                result.engine,
                config,
            )
            return result

        def finish(outcome: LineArtResult | str) -> None:
            if request != self._generation_id or self._project is None:
                return
            if isinstance(outcome, str):
                self.generation_failed.emit(outcome)
                return
            self._project = replace(self._project, result=outcome, result_settings=config)
            self.generation_finished.emit(outcome)

        self.generation_started.emit()
        self._pending_generation = self._run(work, finish, "Line art could not be generated.")

    def export(self, path: Path, options: ExportOptions) -> None:
        """Write the current drawing to a file."""
        project = self._project
        if project is None or project.result is None:
            return
        if is_same_file(path, project.source.path):
            self.export_failed.emit(
                "The source image must not be overwritten. Choose another name."
            )
            return
        result = project.result

        def work() -> None:
            export_line_art(result, path, options)
            logger.info("Exported %s", path)

        def finish(outcome: None | str) -> None:
            if isinstance(outcome, str):
                self.export_failed.emit(outcome)
                return
            if self._project is not None and self._project.id == project.id:
                record = ExportRecord(path, datetime.now(UTC))
                exports = (*self._project.exports, record)
                self._project = replace(self._project, exports=exports)
                self._kept_result = result
            self.export_finished.emit(path)

        self._run(work, finish, f"“{path.name}” could not be exported.")

    def save_project(
        self, path: Path, settings: GenerationConfig, style: LineStyle | None = None
    ) -> None:
        """Save the current work together with the settings and line style shown to the user."""
        if self._project is None:
            return
        if is_same_file(path, self._project.source.path):
            message = "The source image must not be overwritten. Choose another name."
            self.project_save_failed.emit(message)
            return
        project = self._project = replace(
            self._project, settings=settings, style=style or LineStyle()
        )

        def work() -> None:
            save_project(project, path)
            logger.info("Saved project %s", path)

        def finish(outcome: None | str) -> None:
            if isinstance(outcome, str):
                self.project_save_failed.emit(outcome)
                return
            if self._project is not None and self._project.id == project.id:
                self._project_path = path
                self._kept_result = project.result
            self.project_saved.emit(path)

        self._run(work, finish, f"“{path.name}” could not be saved.")

    @Slot()
    def shutdown(self) -> None:
        """Finish exports and saves in progress, and discard everything else."""
        self._open_id += 1
        if self._pending_open is not None:
            self._pending_open.cancel()
        self._discard_generation()
        self._executor.shutdown(wait=True)

    def _discard_generation(self) -> None:
        self._generation_id += 1
        if self._pending_generation is not None:
            self._pending_generation.cancel()

    def _open[T](
        self, load: Callable[[], T], use: Callable[[T], None], failed: Signal, path: Path
    ) -> None:
        self._open_id += 1
        if self._pending_open is not None:
            self._pending_open.cancel()
        request = self._open_id

        def finish(outcome: T | str) -> None:
            if request != self._open_id:
                return
            if isinstance(outcome, str):
                failed.emit(outcome)
            else:
                logger.info("Opened %s", path)
                use(outcome)

        self._pending_open = self._run(load, finish, f"“{path.name}” could not be opened.")

    def _use_image(self, document: ImageDocument) -> None:
        self._discard_generation()
        self._document = document
        source = SourceReference(
            document.source_path,
            document.source_sha256,
            document.width,
            document.height,
            document.source_format,
        )
        self._project = Project(uuid.uuid4().hex, datetime.now(UTC), source)
        self._project_path = None
        self.image_loaded.emit(document)

    def _use_project(self, opened: OpenedProject) -> None:
        self._discard_generation()
        self._document = opened.document
        self._project = opened.project
        self._project_path = opened.path
        self._kept_result = opened.project.result
        self.project_opened.emit(opened)

    def _run[T](
        self, work: Callable[[], T], finish: Callable[[T | str], None], failure: str
    ) -> Future[None]:
        """Do work on the worker thread, and pass its result or an error message to `finish`."""

        def task() -> None:
            outcome: T | str
            try:
                outcome = work()
            except _EXPECTED_ERRORS as error:
                logger.warning("%s", failure, exc_info=True)
                outcome = str(error)
            except Exception:
                logger.exception("%s", failure)
                outcome = f"{failure} See the log file for details."
            self._task_finished.emit(finish, outcome)

        return self._executor.submit(task)

    @Slot(object, object)
    def _finish_task(self, finish: Callable[[object], None], outcome: object) -> None:
        finish(outcome)
