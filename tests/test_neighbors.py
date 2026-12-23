"""Tests for the neighbor search and the connectors based on it."""

import numpy as np
import pytest

from core.engines.single_line.connectors import Anchors, ConnectorCosts, _cheapest_partners
from core.geometry import neighbors
from core.geometry.neighbors import pairs_within
from core.models.single_line_config import RouteCosts


@pytest.mark.parametrize("radius", [3, 20, 500])
@pytest.mark.parametrize("batch", [50, 4_000_000])
def test_all_near_pairs_are_found(
    radius: float, batch: int, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(neighbors, "_MAX_PAIRS", batch)
    points = np.random.default_rng(0).uniform(0, 100, (300, 2))
    queries = np.arange(0, 300, 3)
    found = {
        (int(a), int(b))
        for first, second, _ in pairs_within(points, queries, radius)
        for a, b in zip(first, second, strict=True)
    }
    distances = np.hypot(*(points[:, np.newaxis] - points).transpose(2, 0, 1))
    expected = {(a, b) for a in queries for b in range(300) if a != b and distances[a, b] <= radius}
    assert found == expected


@pytest.mark.parametrize("seed", range(5))
def test_each_component_gets_its_cheapest_connector(seed: int) -> None:
    random = np.random.default_rng(seed)
    count = 150
    centers = random.uniform(0, 200, (12, 2))
    labels = random.integers(0, 12, count)
    positions = (centers[labels] + random.normal(0, 6, (count, 2))).clip(0, 199)
    angles = random.uniform(0, 2 * np.pi, count)
    directions = np.column_stack([np.cos(angles), np.sin(angles)])
    anchors = Anchors(positions, directions, random.random(count) < 0.5)
    disruption = random.random((200, 200)).astype(np.float32)
    costs = ConnectorCosts(RouteCosts(), disruption)

    first, second = (axis.ravel() for axis in np.indices((count, count)))
    other = labels[first] != labels[second]
    rating = costs.rate(anchors, first[other], second[other])
    best = {name: rating[labels[first[other]] == name].min() for name in np.unique(labels)}
    largest = np.bincount(labels).argmax()

    chosen = _cheapest_partners(anchors, labels, costs)
    assert {labels[a] for a, _ in chosen} == set(best) - {largest}
    for a, b in chosen:
        cost = costs.rate(anchors, np.array([a]), np.array([b]))[0]
        assert cost == pytest.approx(best[labels[a]])
