"""Tests for the graph of thin lines."""

from collections import Counter
from pathlib import Path

import cv2
import numpy as np
import pytest
from PIL import Image

from core.engines.single_line.skeleton_graph import NodeKind, SkeletonGraph, build_skeleton_graph
from core.image.thinning import thin
from tools.inspect_graph import main, summarize


def _graph(*lines: list[tuple[int, int]], size: int = 60) -> SkeletonGraph:
    """Build a graph from lines drawn through the given x, y points."""
    mask = np.zeros((size, size), np.uint8)
    for line in lines:
        cv2.polylines(mask, [np.array(line)], False, 255, 1)
    return build_skeleton_graph(thin(mask))


def _kinds(graph: SkeletonGraph) -> dict[NodeKind, int]:
    return dict(Counter(node.kind for node in graph.nodes))


def test_line_has_two_odd_ends() -> None:
    graph = _graph([(5, 30), (50, 30)])
    assert _kinds(graph) == {NodeKind.END: 2}
    assert {node.position for node in graph.nodes} == {(5, 30), (50, 30)}
    assert graph.degrees == (1, 1)
    assert graph.odd_nodes == (0, 1)
    assert graph.edges[0].length == 45


def test_t_junction_has_one_node_of_degree_three() -> None:
    graph = _graph([(5, 30), (50, 30)], [(25, 30), (25, 55)])
    assert _kinds(graph) == {NodeKind.END: 3, NodeKind.JUNCTION: 1}
    assert sorted(graph.degrees) == [1, 1, 1, 3]
    assert len(graph.odd_nodes) == 4
    assert len(graph.edges) == 3
    assert len(graph.components) == 1
    (junction,) = (node for node in graph.nodes if node.kind is NodeKind.JUNCTION)
    np.testing.assert_allclose(junction.position, (25, 30), atol=1)


@pytest.mark.parametrize(
    "lines",
    [
        ([(5, 30), (55, 30)], [(30, 5), (30, 55)]),
        ([(5, 5), (55, 55)], [(5, 55), (55, 5)]),
        ([(5, 10), (55, 40)], [(5, 41), (55, 12)]),
    ],
)
def test_crossing_is_one_even_junction(lines: tuple[list[tuple[int, int]], ...]) -> None:
    graph = _graph(*lines)
    assert _kinds(graph) == {NodeKind.END: 4, NodeKind.JUNCTION: 1}
    assert max(graph.degrees) == 4
    assert len(graph.odd_nodes) == 4


def test_loop_has_no_odd_nodes() -> None:
    graph = _graph([(10, 10), (50, 10), (50, 40), (10, 40), (10, 10)])
    assert _kinds(graph) == {NodeKind.LOOP: 1}
    assert graph.degrees == (2,)
    assert graph.odd_nodes == ()
    (edge,) = graph.edges
    assert edge.start == edge.end
    np.testing.assert_array_equal(edge.points[0], edge.points[-1])
    assert edge.length == pytest.approx(140, abs=4)  # corners are cut slightly


def test_loop_with_tail_returns_to_its_junction() -> None:
    graph = _graph([(10, 10), (40, 10), (40, 40), (10, 40), (10, 10)], [(40, 25), (57, 25)])
    assert _kinds(graph) == {NodeKind.END: 1, NodeKind.JUNCTION: 1}
    assert sorted(graph.degrees) == [1, 3]
    assert sum(edge.start == edge.end for edge in graph.edges) == 1


def test_disconnected_segments_stay_separate() -> None:
    graph = _graph([(5, 10), (50, 10)], [(5, 14), (50, 14)], [(5, 40), (30, 40), (30, 55)])
    assert len(graph.components) == 3
    assert len(graph.odd_nodes) == 6
    nodes = [node for component in graph.components for node in component.nodes]
    edges = [edge for component in graph.components for edge in component.edges]
    assert sorted(nodes) == list(range(6))
    assert sorted(edges) == [0, 1, 2]


def test_multi_branch_tree() -> None:
    trunk = [(30, 55), (30, 5)]
    graph = _graph(trunk, [(30, 40), (10, 40)], [(30, 25), (50, 25)], [(30, 15), (10, 15)])
    assert _kinds(graph) == {NodeKind.END: 5, NodeKind.JUNCTION: 3}
    assert len(graph.edges) == 7
    assert len(graph.components) == 1
    assert len(graph.odd_nodes) == 8


def test_isolated_pixel_and_empty_mask() -> None:
    graph = _graph([(20, 20), (20, 20)])
    assert _kinds(graph) == {NodeKind.ISOLATED: 1}
    assert graph.degrees == (0,)
    assert len(graph.components) == 1
    empty = _graph()
    assert (empty.nodes, empty.edges, empty.components, empty.odd_nodes) == ((), (), (), ())


@pytest.mark.parametrize("seed", range(5))
def test_graph_of_complex_mask_is_consistent(seed: int) -> None:
    noise = np.random.default_rng(seed).integers(0, 256, (120, 150), dtype=np.uint8)
    skeleton = thin(cv2.Canny(cv2.GaussianBlur(noise, (0, 0), 1.2), 60, 150))
    graph = build_skeleton_graph(skeleton)

    assert sum(graph.degrees) == 2 * len(graph.edges)
    assert len(graph.odd_nodes) % 2 == 0
    for component in graph.components:
        assert sum(graph.degrees[node] % 2 for node in component.nodes) % 2 == 0
    assert len(graph.components) == cv2.connectedComponents(skeleton, connectivity=8)[0] - 1

    covered = np.zeros_like(skeleton)
    for edge in graph.edges:
        assert tuple(edge.points[0]) == graph.nodes[edge.start].position
        assert tuple(edge.points[-1]) == graph.nodes[edge.end].position
        assert np.abs(np.diff(edge.points, axis=0)).max() < 8  # only merged junctions jump
        x, y = edge.points.astype(int).T
        covered[y, x] = 255
    for node, degree in zip(graph.nodes, graph.degrees, strict=True):
        assert (node.kind is NodeKind.END) == (degree == 1)
    assert not (covered & ~skeleton).any()
    assert np.count_nonzero(covered) > 0.97 * np.count_nonzero(skeleton)


def test_summary_states_whether_one_route_exists() -> None:
    assert "exactly once" in summarize(_graph([(5, 30), (50, 30)]))[-1]
    separate = _graph([(5, 10), (50, 10)], [(5, 40), (50, 40)])
    assert "No single route" in summarize(separate)[-1]
    assert "no lines" in summarize(_graph())[-1]


def test_tool_saves_picture(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    image = Image.new("RGB", (80, 60), "white")
    image.paste("black", (20, 15, 60, 45))
    image.save(tmp_path / "a.png")
    output = tmp_path / "out"
    assert main([str(tmp_path / "a.png"), "--output", str(output)]) == 0
    assert "Components: 1" in capsys.readouterr().out
    assert (output / "graph.png").exists()
    assert main([str(tmp_path / "missing.png"), "--output", str(output)]) == 1
