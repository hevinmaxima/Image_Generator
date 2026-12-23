"""Save a picture of every image-processing stage for one photo.

Run from the project root: uv run python -m tools.inspect_stages "C:/path/to/photo.jpg"
"""

import argparse
import sys
import time
from collections.abc import Callable
from pathlib import Path

import cv2
import numpy as np
from numpy.typing import NDArray
from PIL import Image, ImageDraw

from core.image.loader import ImageLoadError, load_image
from core.image.normalization import DEFAULT_WORKING_SIZE, normalize_image
from core.image.operations import (
    Gradients,
    ThresholdConfig,
    ThresholdMethod,
    compute_gradients,
    denoise,
    detect_edges,
    normalize_contrast,
    threshold,
    to_grayscale,
)
from core.models.image_document import ImageDocument

_COLUMNS = 3
_LABEL_HEIGHT = 24


class StageRecorder:
    """Runs stages and keeps their previews and processing times."""

    def __init__(self) -> None:
        self.previews: dict[str, NDArray[np.uint8]] = {}
        self.milliseconds: dict[str, float] = {}

    def run[T](
        self, name: str, stage: Callable[[], T], preview: Callable[[T], NDArray[np.uint8]]
    ) -> T:
        start = time.perf_counter()
        result = stage()
        self.milliseconds[name] = (time.perf_counter() - start) * 1000
        self.previews[name] = preview(result)
        return result


def run_stages(document: ImageDocument, working_size: int) -> StageRecorder:
    """Run every stage with its default settings.

    The three detectors are independent alternatives that all read the contrast stage.
    """

    def same(image: NDArray[np.uint8]) -> NDArray[np.uint8]:
        return image

    def ink(mask: NDArray[np.uint8]) -> NDArray[np.uint8]:
        return 255 - mask

    otsu = ThresholdConfig(method=ThresholdMethod.OTSU)
    recorder = StageRecorder()
    run = recorder.run
    image = run(
        "normalized", lambda: normalize_image(document, working_size), lambda item: item.pixels
    )
    gray = run("grayscale", lambda: to_grayscale(image), same)
    smooth = run("denoised", lambda: denoise(gray), same)
    even = run("contrast", lambda: normalize_contrast(smooth), same)
    run("threshold-adaptive", lambda: threshold(even), ink)
    run("threshold-otsu", lambda: threshold(even, otsu), ink)
    run("canny", lambda: detect_edges(even), ink)
    gradients = run("sobel-magnitude", lambda: compute_gradients(even), _magnitude_preview)
    run("sobel-direction", lambda: gradients, _direction_preview)
    del recorder.milliseconds["sobel-direction"]  # a second view of the previous stage
    return recorder


def save_previews(recorder: StageRecorder, folder: Path) -> Path:
    """Write one PNG per stage plus a labelled overview, and return the overview's path."""
    folder.mkdir(parents=True, exist_ok=True)
    for number, (name, pixels) in enumerate(recorder.previews.items(), start=1):
        Image.fromarray(pixels).save(folder / f"{number:02}-{name}.png")
    overview = folder / "overview.png"
    _overview(recorder.previews).save(overview)
    return overview


def _brightness(gradients: Gradients) -> NDArray[np.uint8]:
    magnitude = gradients.magnitude
    # Scaled for display only: a few extreme edges would otherwise hide everything else.
    limit = max(float(np.percentile(magnitude, 99)), 1.0)
    return (np.clip(magnitude / limit, 0, 1) * 255).astype(np.uint8)


def _magnitude_preview(gradients: Gradients) -> NDArray[np.uint8]:
    return 255 - _brightness(gradients)


def _direction_preview(gradients: Gradients) -> NDArray[np.uint8]:
    """Show edge direction as hue and strength as brightness."""
    # OpenCV hues run from 0 to 179, which matches directions without a sign.
    hue = np.degrees(gradients.direction).astype(np.int16) % 180
    hue = hue.astype(np.uint8)
    value = _brightness(gradients)
    return cv2.cvtColor(np.dstack([hue, np.full_like(hue, 255), value]), cv2.COLOR_HSV2RGB)


def _overview(previews: dict[str, NDArray[np.uint8]]) -> Image.Image:
    height, width = next(iter(previews.values())).shape[:2]
    rows = -(-len(previews) // _COLUMNS)
    sheet = Image.new("RGB", (width * _COLUMNS, (height + _LABEL_HEIGHT) * rows), "white")
    draw = ImageDraw.Draw(sheet)
    for index, (name, pixels) in enumerate(previews.items()):
        x = index % _COLUMNS * width
        y = index // _COLUMNS * (height + _LABEL_HEIGHT)
        draw.text((x + 6, y + 4), name, fill="black", font_size=16)
        sheet.paste(Image.fromarray(pixels), (x, y + _LABEL_HEIGHT))
    return sheet


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="tools.inspect_stages", description=__doc__)
    parser.add_argument("image", type=Path)
    parser.add_argument("--output", type=Path, help="default: exports/stages/<image name>")
    parser.add_argument("--working-size", type=int, default=DEFAULT_WORKING_SIZE)
    options = parser.parse_args(arguments)
    if options.working_size < 1:
        parser.error("--working-size must be at least 1")
    folder = options.output or Path("exports", "stages", options.image.stem)
    if folder.resolve() == options.image.resolve().parent:
        parser.error("--output must not be the folder that contains the source image")

    try:
        document = load_image(options.image)
    except ImageLoadError as error:
        print(error, file=sys.stderr)
        return 1
    recorder = run_stages(document, options.working_size)
    for name, milliseconds in recorder.milliseconds.items():
        print(f"{name:<20}{milliseconds:8.1f} ms")
    print(f"Saved {save_previews(recorder, folder).resolve()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
