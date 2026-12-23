"""Tests for image loading and normalization."""

import hashlib
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from core.image.loader import ImageLoadError, load_image

ORIENTATION_TAG = 0x0112


@pytest.mark.parametrize(
    ("name", "expected_format"),
    [
        ("a.jpg", "JPEG"),
        ("a.JPEG", "JPEG"),
        ("a.png", "PNG"),
        ("a.webp", "WEBP"),
        ("a.bmp", "BMP"),
    ],
)
def test_supported_formats_load_without_changing_file(
    tmp_path: Path, name: str, expected_format: str
) -> None:
    path = tmp_path / name
    Image.new("RGB", (40, 20), (200, 30, 30)).save(path)
    before = (hashlib.sha256(path.read_bytes()).hexdigest(), path.stat().st_mtime_ns)

    document = load_image(path)

    assert (document.width, document.height) == (40, 20)
    assert document.source_format == expected_format
    assert not document.has_alpha
    np.testing.assert_allclose(document.pixels[10, 20], (200, 30, 30), atol=6)
    assert (hashlib.sha256(path.read_bytes()).hexdigest(), path.stat().st_mtime_ns) == before


def test_pixels_are_read_only(tmp_path: Path) -> None:
    path = tmp_path / "a.png"
    Image.new("RGB", (4, 4)).save(path)
    with pytest.raises(ValueError, match="read-only"):
        load_image(path).pixels[0, 0, 0] = 1


@pytest.mark.parametrize(
    ("orientation", "size", "red_corner"),
    [(1, (4, 2), (0, 0)), (3, (4, 2), (1, 3)), (6, (2, 4), (0, 1)), (8, (2, 4), (3, 0))],
)
def test_exif_orientation_is_applied(
    tmp_path: Path, orientation: int, size: tuple[int, int], red_corner: tuple[int, int]
) -> None:
    image = Image.new("RGB", (4, 2), "white")
    image.putpixel((0, 0), (255, 0, 0))
    exif = Image.Exif()
    exif[ORIENTATION_TAG] = orientation
    path = tmp_path / "a.png"
    image.save(path, exif=exif)

    document = load_image(path)

    assert (document.width, document.height) == size
    red = np.argwhere((document.pixels == (255, 0, 0)).all(axis=2))
    assert red.tolist() == [list(red_corner)]


def test_damaged_exif_does_not_block_image(tmp_path: Path) -> None:
    path = tmp_path / "a.webp"
    Image.new("RGB", (4, 2)).save(path, exif=b"Exif\x00\x00damaged metadata")
    document = load_image(path)
    assert (document.width, document.height) == (4, 2)


def test_transparency_is_preserved_for_palette_images(tmp_path: Path) -> None:
    image = Image.new("P", (2, 1))
    image.putpalette([255, 0, 0, 0, 255, 0])
    image.putpixel((1, 0), 1)
    path = tmp_path / "a.png"
    image.save(path, transparency=0)

    document = load_image(path)

    assert document.has_alpha
    assert document.pixels[0].tolist() == [[255, 0, 0, 0], [0, 255, 0, 255]]


def test_16_bit_grayscale_is_scaled_not_clipped(tmp_path: Path) -> None:
    path = tmp_path / "a.png"
    Image.fromarray(np.array([[0, 0x8000, 0xFFFF]], dtype=np.uint16)).save(path)
    assert load_image(path).pixels[0].tolist() == [[0] * 3, [128] * 3, [255] * 3]


def test_cmyk_jpeg_becomes_rgb(tmp_path: Path) -> None:
    path = tmp_path / "a.jpg"
    Image.new("CMYK", (8, 8), (0, 255, 255, 0)).save(path)
    np.testing.assert_allclose(load_image(path).pixels[4, 4], (255, 0, 0), atol=6)


def test_unsupported_extension_is_rejected(tmp_path: Path) -> None:
    path = tmp_path / "a.gif"
    Image.new("P", (4, 4)).save(path)
    with pytest.raises(ImageLoadError, match="not a supported file type"):
        load_image(path)


def test_unsupported_content_with_supported_extension_is_rejected(tmp_path: Path) -> None:
    path = tmp_path / "a.png"
    Image.new("P", (4, 4)).save(path, format="GIF")
    with pytest.raises(ImageLoadError, match="not a valid"):
        load_image(path)


@pytest.mark.parametrize("extension", ["jpg", "png", "webp", "bmp"])
def test_truncated_image_is_rejected(tmp_path: Path, extension: str) -> None:
    path = tmp_path / f"a.{extension}"
    noise = np.random.default_rng(0).integers(0, 256, (64, 64, 3), dtype=np.uint8)
    Image.fromarray(noise).save(path)
    data = path.read_bytes()
    path.write_bytes(data[: len(data) // 2])
    with pytest.raises(ImageLoadError):
        load_image(path)


def test_missing_and_empty_files_are_rejected(tmp_path: Path) -> None:
    with pytest.raises(ImageLoadError, match="could not be found"):
        load_image(tmp_path / "missing.jpg")
    empty = tmp_path / "empty.jpg"
    empty.touch()
    with pytest.raises(ImageLoadError, match="not a valid"):
        load_image(empty)


def test_oversized_image_is_rejected(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    path = tmp_path / "a.png"
    Image.new("RGB", (100, 100)).save(path)
    monkeypatch.setattr(Image, "MAX_IMAGE_PIXELS", 1000)
    with pytest.raises(ImageLoadError, match="too large"):
        load_image(path)
