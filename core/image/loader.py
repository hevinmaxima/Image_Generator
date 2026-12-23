"""Load image files into the internal representation without modifying them."""

from pathlib import Path

import numpy as np
from PIL import Image, ImageOps, UnidentifiedImageError

from core.models.image_document import ImageDocument

SUPPORTED_EXTENSIONS = (".jpg", ".jpeg", ".png", ".webp", ".bmp")
_PILLOW_FORMATS = ("JPEG", "PNG", "WEBP", "BMP")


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
        with Image.open(path, formats=_PILLOW_FORMATS) as image:
            source_format = image.format or "Unknown"
            ImageOps.exif_transpose(image, in_place=True)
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
    return ImageDocument(pixels=pixels, source_path=path, source_format=source_format)


def _to_pixels(image: Image.Image) -> np.ndarray:
    if image.mode.startswith("I"):
        # 16-bit grayscale: scale explicitly, because convert() does not promise to.
        gray = (np.asarray(image) >> 8).astype(np.uint8)
        return np.repeat(gray[:, :, np.newaxis], 3, axis=2)
    mode = "RGBA" if image.has_transparency_data else "RGB"
    return np.asarray(image if image.mode == mode else image.convert(mode))
