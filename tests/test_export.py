"""Tests for SVG and PNG export."""

import math
import os
import xml.etree.ElementTree as ET
from dataclasses import replace
from pathlib import Path

import cv2
import numpy as np
import pytest
from PIL import Image
from PySide6.QtCore import QByteArray
from PySide6.QtGui import QImage, QPainter
from PySide6.QtSvg import QSvgRenderer

from core.engines.generate import generate_line_art
from core.exporters import export, png_renderer
from core.exporters.export import ExportError, ExportFormat, ExportOptions, export_line_art
from core.exporters.svg_document import find_single_line_document_errors, to_svg_document
from core.exporters.svg_path import to_svg_path_data
from core.models.image_document import ImageDocument
from core.models.line_art import LineArtResult, LineSegment, PathData
from core.models.multi_line_config import MultiLineConfig
from core.models.shading_config import HatchingConfig
from core.models.single_line_config import SingleLineConfig

SVG = "{http://www.w3.org/2000/svg}"
PNG = ExportOptions(ExportFormat.PNG)


def _document() -> ImageDocument:
    image = np.full((300, 400), 235, np.uint8)
    cv2.circle(image, (130, 150), 70, 40, -1)
    cv2.rectangle(image, (240, 90), (350, 210), 40, -1)
    return ImageDocument(cv2.cvtColor(image, cv2.COLOR_GRAY2RGB), Path("a.png"), "PNG")


@pytest.fixture(scope="module")
def single() -> LineArtResult:
    return generate_line_art(_document(), SingleLineConfig())


@pytest.fixture(scope="module")
def multi() -> LineArtResult:
    return generate_line_art(_document(), MultiLineConfig(shading=HatchingConfig()))


# --- SVG


def test_svg_keeps_canvas_layers_style_and_geometry(tmp_path: Path, multi: LineArtResult) -> None:
    export_line_art(multi, tmp_path / "a.svg", ExportOptions())
    root = ET.parse(tmp_path / "a.svg").getroot()
    assert (root.get("width"), root.get("height")) == ("400", "300")
    assert root.get("viewBox") == "0 0 400 300"
    groups = root.findall(f"{SVG}g")
    assert [group.get("id") for group in groups] == ["hatching", "contours"]
    paths = [path for group in groups for path in group]
    assert [path.get("d") for path in paths] == [to_svg_path_data(path) for path in multi.paths]
    for element, path in zip(paths, multi.paths, strict=True):
        assert float(element.get("stroke-width")) == pytest.approx(path.stroke_width, abs=1e-3)
    assert all(group.get("fill") == "none" and group.get("stroke") for group in groups)


def test_svg_background_is_optional(multi: LineArtResult) -> None:
    assert ET.fromstring(to_svg_document(multi)).find(f"{SVG}rect") is not None
    assert ET.fromstring(to_svg_document(multi, transparent=True)).find(f"{SVG}rect") is None


def test_single_line_svg_has_one_verified_line(tmp_path: Path, single: LineArtResult) -> None:
    export_line_art(single, tmp_path / "a.svg", ExportOptions())
    text = (tmp_path / "a.svg").read_text(encoding="utf-8")
    assert find_single_line_document_errors(text) == []
    (path,) = ET.fromstring(text).iter(f"{SVG}path")
    assert path.get("d").upper().count("M") == 1


def test_invalid_single_line_is_not_written(tmp_path: Path, single: LineArtResult) -> None:
    path = single.paths[0]
    jump = replace(path, segments=(LineSegment((math.inf, 0)),))
    for paths in ((path, path), (jump,)):
        with pytest.raises(ExportError, match="not exported"):
            export_line_art(replace(single, paths=paths), tmp_path / "a.svg", ExportOptions())
    assert list(tmp_path.iterdir()) == []


def test_broken_document_is_refused(
    tmp_path: Path, single: LineArtResult, monkeypatch: pytest.MonkeyPatch
) -> None:
    good = to_svg_document(single)
    d = to_svg_path_data(single.paths[0])
    broken = {
        "move commands": good.replace(d, d + "M1,1L2,2"),
        "main paths": good.replace('id="single_line"', 'id="other"'),
        "not marked as decoration": good.replace("</svg>", '<path d="M0,0L1,1"/></svg>'),
        "invalid": good[:-20],
    }
    for reason, text in broken.items():
        monkeypatch.setattr(export, "to_svg_document", lambda *args, text=text: text)
        with pytest.raises(ExportError, match=reason):
            export_line_art(single, tmp_path / "a.svg", ExportOptions())
    decorated = good.replace(
        "</svg>", '<g data-role="decoration"><path d="M0,0L1,1M5,5L6,6"/></g></svg>'
    )
    assert find_single_line_document_errors(decorated) == []


# --- PNG


@pytest.mark.parametrize(
    ("longest", "size"), [(400, (400, 300)), (1000, (1000, 750)), (37, (37, 28))]
)
def test_png_has_requested_dimensions(
    tmp_path: Path, multi: LineArtResult, longest: int, size: tuple[int, int]
) -> None:
    export_line_art(multi, tmp_path / "a.png", replace(PNG, longest_side=longest))
    with Image.open(tmp_path / "a.png") as image:
        assert image.size == size


def test_png_background(tmp_path: Path, multi: LineArtResult) -> None:
    export_line_art(multi, tmp_path / "white.png", replace(PNG, longest_side=800))
    export_line_art(multi, tmp_path / "clear.png", replace(PNG, longest_side=800, transparent=True))
    white = np.asarray(Image.open(tmp_path / "white.png").convert("L"))
    clear = np.asarray(Image.open(tmp_path / "clear.png"))
    assert white[5, 5] == 255
    assert white.min() == 0
    assert clear.shape[2] == 4
    assert clear[5, 5, 3] == 0
    np.testing.assert_array_equal(clear[:, :, 3], 255 - white)


@pytest.mark.parametrize("name", ["single", "multi"])
def test_png_matches_svg(name: str, request: pytest.FixtureRequest, tmp_path: Path) -> None:
    result = request.getfixturevalue(name)
    export_line_art(result, tmp_path / "a.png", replace(PNG, longest_side=1200))
    ours = np.asarray(Image.open(tmp_path / "a.png").convert("L")).astype(float)
    renderer = QSvgRenderer(QByteArray(to_svg_document(result).encode()))
    picture = QImage(4800, 3600, QImage.Format.Format_Grayscale8)  # reduced below for precision
    picture.fill(255)
    painter = QPainter(picture)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    renderer.render(painter)
    painter.end()
    pixels = np.frombuffer(picture.constBits(), np.uint8).reshape(3600, -1)[:, :4800]
    theirs = cv2.resize(pixels, (1200, 900), interpolation=cv2.INTER_AREA).astype(float)
    assert (255 - ours).sum() == pytest.approx((255 - theirs).sum(), rel=0.05)
    blurred = [cv2.GaussianBlur(image, (0, 0), 1) for image in (ours, theirs)]
    assert np.abs(blurred[0] - blurred[1]).max() < 60


def test_strips_join_without_seams(single: LineArtResult, monkeypatch: pytest.MonkeyPatch) -> None:
    whole = np.asarray(png_renderer.render_image(single, 500, False))
    monkeypatch.setattr(png_renderer, "_STRIP_HEIGHT", 17)
    strips = np.asarray(png_renderer.render_image(single, 500, False)).astype(int)
    # Cutting a line at a strip can shift its edge by a quarter pixel, but never leave a gap.
    assert np.abs(whole - strips).max() <= 64
    assert np.count_nonzero(whole != strips) < 0.002 * whole.size


@pytest.mark.parametrize("width", [0.5, 1, 2.4, 7])
@pytest.mark.parametrize("angle", [0, 20, 45, 90])
def test_png_line_width_is_exact(multi: LineArtResult, width: float, angle: float) -> None:
    offset = 100 * np.array([np.cos(np.radians(angle)), np.sin(np.radians(angle))])
    start, end = (tuple((np.array([200.3, 150.2]) + sign * offset).tolist()) for sign in (-1, 1))
    line = PathData(start, (LineSegment(end),), False, width, "test")
    ink = np.asarray(png_renderer.render_image(replace(multi, paths=(line,)), 800, True))[:, :, 3]
    area = 200 * width + np.pi * width**2 / 4  # with round ends
    assert ink.sum() / 255 / 4 == pytest.approx(area, rel=0.08)


# --- failures


def test_write_failures_are_explained_and_keep_old_file(
    tmp_path: Path, multi: LineArtResult, monkeypatch: pytest.MonkeyPatch
) -> None:
    with pytest.raises(ExportError, match="folder does not exist"):
        export_line_art(multi, tmp_path / "missing" / "a.svg", ExportOptions())
    old = tmp_path / "a.png"
    old.write_bytes(b"old")

    def refuse(*args: object) -> None:
        raise PermissionError(13, "denied")

    monkeypatch.setattr(os, "replace", refuse)
    with pytest.raises(ExportError, match="another program"):
        export_line_art(multi, old, PNG)
    assert old.read_bytes() == b"old"
    assert list(tmp_path.iterdir()) == [old]


def test_empty_drawing_and_excessive_size_are_refused(tmp_path: Path, multi: LineArtResult) -> None:
    with pytest.raises(ExportError, match="no lines"):
        export_line_art(replace(multi, paths=()), tmp_path / "a.svg", ExportOptions())
    with pytest.raises(ExportError, match="too large"):
        export_line_art(multi, tmp_path / "a.png", replace(PNG, longest_side=20_000))
    with pytest.raises(ValueError, match="longest_side"):
        ExportOptions(longest_side=0)
