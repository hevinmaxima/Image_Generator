"""The graph of thin lines from which a single continuous route will be planned.

Nodes are the places where lines end or meet. Edges are the lines between them. The graph only
describes lines that exist in the image: separate components stay separate.
"""

from dataclasses import dataclass
from enum import StrEnum
from functools import cached_property

import numpy as np
from numpy.typing import NDArray

from core.image.pixel_chains import pixel_neighbors, split_at_junctions
from core.models.line_art import Point


class NodeKind(StrEnum):
    END = "end"  # one line ends here
    JUNCTION = "junction"  # three or more lines meet, or a line returns to its own side
    LOOP = "loop"  # an arbitrary point on a closed line without ends or junctions
    ISOLATED = "isolated"  # a single pixel without any line


@dataclass(frozen=True)
class GraphNode:
    position: Point  # x, y in pixels
    kind: NodeKind


@dataclass(frozen=True, eq=False)
class GraphEdge:
    """A line between two nodes, which may be the same node.

    `points` are x, y pixel positions, starting and ending exactly at the nodes' positions.
    """

    start: int  # node index
    end: int
    points: NDArray[np.float64]

    @property
    def length(self) -> float:
        return float(np.hypot(*np.diff(self.points, axis=0).T).sum())


@dataclass(frozen=True)
class Component:
    """Nodes and edges, by index, that are connected with each other."""

    nodes: tuple[int, ...]
    edges: tuple[int, ...]


@dataclass(frozen=True, eq=False)
class SkeletonGraph:
    nodes: tuple[GraphNode, ...]
    edges: tuple[GraphEdge, ...]

    @cached_property
    def degrees(self) -> tuple[int, ...]:
        """How many line ends meet at each node. An edge back to its own node counts twice."""
        degrees = [0] * len(self.nodes)
        for edge in self.edges:
            degrees[edge.start] += 1
            degrees[edge.end] += 1
        return tuple(degrees)

    @cached_property
    def odd_nodes(self) -> tuple[int, ...]:
        """Nodes where a route that draws every edge once has to start or stop.

        One uninterrupted route without repeats exists only if the graph has a single component
        and at most two odd nodes.
        """
        return tuple(node for node, degree in enumerate(self.degrees) if degree % 2)

    @cached_property
    def components(self) -> tuple[Component, ...]:
        """All components, by decreasing number of edges and then by first node."""
        groups = _DisjointSets(len(self.nodes))
        for edge in self.edges:
            groups.join(edge.start, edge.end)
        nodes: dict[int, list[int]] = {}
        edges: dict[int, list[int]] = {}
        for node in range(len(self.nodes)):
            nodes.setdefault(groups.find(node), []).append(node)
        for index, edge in enumerate(self.edges):
            edges.setdefault(groups.find(edge.start), []).append(index)
        components = [
            Component(tuple(members), tuple(edges.get(root, ()))) for root, members in nodes.items()
        ]
        return tuple(sorted(components, key=lambda item: (-len(item.edges), item.nodes[0])))

    @property
    def total_length(self) -> float:
        return sum(edge.length for edge in self.edges)


def build_skeleton_graph(skeleton: NDArray[np.uint8]) -> SkeletonGraph:
    """Convert a mask of one-pixel-wide lines (see `core.image.thinning`) to a graph.

    Junction pixels that touch each other become one node. Without this, a plain crossing would
    often count as two T-junctions.
    """
    stride = skeleton.shape[1] + 2
    neighbors = pixel_neighbors(np.pad(skeleton, 1), stride)
    chains, loops = split_at_junctions(neighbors)

    special = [pixel for pixel, adjacent in neighbors.items() if len(adjacent) != 2]
    index_of = {pixel: index for index, pixel in enumerate(special)}
    clusters = _DisjointSets(len(special))
    lines = []
    for chain in chains:
        first, last = chain[0], chain[-1]
        if len(chain) == 2 and min(len(neighbors[first]), len(neighbors[last])) > 2:
            clusters.join(index_of[first], index_of[last])
        else:
            lines.append(chain)

    members: dict[int, list[int]] = {}
    for index, pixel in enumerate(special):
        members.setdefault(clusters.find(index), []).append(pixel)
    nodes: list[GraphNode] = []
    node_of: dict[int, int] = {}
    for pixels in members.values():
        points = _to_points(pixels, stride)
        center = points[np.hypot(*(points - points.mean(axis=0)).T).argmin()]
        node_of.update(dict.fromkeys(pixels, len(nodes)))
        nodes.append(GraphNode(_point(center), _kind(len(neighbors[pixels[0]]))))

    edges = []
    for chain in lines:
        start, end = node_of[chain[0]], node_of[chain[-1]]
        points = _to_points(chain, stride)
        points = _extend(nodes[start].position, points, nodes[end].position)
        edges.append(GraphEdge(start, end, points))
    for loop in loops:
        points = _to_points([*loop, loop[0]], stride)
        edges.append(GraphEdge(len(nodes), len(nodes), points))
        nodes.append(GraphNode(_point(points[0]), NodeKind.LOOP))
    return SkeletonGraph(tuple(nodes), tuple(edges))


def _kind(neighbor_count: int) -> NodeKind:
    if neighbor_count == 0:
        return NodeKind.ISOLATED
    return NodeKind.END if neighbor_count == 1 else NodeKind.JUNCTION


def _extend(start: Point, points: NDArray[np.float64], end: Point) -> NDArray[np.float64]:
    """Add the node positions where a merged junction's center is not already the first point."""
    parts = [points]
    if _point(points[0]) != start:
        parts.insert(0, np.array([start]))
    if _point(points[-1]) != end:
        parts.append(np.array([end]))
    return np.vstack(parts)


def _to_points(pixels: list[int], stride: int) -> NDArray[np.float64]:
    y, x = np.divmod(np.array(pixels), stride)
    return np.column_stack([x, y]).astype(np.float64) - 1


def _point(row: NDArray[np.float64]) -> Point:
    return float(row[0]), float(row[1])


class _DisjointSets:
    """Groups of numbers that can be joined (union-find)."""

    def __init__(self, count: int) -> None:
        self._parents = list(range(count))

    def find(self, item: int) -> int:
        while self._parents[item] != item:
            self._parents[item] = self._parents[self._parents[item]]
            item = self._parents[item]
        return item

    def join(self, first: int, second: int) -> None:
        first, second = sorted((self.find(first), self.find(second)))
        self._parents[second] = first
