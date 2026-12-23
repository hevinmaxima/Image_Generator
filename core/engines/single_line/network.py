"""The working graph of the route planner. Unlike a skeleton graph, it can contain connectors."""

from collections import Counter
from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

from core.engines.single_line.skeleton_graph import SkeletonGraph

type Points = NDArray[np.float64]

_TANGENT_POINTS = 6


@dataclass(frozen=True, eq=False)
class Link:
    """A line between two nodes: either part of the image or an added connector."""

    start: int
    end: int
    points: Points
    is_connector: bool = False

    @property
    def length(self) -> float:
        return float(np.hypot(*np.diff(self.points, axis=0).T).sum())

    def leaving_direction(self, side: int) -> Points:
        """Return the unit direction of travel when leaving the start (0) or the end (1)."""
        points = self.points if side == 0 else self.points[::-1]
        vector = points[min(_TANGENT_POINTS, len(points) - 1)] - points[0]
        length = np.hypot(*vector)
        if length == 0:  # a tiny loop
            vector, length = points[1] - points[0], np.hypot(*(points[1] - points[0]))
        return vector / max(length, 1e-9)


@dataclass(eq=False)
class Network:
    positions: list[Points]
    links: list[Link]

    def degrees(self) -> Counter[int]:
        degrees: Counter[int] = Counter()
        for link in self.links:
            degrees[link.start] += 1
            degrees[link.end] += 1
        return degrees

    def odd_nodes(self) -> set[int]:
        return {node for node, degree in self.degrees().items() if degree % 2}


@dataclass(frozen=True)
class Omission:
    """Image lines that were left out on purpose."""

    spurs: int
    spur_length: float
    components: int
    component_length: float

    @property
    def length(self) -> float:
        return self.spur_length + self.component_length


def simplify(
    graph: SkeletonGraph, min_component: float, min_spur: float
) -> tuple[Network, Omission]:
    """Copy the graph without short side branches and without components with little line."""
    kept = []
    spur_lengths = []
    for index, edge in enumerate(graph.edges):
        ends = sorted((graph.degrees[edge.start], graph.degrees[edge.end]))
        if ends[0] == 1 and ends[1] > 1 and edge.length < min_spur:
            spur_lengths.append(edge.length)
        else:
            kept.append(index)

    remaining = set(kept)
    links = []
    omitted_lengths = []
    for component in graph.components:
        edges = [graph.edges[index] for index in component.edges if index in remaining]
        length = sum(edge.length for edge in edges)
        if edges and length >= min_component:
            links += [Link(edge.start, edge.end, edge.points) for edge in edges]
        else:
            omitted_lengths.append(length)
    omission = Omission(
        len(spur_lengths), sum(spur_lengths), len(omitted_lengths), sum(omitted_lengths)
    )
    return Network([np.array(node.position) for node in graph.nodes], links), omission
