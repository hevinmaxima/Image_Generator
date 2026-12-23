"""Tests for reading SVG path data and judging its continuity."""

import numpy as np
import pytest

from core.exporters.svg_parser import find_continuity_errors, parse_path_data


def _points(data: str) -> list[tuple[float, float]]:
    (subpath,) = parse_path_data(data).subpaths
    return subpath.points


@pytest.mark.parametrize(
    ("data", "points"),
    [
        ("M1,2L3,4", [(1, 2), (3, 4)]),
        ("m 1 2 l 3 4 5 6", [(1, 2), (4, 6), (9, 12)]),
        ("M0 0 10 0 10 10", [(0, 0), (10, 0), (10, 10)]),  # further pairs are lines
        ("m5 5 1 1 1 1", [(5, 5), (6, 6), (7, 7)]),
        ("M1 1H5V7h-2v-3", [(1, 1), (5, 1), (5, 7), (3, 7), (3, 4)]),
        ("M0,0C1,1 2,2 3,3S5,5 6,6", [(0, 0), (3, 3), (6, 6)]),
        ("M0,0q1,1 2,2t3,3", [(0, 0), (2, 2), (5, 5)]),
        ("M0 0A5 5 0 01 10 0", [(0, 0), (10, 0)]),  # flags may touch each other
        ("M.5.5L-1-2 1e1,2.5E-1", [(0.5, 0.5), (-1, -2), (10, 0.25)]),
    ],
)
def test_commands_are_understood(data: str, points: list[tuple[float, float]]) -> None:
    np.testing.assert_allclose(_points(data), points)


@pytest.mark.parametrize(
    "data",
    ["L1,1", "M1", "M1,1L", "M1,1L2", "M1,1 X", "M1,1Lnan,2", "M0,0C1,1 2,2", "M1e999,0L1,1", "Z"],
)
def test_malformed_data_is_rejected(data: str) -> None:
    with pytest.raises(ValueError, match=r"."):
        parse_path_data(data)
    assert "invalid" in find_continuity_errors(data)[0]


@pytest.mark.parametrize(
    "data",
    [
        "M0,0L10,0",
        "M0,0L10,0L10,10Z",  # a loop
        "M0,0L10,10L10,0L0,10",  # crosses itself
        "M0,0C5,5 5,-5 0,0",  # starts and ends at the same point
        "M0,0L10,0L0,0L10,0",  # retraced
    ],
)
def test_one_connected_line_is_accepted(data: str) -> None:
    assert find_continuity_errors(data) == []


@pytest.mark.parametrize(
    ("data", "reason"),
    [
        ("M0,0L10,0M20,0L30,0", "2 move commands"),
        ("M0,0L10,0m5,0l5,0", "2 move commands"),
        ("M0,0L10,0M10,0L20,0", "2 move commands"),  # even without a visible gap
        ("M0,0L10,0M5,5", "2 move commands"),
        ("M0,0L10,0L10,10ZL5,5", "continues after it was closed"),
        ("M0,0", "draws nothing"),
        ("M0,0L0,0Z", "draws nothing"),
        ("", "0 move commands"),
    ],
)
def test_disconnected_or_empty_paths_are_refused(data: str, reason: str) -> None:
    assert reason in " ".join(find_continuity_errors(data))
