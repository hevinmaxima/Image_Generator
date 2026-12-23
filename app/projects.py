"""Opening projects together with their source images."""

from dataclasses import dataclass
from pathlib import Path

from core.image.loader import ImageLoadError, load_image
from core.models.image_document import ImageDocument
from core.models.project import Project
from core.storage.project_store import open_project


@dataclass(frozen=True, eq=False)
class OpenedProject:
    path: Path
    project: Project
    document: ImageDocument | None  # None if the source image is unavailable
    warning: str = ""  # what the user must know about the source image


def open_with_source(path: Path) -> OpenedProject:
    """Open a project and its source image. Raises ProjectError if the project is unreadable.

    The image is only used if it still is the one that the project was made from. Otherwise the
    saved drawing stays available, but nothing new can be generated.
    """
    project = open_project(path)
    source = project.source
    try:
        document = load_image(source.path)
    except ImageLoadError as error:
        reason = f"The source image is unavailable. {error}\n\nExpected location: {source.path}"
        return OpenedProject(path, project, None, reason + _CONSEQUENCE)
    if document.source_sha256 != source.sha256:
        reason = f"The source image has changed since the project was saved: {source.path}"
        return OpenedProject(path, project, None, reason + _CONSEQUENCE)
    return OpenedProject(path, project, document)


_CONSEQUENCE = (
    "\n\nThe saved drawing can still be viewed and exported. To generate again, put the original "
    "image back in place and reopen the project, or open the image as new work."
)
