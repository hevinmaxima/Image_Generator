"""Straight connections between lines, and the cost of making them visible."""

from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

from core.engines.single_line.network import Link, Network, Points
from core.geometry.disjoint_sets import DisjointSets
from core.geometry.neighbors import Indices, pairs_within
from core.models.single_line_config import RouteCosts
from core.timing import stage

_SAMPLE_STEP = 8  # connectors can attach at every eighth pixel of a line
_FIRST_RADIUS = 32.0  # pixels; doubled until the cheapest connector is certain
_NEAREST = 32  # connectors per component that are rated first
_BRIDGE_REACH = 48.0  # retracing is practically always cheaper than a longer bridge
_BRIDGES_PER_NODE = 8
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


@stage("Connect pieces")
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
    anchors: Anchors, labels: Indices, costs: ConnectorCosts
) -> list[tuple[int, int]]:
    """Return the cheapest connector for each component but the largest, cheapest first.

    The largest component needs no search of its own, because the others will find it.
    """
    names, labels, sizes = np.unique(labels, return_inverse=True, return_counts=True)
    is_open = np.ones(len(names), dtype=bool)
    is_open[sizes.argmax()] = False
    best_cost = np.full(len(names), np.inf)
    best_pair = np.zeros((len(names), 2), dtype=np.int64)
    radius = _FIRST_RADIUS
    reach = float(np.hypot(*np.ptp(anchors.positions, axis=0))) + 1
    while is_open.any():
        queries = np.flatnonzero(is_open[labels])
        for first, second, distance in pairs_within(anchors.positions, queries, radius):
            other = labels[first] != labels[second]
            first, second, distance = first[other], second[other], distance[other]
            order = np.lexsort((distance, labels[first]))
            first, second, distance = first[order], second[order], distance[order]
            groups = labels[first]
            is_near = np.arange(len(groups)) - np.searchsorted(groups, groups) < _NEAREST
            # A connector costs at least its length. The nearest ones therefore give a limit
            # beyond which others need no rating.
            for selected in (is_near, ~is_near):
                rows = np.flatnonzero(selected & (distance < best_cost[groups]))
                rating = costs.rate(anchors, first[rows], second[rows])
                rows, rating = _sort(rows, rating)
                found, position = np.unique(groups[rows], return_index=True)
                better = rating[position] < best_cost[found]
                found, position = found[better], position[better]
                best_cost[found] = rating[position]
                best_pair[found] = np.column_stack([first, second])[rows[position]]
        is_open &= best_cost > radius
        if radius > reach:
            break
        radius *= 2
    found = np.flatnonzero(np.isfinite(best_cost))
    found = found[np.argsort(best_cost[found], kind="stable")]
    return [(int(a), int(b)) for a, b in best_pair[found]]


def _sort(rows: Indices, rating: Points) -> tuple[Indices, Points]:
    order = np.argsort(rating, kind="stable")
    return rows[order], rating[order]


def propose_bridges(
    network: Network, nodes: list[int], costs: ConnectorCosts
) -> list[tuple[int, int, float]]:
    """Suggest connectors between nearby nodes, as two nodes and a cost."""
    if len(nodes) < 2:
        return []
    anchors = node_anchors(network, nodes)
    found = []
    everything = np.arange(len(nodes))
    for first, second, distance in pairs_within(anchors.positions, everything, _BRIDGE_REACH):
        order = np.lexsort((distance, first))
        first, second = first[order], second[order]
        is_near = np.arange(len(first)) - np.searchsorted(first, first) < _BRIDGES_PER_NODE
        found.append(np.sort(np.column_stack([first, second])[is_near], axis=1))
    pairs = np.unique(np.vstack(found), axis=0)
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
