"""Load image files into the internal representation without modifying them."""

import hashlib
import logging
from pathlib import Path

import numpy as np
from PIL import Image, ImageOps, UnidentifiedImageError

from core.models.image_document import ImageDocument

SUPPORTED_EXTENSIONS = (".jpg", ".jpeg", ".png", ".webp", ".bmp")
_PILLOW_FORMATS = ("JPEG", "PNG", "WEBP", "BMP")

logger = logging.getLogger(__name__)


class ImageLoadError(Exception):
    """An image could not be loaded. The message is suitable for showing to the user."""


def load_image(path: Path) -> ImageDocument:
    """Load an image, apply its EXIF orientation, and convert it to 8-bit RGB or RGBA.

    The format is detected from the file's content, so a mislabelled but supported file loads.
    Only the first frame of an animated image is used.
    """
    if path.suffix.lower() not in SUPPORTED_EXTENSIONS:
        raise ImageLoadError(
            f"“{path.name}” is not a supported file type. Choose a JPG, PNG, WebP, or BMP image."
        )
    try:
        # Reading through one open file ensures that the checksum belongs to these pixels.
        with path.open("rb") as file:
            checksum = hashlib.file_digest(file, "sha256").hexdigest()
            file.seek(0)
            image = Image.open(file, formats=_PILLOW_FORMATS)
            source_format = image.format or "Unknown"
            image.load()  # report damaged pixel data before looking at the metadata
            _apply_orientation(image)
            pixels = _to_pixels(image)
    except FileNotFoundError as error:
        raise ImageLoadError(
            f"“{path.name}” could not be found. It may have been moved."
        ) from error
    except PermissionError as error:
        raise ImageLoadError(
            f"“{path.name}” could not be read. Check that you have permission to open it."
        ) from error
    except UnidentifiedImageError as error:
        raise ImageLoadError(
            f"“{path.name}” is not a valid JPG, PNG, WebP, or BMP image."
        ) from error
    except (Image.DecompressionBombError, MemoryError) as error:
        raise ImageLoadError(
            f"“{path.name}” is too large to open. Reduce its dimensions and try again."
        ) from error
    except (OSError, SyntaxError, ValueError) as error:
        # Pillow raises any of these for truncated or damaged image data.
        raise ImageLoadError(f"“{path.name}” is damaged or incomplete.") from error
    return ImageDocument(pixels, path, source_format, checksum)


def _apply_orientation(image: Image.Image) -> None:
    try:
        ImageOps.exif_transpose(image, in_place=True)
    except MemoryError:
        raise
    except Exception:
        # Damaged metadata raises many error types and must not block a readable image.
        logger.warning("Ignoring unreadable EXIF orientation", exc_info=True)


def _to_pixels(image: Image.Image) -> np.ndarray:
    if image.mode.startswith("I"):
        # 16-bit grayscale: scale explicitly, because convert() does not promise to.
        gray = (np.asarray(image) >> 8).astype(np.uint8)
        return np.repeat(gray[:, :, np.newaxis], 3, axis=2)
    mode = "RGBA" if image.has_transparency_data else "RGB"
    return np.asarray(image if image.mode == mode else image.convert(mode))
