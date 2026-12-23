"""Choose which lines to repeat or add so that one route becomes possible.

A connected graph can be drawn in one go exactly when at most two nodes have an odd number of
line ends. Choosing extra lines that make all other nodes even is known as finding a T-join. This
module starts from a spanning tree, which always contains one, and improves it step by step. The
result is not guaranteed to be the best possible.
"""

from collections import defaultdict
from collections.abc import Sequence

from core.geometry.disjoint_sets import DisjointSets

type Option = tuple[int, int, float]  # two nodes and the cost of an extra line between them

_MAX_PASSES = 20


def choose_extra_lines(node_count: int, options: Sequence[Option], odd: set[int]) -> set[int]:
    """Return the indices of the options that leave zero or two odd nodes.

    The options must connect all odd nodes with each other.
    """
    if not odd:
        return set()
    parents, order = _spanning_tree(node_count, options, min(odd))
    chosen = _tree_join(parents, order, odd)
    _improve(chosen, options, parents, order)
    _drop_cycles(chosen, options)
    # A route may start and end at different nodes, so the most expensive repair is not needed.
    return chosen - _most_expensive_path(chosen, options)


def _spanning_tree(
    node_count: int, options: Sequence[Option], root: int
) -> tuple[dict[int, tuple[int, int]], list[int]]:
    """Return each node's parent and the option leading there, and nodes from the root down."""
    groups = DisjointSets(node_count)
    neighbors: dict[int, list[tuple[int, int]]] = defaultdict(list)
    for index in sorted(range(len(options)), key=lambda item: (options[item][2], item)):
        a, b, _ = options[index]
        if groups.find(a) != groups.find(b):
            groups.join(a, b)
            neighbors[a].append((b, index))
            neighbors[b].append((a, index))
    parents: dict[int, tuple[int, int]] = {root: (root, -1)}
    order = [root]
    for node in order:  # grows while iterating
        for other, index in neighbors[node]:
            if other not in parents:
                parents[other] = (node, index)
                order.append(other)
    return parents, order


def _tree_join(parents: dict[int, tuple[int, int]], order: list[int], odd: set[int]) -> set[int]:
    if not odd <= parents.keys():
        raise ValueError("The options do not connect all odd nodes")
    is_odd = {node: node in odd for node in order}
    chosen = set()
    for node in reversed(order[1:]):
        if is_odd[node]:
            parent, index = parents[node]
            chosen.add(index)
            is_odd[parent] = not is_odd[parent]
    return chosen


def _improve(
    chosen: set[int],
    options: Sequence[Option],
    parents: dict[int, tuple[int, int]],
    order: list[int],
) -> None:
    """Swap lines along cycles while that saves cost. This never changes which nodes are odd."""
    depth = {order[0]: 0}
    for node in order[1:]:
        depth[node] = depth[parents[node][0]] + 1
    tree = {index for _, index in parents.values()}
    cycles = []
    for index, (a, b, _) in enumerate(options):
        if index in tree or a == b or a not in depth:
            continue
        cycle = [index]
        while a != b:
            if depth[a] < depth[b]:
                a, b = b, a
            a, step = parents[a]
            cycle.append(step)
        cycles.append(cycle)
    for _ in range(_MAX_PASSES):
        improved = False
        for cycle in cycles:
            change = sum(
                -options[index][2] if index in chosen else options[index][2] for index in cycle
            )
            if change < -1e-9:
                chosen.symmetric_difference_update(cycle)
                improved = True
        if not improved:
            break


def _drop_cycles(chosen: set[int], options: Sequence[Option]) -> None:
    """Remove closed rings, which only add cost."""
    neighbors: dict[int, dict[int, int]] = defaultdict(dict)  # node -> option -> other node
    for index in sorted(chosen):
        a, b, _ = options[index]
        ring = [] if a == b else _path(neighbors, a, b)
        if ring is None:
            neighbors[a][index] = b
            neighbors[b][index] = a
            continue
        chosen.discard(index)
        for step in ring:
            chosen.discard(step)
            for node in options[step][:2]:
                neighbors[node].pop(step, None)


def _path(neighbors: dict[int, dict[int, int]], start: int, end: int) -> list[int] | None:
    came_from: dict[int, tuple[int, int]] = {start: (start, -1)}
    queue = [start]
    for node in queue:  # grows while iterating
        if node == end:
            path = []
            while node != start:
                node, index = came_from[node]
                path.append(index)
            return path
        for index, other in neighbors[node].items():
            if other not in came_from:
                came_from[other] = (node, index)
                queue.append(other)
    return None


def _most_expensive_path(chosen: set[int], options: Sequence[Option]) -> set[int]:
    """Return the path with the highest total cost. The chosen options must not form rings."""
    neighbors: dict[int, list[tuple[int, int]]] = defaultdict(list)
    for index in sorted(chosen):
        a, b, _ = options[index]
        neighbors[a].append((b, index))
        neighbors[b].append((a, index))

    def farthest(start: int) -> tuple[int, float, dict[int, tuple[int, int]]]:
        distance = {start: 0.0}
        came_from: dict[int, tuple[int, int]] = {}
        queue = [start]
        for node in queue:  # grows while iterating
            for other, index in neighbors[node]:
                if other not in distance:
                    distance[other] = distance[node] + options[index][2]
                    came_from[other] = (node, index)
                    queue.append(other)
        end = max(queue, key=lambda node: distance[node])
        seen.update(queue)
        return end, distance[end], came_from

    seen: set[int] = set()
    best: tuple[float, set[int]] = (-1.0, set())
    for node in sorted(neighbors):
        if node in seen:
            continue
        # In a tree, the node farthest from anywhere is one end of the longest path.
        first, _, _ = farthest(node)
        last, cost, came_from = farthest(first)
        if cost > best[0]:
            path = set()
            while last != first:
                last, index = came_from[last]
                path.add(index)
            best = (cost, path)
    return best[1]
