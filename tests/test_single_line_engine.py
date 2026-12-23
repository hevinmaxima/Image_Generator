"""Tests for the finished single-line drawing."""

import math
import re
from dataclasses import replace
from pathlib import Path

import cv2
import numpy as np
import pytest

from core.engines.assembly import GenerationError
from core.engines.single_line import engine
from core.engines.single_line.engine import generate_single_line
from core.engines.single_line.route_geometry import fit_route
from core.engines.single_line.route_planner import RoutePlan, SectionKind, plan_route
from core.engines.single_line.skeleton_graph import build_skeleton_graph
from core.exporters.single_line_validation import PRIMARY_LAYER, find_single_line_errors
from core.exporters.svg_path import to_svg_path_data
from core.geometry.flattening import count_crossings, flatten
from core.image.thinning import thin
from core.models.image_document import ImageDocument
from core.models.line_art import (
    CubicSegment,
    LineArtResult,
    LineSegment,
    PathData,
    ReportStatus,
)
from core.models.single_line_config import SingleLineConfig


def _document(gray: np.ndarray) -> ImageDocument:
    return ImageDocument(cv2.cvtColor(gray, cv2.COLOR_GRAY2RGB), Path("a.png"), "PNG")


def _two_shapes() -> ImageDocument:
    image = np.full((300, 400), 235, np.uint8)
    cv2.circle(image, (130, 150), 70, 40, -1)
    cv2.rectangle(image, (240, 90), (350, 210), 40, -1)
    return _document(image)


def _plan(*lines: list[tuple[int, int]], size: int = 100) -> RoutePlan:
    mask = np.zeros((size, size), np.uint8)
    for line in lines:
        cv2.polylines(mask, [np.array(line)], False, 255, 1)
    return plan_route(build_skeleton_graph(thin(mask)), np.ones((size, size), np.float32))


# --- smoothing


def _flatten_sections(plan: RoutePlan, size: int = 100) -> list[np.ndarray]:
    sections = fit_route(plan, 1.0, (size, size))
    assert len(sections) == len(plan.sections)
    curves = []
    for section, segments in zip(plan.sections, sections, strict=True):
        start = tuple(section.points[0].tolist())
        assert segments[-1].end == tuple(section.points[-1].tolist())
        curves.append(flatten(start, segments))
    return curves


@pytest.mark.parametrize("seed", range(6))
def test_smoothing_keeps_order_connections_and_shape(seed: int) -> None:
    noise = np.random.default_rng(seed).integers(0, 256, (100, 100), dtype=np.uint8)
    smooth = cv2.normalize(cv2.GaussianBlur(noise, (0, 0), 2), None, 0, 255, cv2.NORM_MINMAX)
    graph = build_skeleton_graph(thin(cv2.Canny(smooth, 100, 250)))
    plan = plan_route(graph, np.ones((100, 100), np.float32), min_component=6, min_spur=3)
    curves = _flatten_sections(plan)
    for section, curve in zip(plan.sections, curves, strict=True):
        assert curve.min() >= -2
        assert curve.max() <= 101
        if section.kind is SectionKind.DRAWN:
            gaps = np.hypot(*(curve[:, np.newaxis] - section.points).transpose(2, 0, 1))
            assert gaps.min(axis=1).max() < 3
    for before, after in zip(curves[:-1], curves[1:], strict=True):
        np.testing.assert_array_equal(before[-1], after[0])


def test_retraced_lines_use_exactly_the_same_curve() -> None:
    plan = _plan([(10, 50), (90, 50)], [(50, 50), (52, 60), (60, 72), (64, 90)])
    curves = _flatten_sections(plan)
    by_line: dict[int, list[np.ndarray]] = {}
    for section, curve in zip(plan.sections, curves, strict=True):
        by_line.setdefault(section.line, []).append(curve[::-1] if section.is_reversed else curve)
    repeated = [passes for passes in by_line.values() if len(passes) > 1]
    assert repeated
    for first, second in repeated:
        np.testing.assert_allclose(first, second, atol=1e-9)


def test_connector_continues_the_lines_it_joins() -> None:
    # The second line is lower, so a straight connector would have two kinks.
    plan = _plan([(5, 40), (40, 40)], [(60, 48), (95, 48)])
    sections = fit_route(plan, 1.0, (100, 100))
    index = [section.kind for section in plan.sections].index(SectionKind.CONNECTOR)
    (connector,) = sections[index]
    assert isinstance(connector, CubicSegment)
    start = plan.sections[index].points[0]
    assert connector.control1[1] == pytest.approx(start[1])
    assert connector.control2[1] == pytest.approx(connector.end[1])


# --- complete drawing and report


def test_two_shapes_become_one_verified_line() -> None:
    result = generate_single_line(_two_shapes(), SingleLineConfig())
    (path,) = result.paths
    assert re.findall("[Mm]", to_svg_path_data(path)) == ["M"]
    report = result.report
    assert report is not None
    assert (report.move_commands, report.subpaths) == (1, 1)
    assert report.is_single_connected_path
    assert report.joined_components == 2
    assert report.connector_count >= 1
    assert 30 < report.longest_connector < 60
    visible = report.path_length - report.retraced_length
    outlines = 2 * math.pi * 70 + 2 * (110 + 120)
    assert visible - report.connector_length == pytest.approx(outlines, rel=0.05)
    assert result == generate_single_line(_two_shapes(), SingleLineConfig())


def test_simple_shape_is_a_closed_success_without_compromises() -> None:
    image = np.full((300, 400), 235, np.uint8)
    cv2.circle(image, (200, 150), 90, 40, -1)
    result = generate_single_line(_document(image), SingleLineConfig())
    assert result.paths[0].closed
    assert result.report.status is ReportStatus.SUCCESS
    assert result.report.intersections == 0
    assert result.report.retraced_length == 0


def test_poor_compromise_is_a_warning() -> None:
    image = np.full((400, 400), 235, np.uint8)
    cv2.circle(image, (40, 40), 20, 40, -1)
    cv2.circle(image, (360, 360), 20, 40, -1)
    result = generate_single_line(_document(image), SingleLineConfig())
    assert result.report.status is ReportStatus.WARNING
    assert result.report.is_single_connected_path
    assert result.notes == result.report.warnings != ()


def test_large_source_is_measured_in_its_own_pixels() -> None:
    image = np.full((3000, 4000), 235, np.uint8)
    cv2.rectangle(image, (1000, 800), (3000, 2200), 40, -1)
    report = generate_single_line(_document(image), SingleLineConfig()).report
    assert report.path_length == pytest.approx(6800, rel=0.02)


def test_failed_check_blocks_the_result(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(engine, "find_single_line_errors", lambda *args: ["broken"])
    with pytest.raises(GenerationError, match="not one continuous line.*broken"):
        generate_single_line(_two_shapes(), SingleLineConfig())


def test_empty_image_is_an_error() -> None:
    with pytest.raises(GenerationError, match="No lines"):
        generate_single_line(_document(np.full((50, 50), 200, np.uint8)), SingleLineConfig())


# --- validation of results


@pytest.fixture(scope="module")
def valid() -> LineArtResult:
    return generate_single_line(_two_shapes(), SingleLineConfig())


def test_validator_accepts_only_one_main_path(valid: LineArtResult) -> None:
    assert find_single_line_errors(valid, 2) == []
    path = valid.paths[0]
    assert "2 main paths" in find_single_line_errors(replace(valid, paths=(path, path)))[0]
    assert "0 main paths" in find_single_line_errors(replace(valid, paths=()))[0]
    frame = PathData((0, 0), (LineSegment((9, 9)),), False, 1, "frame")
    assert find_single_line_errors(replace(valid, paths=(path, frame)), 2) == []
    assert path.layer == PRIMARY_LAYER


def test_validator_reports_broken_geometry(valid: LineArtResult) -> None:
    path = valid.paths[0]
    outside = LineSegment((9999, 0))
    broken = {
        "invalid coordinates": replace(path, start=(math.nan, 0)),
        "leaves the canvas": replace(path, segments=(*path.segments, outside), closed=False),
        "without length": replace(
            path, segments=(*path.segments, LineSegment(path.segments[-1].end)), closed=False
        ),
    }
    for reason, item in broken.items():
        assert reason in " ".join(find_single_line_errors(replace(valid, paths=(item,)), 2))


def test_validator_checks_the_written_svg(
    valid: LineArtResult, monkeypatch: pytest.MonkeyPatch
) -> None:
    target = "core.exporters.single_line_validation.to_svg_path_data"
    data = to_svg_path_data(valid.paths[0])
    monkeypatch.setattr(target, lambda path: data + "M1,1L2,2")
    assert "2 move commands" in find_single_line_errors(valid, 2)[0]
    monkeypatch.setattr(target, lambda path: "M1,1L2,2")
    assert "differs" in find_single_line_errors(valid, 2)[0]


# --- crossings


def test_crossings_are_counted() -> None:
    cross = [np.array([[0, 0], [10, 10]], float), np.array([[0, 10], [10, 0]], float)]
    assert count_crossings(cross) == 1
    touching = [np.array([[0, 0], [5, 5], [10, 0]], float), np.array([[5, 5], [5, 10]], float)]
    assert count_crossings(touching) == 0
    same = [np.array([[0, 0], [10, 0]], float)] * 2
    assert count_crossings(same) == 0
    grid = [np.array([[0, y], [100, y]], float) for y in range(5, 100, 10)]
    grid += [np.array([[x, 0], [x, 100]], float) for x in range(5, 100, 10)]
    assert count_crossings(grid) == 100
    assert count_crossings([]) == 0
