"""Command-line handling shared by the inspection tools."""

import argparse
from pathlib import Path

from core.image.loader import load_image
from core.image.normalization import DEFAULT_WORKING_SIZE
from core.models.image_document import ImageDocument


def read_arguments(
    description: str | None, default_folder: str, arguments: list[str] | None
) -> tuple[ImageDocument, Path, int]:
    """Return the loaded image, the output folder, and the working size.

    Raises ImageLoadError if the image cannot be loaded, and exits on invalid arguments.
    """
    parser = argparse.ArgumentParser(description=description)
    parser.add_argument("image", type=Path)
    parser.add_argument(
        "--output", type=Path, help=f"default: exports/{default_folder}/<image name>"
    )
    parser.add_argument("--working-size", type=int, default=DEFAULT_WORKING_SIZE)
    options = parser.parse_args(arguments)
    if options.working_size < 1:
        parser.error("--working-size must be at least 1")
    folder = options.output or Path("exports", default_folder, options.image.stem)
    if folder.resolve() == options.image.resolve().parent:
        parser.error("--output must not be the folder that contains the source image")
    return load_image(options.image), folder, options.working_size
