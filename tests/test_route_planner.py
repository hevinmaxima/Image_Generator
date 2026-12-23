"""Tests for planning one uninterrupted route."""

import itertools
from collections import Counter
from pathlib import Path

import cv2
import numpy as np
import pytest
from PIL import Image

from core.engines.single_line.network import Link, simplify
from core.engines.single_line.parity import Option, choose_extra_lines
from core.engines.single_line.route_planner import (
    RoutePlan,
    RoutePlanningError,
    SectionKind,
    plan_image_route,
    plan_route,
)
from core.engines.single_line.skeleton_graph import SkeletonGraph, build_skeleton_graph
from core.engines.single_line.trail import order_links
from core.image.thinning import thin
from core.models.normalized_image import NormalizedImage
from core.models.single_line_config import RouteCosts, SingleLineConfig
from tools.inspect_route import main

SIZE = 100
UNIFORM = np.ones((SIZE, SIZE), np.float32)

type Line = list[tuple[int, int]]


def _graph(*lines: Line) -> SkeletonGraph:
    mask = np.zeros((SIZE, SIZE), np.uint8)
    for line in lines:
        cv2.polylines(mask, [np.array(line)], False, 255, 1)
    return build_skeleton_graph(thin(mask))


def _check_route(plan: RoutePlan, graph: SkeletonGraph) -> None:
    """Check everything that makes this one honest route through the graph."""
    steps = np.abs(np.diff(plan.points, axis=0)).max(axis=1)
    assert np.isfinite(plan.points).all()
    assert (steps > 0).all()
    for before, after in itertools.pairwise(plan.sections):
        np.testing.assert_array_equal(before.points[-1], after.points[0])

    # The lines drawn for the first time are exactly the graph's lines, minus the reported ones.
    drawn = plan.length(SectionKind.DRAWN)
    assert drawn + plan.omission.length == pytest.approx(graph.total_length)

    # Whatever is retraced was drawn before, over the same points.
    seen = set()
    for section in plan.sections:
        points = [tuple(point) for point in section.points.tolist()]
        shape = min(tuple(points), tuple(points[::-1]))
        assert (section.kind is SectionKind.RETRACED) <= (shape in seen)
        seen.add(shape)


# --- graphs by number of odd nodes


def test_loop_without_odd_nodes_is_drawn_once_and_closed() -> None:
    graph = _graph([(20, 20), (80, 20), (80, 70), (20, 70), (20, 20)])
    plan = plan_route(graph, UNIFORM)
    _check_route(plan, graph)
    assert plan.is_closed
    assert [section.kind for section in plan.sections] == [SectionKind.DRAWN]
    assert plan.warnings == ()


@pytest.mark.parametrize(
    "lines",
    [
        [[(10, 50), (90, 50)]],
        [[(20, 20), (60, 20), (60, 60), (20, 60), (20, 20)], [(60, 40), (90, 40)]],
    ],
)
def test_two_odd_nodes_need_no_extra_lines(lines: list[Line]) -> None:
    graph = _graph(*lines)
    assert len(graph.odd_nodes) == 2
    plan = plan_route(graph, UNIFORM)
    _check_route(plan, graph)
    assert not plan.is_closed
    assert {section.kind for section in plan.sections} == {SectionKind.DRAWN}


def test_t_shape_retraces_only_its_shortest_arm() -> None:
    graph = _graph([(10, 50), (90, 50)], [(50, 50), (50, 70)])
    assert len(graph.odd_nodes) == 4
    plan = plan_route(graph, UNIFORM)
    _check_route(plan, graph)
    assert plan.odd_nodes == 4
    assert plan.connectors == ()
    assert plan.length(SectionKind.RETRACED) == pytest.approx(20, abs=1)


def test_crossing_is_passed_straight_when_possible() -> None:
    # A figure eight has one crossing and no odd nodes.
    graph = _graph([(25, 30), (75, 70), (90, 50), (75, 30), (25, 70), (10, 50), (25, 30)])
    plan = plan_route(graph, UNIFORM)
    _check_route(plan, graph)
    (junction,) = (
        node.position for node, degree in zip(graph.nodes, graph.degrees, strict=True) if degree > 2
    )
    points = plan.points[:-1]
    passages = np.flatnonzero((points == junction).all(axis=1))
    assert len(passages) == 2
    for index in passages:
        arriving = points[index] - points[index - 8]
        leaving = points[(index + 8) % len(points)] - points[index]
        assert arriving @ leaving / np.hypot(*arriving) / np.hypot(*leaving) > 0.9


# --- disconnected components


def test_gap_in_a_line_is_closed_and_reported() -> None:
    graph = _graph([(10, 50), (45, 50)], [(55, 50), (90, 50)])
    plan = plan_route(graph, UNIFORM)
    _check_route(plan, graph)
    assert plan.joined_components == 2
    (connector,) = plan.connectors
    assert sorted(connector.points.tolist()) == [[45, 50], [55, 50]]
    assert plan.length(SectionKind.RETRACED) == 0


def test_connector_can_attach_in_the_middle_of_a_line() -> None:
    graph = _graph([(10, 30), (90, 30)], [(50, 40), (50, 90)])
    plan = plan_route(graph, UNIFORM)
    _check_route(plan, graph)
    assert max(section.length for section in plan.connectors) < 13


def test_every_component_is_joined() -> None:
    lines = [[(10, y), (80, y)] for y in range(10, 95, 12)]
    graph = _graph(*lines)
    plan = plan_route(graph, UNIFORM)
    _check_route(plan, graph)
    assert plan.joined_components == len(lines)
    assert len(plan.connectors) >= len(lines) - 1


# --- connector costs


def test_connector_prefers_continuing_direction_over_distance() -> None:
    # From the end at (40, 50), the line ahead is 14 away and the end above it 12.
    lines: list[Line] = [[(5, 50), (40, 50)], [(54, 50), (90, 50)], [(40, 38), (40, 5)]]
    graph = _graph(*lines)

    def joins_straight_on(costs: RouteCosts) -> bool:
        plan = plan_route(graph, UNIFORM, costs=costs)
        _check_route(plan, graph)
        first = min(plan.connectors, key=lambda section: abs(section.length - 14))
        return sorted(first.points.tolist()) == [[40, 50], [54, 50]]

    assert joins_straight_on(RouteCosts())
    distances = plan_route(graph, UNIFORM, costs=RouteCosts(misalignment=0)).connectors
    assert min(section.length for section in distances) == pytest.approx(12)


def test_connector_avoids_areas_where_it_would_stand_out() -> None:
    graph = _graph([(20, 10), (20, 90)], [(40, 10), (40, 90)])
    disruption = np.ones((SIZE, SIZE), np.float32)
    disruption[60:75] = 0
    plan = plan_route(graph, disruption, costs=RouteCosts(disruption=5))
    _check_route(plan, graph)
    rows = [section.points[:, 1].mean() for section in plan.connectors]
    assert any(60 <= row < 75 for row in rows)


# --- simplification and reporting


def test_omitted_lines_are_reported() -> None:
    graph = _graph([(10, 50), (90, 50)], [(50, 50), (50, 54)], [(10, 80), (18, 80)])
    plan = plan_route(graph, UNIFORM, min_component=20, min_spur=8)
    _check_route(plan, graph)
    assert (plan.omission.spurs, plan.omission.components) == (1, 1)
    assert plan.omission.component_length == 8
    assert len(plan.connectors) == 0


def test_line_ends_are_not_mistaken_for_spurs() -> None:
    graph = _graph([(10, 50), (15, 50)])
    network, omission = simplify(graph, 0, 100)
    assert len(network.links) == 1
    assert omission.spurs == 0


def test_poor_compromises_cause_warnings() -> None:
    graph = _graph([(5, 5), (15, 5)], [(85, 95), (95, 95)], [(50, 50), (53, 50)])
    warnings = " ".join(plan_route(graph, UNIFORM, min_component=5).warnings)
    assert "not in the image" in warnings
    assert "longest added connection" in warnings
    comb = [[(10, 20), (90, 20)], *([(x, 20), (x, 90)] for x in range(10, 95, 16))]
    costly_gaps = RouteCosts(branch=1000, disruption=100)
    assert "retraced" in " ".join(plan_route(_graph(*comb), UNIFORM, costs=costly_gaps).warnings)
    many_short = [[(x, 10), (x, 20)] for x in range(10, 95, 8)]
    omitted = plan_route(_graph([(10, 60), (90, 60)], *many_short), UNIFORM, min_component=30)
    assert "left out" in " ".join(omitted.warnings)


def test_missing_lines_are_an_error() -> None:
    with pytest.raises(RoutePlanningError, match="No lines"):
        plan_route(_graph(), UNIFORM)
    with pytest.raises(RoutePlanningError, match="shorter"):
        plan_route(_graph([(10, 10), (20, 10)]), UNIFORM, min_component=50)


# --- complex input


@pytest.mark.parametrize("seed", range(8))
def test_complex_graph_gives_valid_repeatable_route(seed: int) -> None:
    noise = np.random.default_rng(seed).integers(0, 256, (SIZE, SIZE), dtype=np.uint8)
    smooth = cv2.GaussianBlur(noise, (0, 0), 1 + seed / 4)
    smooth = cv2.normalize(smooth, None, 0, 255, cv2.NORM_MINMAX)
    graph = build_skeleton_graph(thin(cv2.Canny(smooth, 100, 250)))
    disruption = (noise / 255).astype(np.float32)
    plan = plan_route(graph, disruption, min_component=6, min_spur=3)
    assert len(plan.sections) > 20
    _check_route(plan, graph)
    again = plan_route(graph, disruption, min_component=6, min_spur=3)
    np.testing.assert_array_equal(plan.points, again.points)


def test_image_route_and_tool(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    pixels = np.full((300, 400, 3), 235, np.uint8)
    cv2.circle(pixels, (130, 150), 70, (40, 40, 40), -1)
    cv2.rectangle(pixels, (240, 90), (350, 210), (40, 40, 40), -1)
    plan = plan_image_route(NormalizedImage(pixels, 400, 300), SingleLineConfig())
    assert plan.joined_components == 2
    assert 1 <= len(plan.connectors) <= 2

    Image.fromarray(pixels).save(tmp_path / "a.png")
    Image.new("RGB", (50, 50)).save(tmp_path / "flat.png")
    output = str(tmp_path / "out")
    assert main([str(tmp_path / "a.png"), "--output", output]) == 0
    assert "Connections added" in capsys.readouterr().out
    assert (tmp_path / "out" / "route.png").exists()
    assert main([str(tmp_path / "flat.png"), "--output", output]) == 1
    assert "No lines" in capsys.readouterr().err


def test_invalid_settings_are_rejected() -> None:
    for settings in ({"detail": 101}, {"min_spur_percent": -1}, {"working_size": 0}):
        with pytest.raises(ValueError, match="must"):
            SingleLineConfig(**settings)
    with pytest.raises(ValueError, match="retrace"):
        RouteCosts(retrace=0)


# --- parity and ordering on abstract graphs


def _random_options(random: np.random.Generator, nodes: int, count: int) -> list[Option]:
    chain = [(node, node + 1) for node in range(nodes - 1)]
    extra = [tuple(random.integers(0, nodes, 2).tolist()) for _ in range(count)]
    return [(a, b, float(random.uniform(1, 10))) for a, b in [*chain, *extra]]


def _odd_after(options: list[Option], chosen: set[int], odd: set[int]) -> set[int]:
    changed = set(odd)
    for index in chosen:
        a, b, _ = options[index]
        changed ^= {a}
        changed ^= {b}
    return changed


@pytest.mark.parametrize("seed", range(30))
def test_extra_lines_leave_two_odd_nodes_at_nearly_lowest_cost(seed: int) -> None:
    random = np.random.default_rng(seed)
    options = _random_options(random, 7, 6)
    odd = set(random.choice(7, 2 * int(random.integers(1, 4)), replace=False).tolist())
    chosen = choose_extra_lines(7, options, odd)
    assert len(_odd_after(options, chosen, odd)) == 2

    def cost(indices: set[int]) -> float:
        return sum(options[index][2] for index in indices)

    subsets = (
        {index for index in range(len(options)) if bits >> index & 1}
        for bits in range(1 << len(options))
    )
    best = min(cost(item) for item in subsets if len(_odd_after(options, item, odd)) <= 2)
    assert cost(chosen) <= 1.5 * best + 5


def test_extra_lines_need_connected_options() -> None:
    assert choose_extra_lines(3, [], set()) == set()
    with pytest.raises(ValueError, match="connect"):
        choose_extra_lines(4, [(0, 1, 1.0), (2, 3, 1.0)], {0, 3})


def _link(a: int, b: int, positions: np.ndarray, random: np.random.Generator) -> Link:
    middle = random.uniform(0, 100, (1, 2))
    return Link(a, b, np.vstack([positions[a], middle, positions[b]]))


@pytest.mark.parametrize("seed", range(20))
def test_ordering_uses_every_link_once(seed: int) -> None:
    random = np.random.default_rng(seed)
    positions = random.uniform(0, 100, (8, 2))
    # A random walk leaves at most two odd nodes. It includes loops and repeated links.
    walk = random.integers(0, 8, 40).tolist()
    links = [_link(a, b, positions, random) for a, b in itertools.pairwise(walk)]
    random.shuffle(links)
    route = order_links(links)
    assert Counter(index for index, _ in route) == Counter(range(len(links)))
    ends = [
        (links[index].end, links[index].start)
        if backward
        else (links[index].start, links[index].end)
        for index, backward in route
    ]
    assert all(before[1] == after[0] for before, after in itertools.pairwise(ends))


def test_ordering_rejects_impossible_graphs() -> None:
    positions = np.array([[0, 0], [10, 0], [0, 10], [10, 10]], float)
    random = np.random.default_rng(0)
    star = [_link(0, node, positions, random) for node in (1, 2, 3)]
    with pytest.raises(ValueError, match="odd"):
        order_links(star)
    apart = [_link(0, 0, positions, random), _link(1, 1, positions, random)]
    with pytest.raises(ValueError, match="connected"):
        order_links(apart)
    assert order_links([]) == []
