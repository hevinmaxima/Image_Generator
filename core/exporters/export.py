"""Export service: checks a drawing and writes it as an SVG or PNG file."""

from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path

from core.exporters.png_renderer import output_size, render_image
from core.exporters.single_line_validation import find_single_line_errors
from core.exporters.svg_document import find_single_line_document_errors, to_svg_document
from core.files import explain_write_error, write_safely
from core.geometry.validation import find_problems
from core.models.line_art import GenerationMode, LineArtResult
from core.models.line_style import LineStyle

MAX_LONGEST_SIDE = 20_000
_MAX_PIXELS = 200_000_000


class ExportError(Exception):
    """A drawing could not be exported. The message is suitable for showing to the user."""


class ExportFormat(StrEnum):
    SVG = "svg"
    PNG = "png"


@dataclass(frozen=True)
class ExportOptions:
    format: ExportFormat = ExportFormat.SVG
    transparent: bool = False  # otherwise the background is white
    longest_side: int = 3000  # in pixels, for PNG only
    style: LineStyle = LineStyle()

    def __post_init__(self) -> None:
        if not 1 <= self.longest_side <= MAX_LONGEST_SIDE:
            raise ValueError(f"longest_side must be from 1 to {MAX_LONGEST_SIDE}")


def export_line_art(result: LineArtResult, path: Path, options: ExportOptions) -> None:
    """Write the drawing without changing its geometry. Raises ExportError on any failure."""
    _check(result)
    try:
        if options.format is ExportFormat.SVG:
            document = to_svg_document(result, options.transparent, options.style)
            if result.mode is GenerationMode.SINGLE_LINE:
                _refuse_if_any(find_single_line_document_errors(document))
            write_safely(path, lambda file: _write_text(file, document))
        else:
            width, height = output_size(result, options.longest_side)
            if width * height > _MAX_PIXELS:
                raise ExportError(f"{width} × {height} pixels is too large. Choose a smaller size.")
            image = render_image(result, options.longest_side, options.transparent, options.style)
            write_safely(path, lambda file: image.save(file, format="PNG"))
    except OSError as error:
        raise ExportError(explain_write_error(path, error)) from error
    except MemoryError as error:
        raise ExportError("There is not enough memory. Choose a smaller size.") from error


def _check(result: LineArtResult) -> None:
    if not result.paths:
        raise ExportError("There are no lines to export.")
    # Fitted curves may swing slightly past the border.
    margin = max(2.0, 0.01 * max(result.width, result.height))
    if result.mode is GenerationMode.SINGLE_LINE:
        _refuse_if_any(find_single_line_errors(result, margin))
    else:
        _refuse_if_any(find_problems(result, margin))


def _refuse_if_any(errors: list[str]) -> None:
    if errors:
        raise ExportError("The drawing is invalid and was not exported: " + "; ".join(errors[:3]))


def _write_text(path: Path, text: str) -> None:
    path.write_text(text, encoding="utf-8", newline="\n")
