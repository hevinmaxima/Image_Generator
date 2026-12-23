"""Straight connections between lines, and the cost of making them visible."""

from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

from core.engines.single_line.network import Link, Network, Points
from core.geometry.disjoint_sets import DisjointSets
from core.models.single_line_config import RouteCosts

_SAMPLE_STEP = 8  # connectors can attach at every eighth pixel of a line
_CANDIDATES = 8  # nearest partners examined per point
_CHUNK = 512
_DISRUPTION_SAMPLES = 12
_JUNCTION_MISALIGNMENT = 0.25


@dataclass(frozen=True, eq=False)
class Anchors:
    """Places where connectors can attach.

    Directions of line ends point away from the line, so that a connector continuing the line is
    aligned. Directions elsewhere run along the line, and either way counts as aligned.
    """

    positions: Points
    directions: Points  # zero where lines meet
    is_end: NDArray[np.bool_]

    def misalignment(self, indices: NDArray[np.int64], headings: Points) -> Points:
        """Rate how sharply a connector turns, from 0 (straight on) to 1 (straight back)."""
        cosines = (self.directions[indices] * headings).sum(axis=1)
        cosines = np.where(self.is_end[indices], cosines, np.abs(cosines))
        has_direction = self.directions[indices].any(axis=1)
        return np.where(has_direction, (1 - cosines) / 2, _JUNCTION_MISALIGNMENT)


class ConnectorCosts:
    """Rates connectors by length, direction, attachment, and what they cross in the image."""

    def __init__(self, costs: RouteCosts, disruption: NDArray[np.float32]) -> None:
        """`disruption` tells for every pixel from 0 to 1 how much a new line stands out."""
        self._costs = costs
        self._disruption = disruption

    def rate(self, anchors: Anchors, first: NDArray[np.int64], second: NDArray[np.int64]) -> Points:
        start, end = anchors.positions[first], anchors.positions[second]
        offsets = end - start
        lengths = np.hypot(*offsets.T)
        headings = offsets / np.maximum(lengths, 1e-9)[:, np.newaxis]
        misalignment = anchors.misalignment(first, headings)
        misalignment = misalignment + anchors.misalignment(second, -headings)
        per_pixel = (
            1
            + self._costs.disruption * self._mean_disruption(start, offsets)
            + self._costs.misalignment * misalignment
        )
        branches = 2 - anchors.is_end[first].astype(int) - anchors.is_end[second].astype(int)
        return lengths * per_pixel + self._costs.branch * branches

    def _mean_disruption(self, start: Points, offsets: Points) -> Points:
        steps = np.linspace(0, 1, _DISRUPTION_SAMPLES)[:, np.newaxis, np.newaxis]
        x, y = np.rint(start + steps * offsets).astype(np.int64).transpose(2, 0, 1)
        height, width = self._disruption.shape
        return self._disruption[y.clip(0, height - 1), x.clip(0, width - 1)].mean(axis=0)


def node_anchors(network: Network, nodes: list[int]) -> Anchors:
    """Return anchors at the given nodes."""
    degrees = network.degrees()
    directions = np.zeros((len(nodes), 2))
    row_of = {node: row for row, node in enumerate(nodes)}
    for link in network.links:
        for side, node in enumerate((link.start, link.end)):
            if node in row_of and degrees[node] == 1:
                directions[row_of[node]] = -link.leaving_direction(side)
    is_end = np.array([degrees[node] == 1 for node in nodes], dtype=bool)
    positions = np.array([network.positions[node] for node in nodes]).reshape(-1, 2)
    return Anchors(positions, directions, is_end)


def connect_components(network: Network, costs: ConnectorCosts) -> Network:
    """Join all components with the cheapest connectors found, one per joined pair.

    In every round each component is joined with its cheapest partner (Boruvka's algorithm).
    Connectors may attach in the middle of a line, which is then split there.
    """
    nodes = sorted(network.degrees())
    ends = node_anchors(network, nodes)
    places: list[tuple[int, int]] = [(-1, node) for node in nodes]  # link and point, or node
    positions, directions = [ends.positions], [ends.directions]
    for index, link in enumerate(network.links):
        middle = np.arange(_SAMPLE_STEP, len(link.points) - _SAMPLE_STEP, _SAMPLE_STEP)
        if len(middle):
            tangents = link.points[middle + 3] - link.points[middle - 3]
            places += [(index, int(point)) for point in middle]
            positions.append(link.points[middle])
            directions.append(tangents / np.maximum(np.hypot(*tangents.T), 1e-9)[:, np.newaxis])
    count = len(places)
    is_end = np.zeros(count, dtype=bool)
    is_end[: len(nodes)] = ends.is_end
    anchors = Anchors(np.vstack(positions), np.vstack(directions), is_end)

    groups = DisjointSets(len(network.positions))
    for link in network.links:
        groups.join(link.start, link.end)
    owners = [place if link < 0 else network.links[link].start for link, place in places]
    pairs: list[tuple[int, int]] = []
    while True:
        labels = np.array([groups.find(owner) for owner in owners])
        if len(np.unique(labels)) < 2:
            break
        for first, second in _cheapest_partners(anchors, labels, costs):
            a, b = groups.find(owners[first]), groups.find(owners[second])
            if a != b:
                groups.join(a, b)
                pairs.append((first, second))
    return _insert_connectors(network, anchors, places, pairs)


def _cheapest_partners(
    anchors: Anchors, labels: NDArray[np.int64], costs: ConnectorCosts
) -> list[tuple[int, int]]:
    """Return the cheapest connector to another component for each component, cheapest first."""
    first, second = _nearest_pairs(anchors.positions, labels)
    rating = costs.rate(anchors, first, second)
    order = np.argsort(rating, kind="stable")
    _, best = np.unique(labels[first[order]], return_index=True)
    return [(int(first[i]), int(second[i])) for i in order[np.sort(best)]]


def _nearest_pairs(
    positions: Points, labels: NDArray[np.int64] | None
) -> tuple[NDArray[np.int64], NDArray[np.int64]]:
    """Pair every position with its nearest others, or with those carrying another label."""
    firsts, seconds = [], []
    points = positions.astype(np.float32)
    count = min(_CANDIDATES, len(points) - 1)
    for begin in range(0, len(points), _CHUNK):
        rows = np.arange(begin, min(begin + _CHUNK, len(points)))
        offsets = points[rows, np.newaxis] - points
        distances = (offsets**2).sum(axis=2)
        if labels is None:
            distances[np.arange(len(rows)), rows] = np.inf
        else:
            distances[labels[rows, np.newaxis] == labels] = np.inf
        nearest = np.argpartition(distances, count - 1, axis=1)[:, :count]
        usable = np.isfinite(np.take_along_axis(distances, nearest, axis=1))
        firsts.append(np.repeat(rows, count)[usable.ravel()])
        seconds.append(nearest.ravel()[usable.ravel()])
    return np.concatenate(firsts), np.concatenate(seconds)


def propose_bridges(
    network: Network, nodes: list[int], costs: ConnectorCosts
) -> list[tuple[int, int, float]]:
    """Suggest connectors between nearby nodes, as two nodes and a cost."""
    if len(nodes) < 2:
        return []
    anchors = node_anchors(network, nodes)
    first, second = _nearest_pairs(anchors.positions, None)
    swap = first > second
    first[swap], second[swap] = second[swap], first[swap]
    pairs = np.unique(np.column_stack([first, second]), axis=0)
    rating = costs.rate(anchors, pairs[:, 0], pairs[:, 1])
    return [
        (nodes[a], nodes[b], float(cost))
        for (a, b), cost in zip(pairs.tolist(), rating, strict=True)
    ]


def make_connector(network: Network, start: int, end: int) -> Link:
    points = np.array([network.positions[start], network.positions[end]])
    return Link(start, end, points, is_connector=True)


def _insert_connectors(
    network: Network, anchors: Anchors, places: list[tuple[int, int]], pairs: list[tuple[int, int]]
) -> Network:
    """Add the connectors, splitting lines where connectors attach in the middle."""
    positions = list(network.positions)
    node_of: dict[int, int] = {}
    cuts: dict[int, list[tuple[int, int]]] = {}
    for anchor in sorted({anchor for pair in pairs for anchor in pair}):
        link, place = places[anchor]
        if link < 0:
            node_of[anchor] = place
        else:
            node_of[anchor] = len(positions)
            cuts.setdefault(link, []).append((place, len(positions)))
            positions.append(anchors.positions[anchor])

    links = []
    for index, link in enumerate(network.links):
        begin, start = 0, link.start
        for place, node in sorted(cuts.get(index, [])):
            links.append(Link(start, node, link.points[begin : place + 1]))
            begin, start = place, node
        links.append(Link(start, link.end, link.points[begin:]))
    result = Network(positions, links)
    result.links += [make_connector(result, node_of[a], node_of[b]) for a, b in pairs]
    return result
