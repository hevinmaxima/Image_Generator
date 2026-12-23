"""Order the lines of a graph into one route that draws each of them exactly once."""

from collections import defaultdict
from collections.abc import Callable

from core.engines.single_line.network import Link
from core.geometry.disjoint_sets import DisjointSets

type _LinkEnd = int  # twice the link's index, plus 1 for its end


def order_links(links: list[Link]) -> list[tuple[int, bool]]:
    """Return link indices in drawing order, and whether each is drawn from end to start.

    At every node, arriving lines are first paired with the leaving line that continues them most
    directly. This can produce several separate rounds, which are then merged at shared nodes.

    Raises ValueError if the links are not connected or have more than two odd nodes.
    """
    if not links:
        return []
    ends_at: dict[int, list[_LinkEnd]] = defaultdict(list)
    direction = {}
    for index, link in enumerate(links):
        for side, node in enumerate((link.start, link.end)):
            ends_at[node].append(2 * index + side)
            direction[2 * index + side] = complex(*link.leaving_direction(side))
    if sum(len(ends) % 2 for ends in ends_at.values()) > 2:
        raise ValueError("More than two nodes have an odd number of lines")

    def bend(first: _LinkEnd, second: _LinkEnd) -> float:
        """Rate a passage from -1 (straight on) to 1 (straight back)."""
        return (direction[first] * direction[second].conjugate()).real

    partner: dict[_LinkEnd, _LinkEnd] = {}
    for ends in ends_at.values():
        pairs = sorted(
            (bend(a, b), a, b) for place, a in enumerate(ends) for b in ends[place + 1 :]
        )
        for _, a, b in pairs:
            if a not in partner and b not in partner:
                partner[a], partner[b] = b, a

    rounds = DisjointSets(len(links))
    for a, b in partner.items():
        rounds.join(a // 2, b // 2)
    for ends in ends_at.values():
        _merge_rounds(ends, partner, rounds, bend)

    loose = [end for ends in ends_at.values() for end in ends if end not in partner]
    current = min(loose) if loose else 0
    route = []
    for _ in links:
        route.append((current // 2, current % 2 == 1))
        following = partner.get(current ^ 1)
        if following is None:
            break
        current = following
    if len({index for index, _ in route}) != len(links):
        raise ValueError("The lines are not all connected")
    return route


def _merge_rounds(
    ends: list[_LinkEnd],
    partner: dict[_LinkEnd, _LinkEnd],
    rounds: DisjointSets,
    bend: Callable[[_LinkEnd, _LinkEnd], float],
) -> None:
    """Reconnect passages at one node until all of them belong to the same round."""
    while True:
        passages = [(end, partner.get(end)) for end in ends if end <= partner.get(end, end)]
        best = None
        for place, (a, b) in enumerate(passages):
            for c, d in passages[place + 1 :]:
                if rounds.find(a // 2) == rounds.find(c // 2):
                    continue
                for new in (((a, c), (b, d)), ((a, d), (b, c))):
                    # An open end has no partner; whichever end is left over becomes open.
                    rating = sum(bend(x, y) for x, y in new if x is not None and y is not None)
                    if best is None or rating < best[0]:
                        best = (rating, new)
        if best is None:
            return
        for x, y in best[1]:
            if x is None or y is None:
                partner.pop(y if x is None else x, None)
            else:
                partner[x], partner[y] = y, x
                rounds.join(x // 2, y // 2)
