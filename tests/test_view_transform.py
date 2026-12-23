"""Tests for zoom and pan math."""

import pytest

from ui.widgets.view_transform import MAX_SCALE, ViewTransform


@pytest.mark.parametrize(
    ("image", "scale", "offset"),
    [
        ((4000, 2000), 0.1, (0, 100)),
        ((2000, 4000), 0.1, (100, 0)),
        ((100, 50), 1.0, (150, 175)),
    ],
)
def test_fit_shows_whole_image_centered_without_enlarging(
    image: tuple[int, int], scale: float, offset: tuple[int, int]
) -> None:
    view = ViewTransform(image, (400, 400))
    assert view.scale == pytest.approx(scale)
    assert view.offset == pytest.approx(offset)
    assert not view.can_pan
    assert not view.can_zoom_out


def test_zoom_keeps_anchor_in_place() -> None:
    view = ViewTransform((1000, 1000), (500, 500))
    before = view.to_image(120, 340)
    for _ in range(5):
        view.zoom_by(1.25, (120, 340))
    assert view.to_image(120, 340) == pytest.approx(before)


def test_zoom_is_limited() -> None:
    view = ViewTransform((1000, 1000), (500, 500))
    view.zoom_by(1e6)
    assert view.scale == MAX_SCALE
    assert not view.can_zoom_in
    view.zoom_by(1e-6)
    assert view.scale == view.fit_scale
    assert view.is_fitted


def test_pan_stops_at_image_edges() -> None:
    view = ViewTransform((1000, 600), (500, 500))
    view.zoom_to(1.0)
    view.pan_by(9999, 9999)
    assert view.offset == (0, 0)
    view.pan_by(-9999, -9999)
    assert view.offset == (-500, -100)


def test_axis_smaller_than_view_stays_centered() -> None:
    view = ViewTransform((1000, 100), (500, 500))
    view.zoom_to(1.0)
    view.pan_by(-50, 80)
    assert view.offset == (-300, 200)


def test_resize_keeps_scale_and_center_when_zoomed() -> None:
    view = ViewTransform((2000, 2000), (500, 500))
    view.zoom_to(1.0)
    view.pan_by(100, -50)
    center = view.to_image(250, 250)
    view.resize_view((700, 300))
    assert view.scale == 1.0
    assert view.to_image(350, 150) == pytest.approx(center)


def test_resize_refits_fitted_image_and_survives_empty_view() -> None:
    view = ViewTransform((1000, 1000), (500, 500))
    view.resize_view((0, 0))
    view.resize_view((250, 400))
    assert view.scale == 0.25
    assert view.offset == (0, 75)


def test_match_copies_view_between_different_view_sizes() -> None:
    first, second = (ViewTransform((2000, 1000), size) for size in ((500, 500), (500, 460)))
    first.zoom_to(1.0)
    first.pan_by(120, 30)
    second.match(first)
    assert second.scale == 1.0
    assert second.to_image(250, 230) == pytest.approx(first.to_image(250, 250))
    first.fit()
    second.match(first)
    assert second.is_fitted
