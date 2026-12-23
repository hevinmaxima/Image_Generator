"""Plan one uninterrupted route through the lines of an image.

1. Leave out short side branches and small separate pieces, and report them.
2. Join the remaining pieces with connectors: new, visible lines.
3. Repeat lines or bridge gaps until one route is possible.
4. Order everything into a single trajectory.
"""

from dataclasses import dataclass, replace
from enum import StrEnum

import numpy as np
from numpy.typing import NDArray

from core.engines.assembly import GenerationError
from core.engines.single_line.connectors import (
    ConnectorCosts,
    connect_components,
    make_connector,
    propose_bridges,
)
from core.engines.single_line.network import Network, Omission, Points, simplify
from core.engines.single_line.parity import choose_extra_lines
from core.engines.single_line.skeleton_graph import SkeletonGraph, build_skeleton_graph
from core.engines.single_line.trail import order_links
from core.image.importance import measure_importance
from core.image.operations import to_grayscale
from core.image.outlines import find_outlines
from core.image.thinning import thin
from core.image.tone import measure_edge_strength
from core.models.normalized_image import NormalizedImage
from core.models.single_line_config import RouteCosts, SingleLineConfig
from core.timing import stage

_MAX_CONNECTOR_SHARE = 0.15
_MAX_CONNECTOR_REACH = 0.1  # of the image's longest side
_MAX_RETRACED_SHARE = 0.5
_MAX_OMITTED_SHARE = 0.25


class RoutePlanningError(GenerationError):
    """No route could be planned."""


class SectionKind(StrEnum):
    DRAWN = "drawn"  # a line of the image, drawn for the first time
    RETRACED = "retraced"  # drawn again over the same points
    CONNECTOR = "connector"  # a line that is not in the image


@dataclass(frozen=True, eq=False)
class RouteSection:
    kind: SectionKind
    points: Points  # in drawing order
    line: int  # retraced sections have the same number as the section they repeat
    is_reversed: bool  # relative to the first direction in which the line was recorded

    @property
    def length(self) -> float:
        return float(np.hypot(*np.diff(self.points, axis=0).T).sum())


@dataclass(frozen=True, eq=False)
class RoutePlan:
    """One trajectory. Every section starts exactly where the one before it ends."""

    sections: tuple[RouteSection, ...]
    joined_components: int  # separate pieces that connectors had to join
    odd_nodes: int  # after joining, and before lines were repeated or gaps bridged
    omission: Omission
    warnings: tuple[str, ...]
    suppressed_length: float = 0.0  # lines left out before planning, as texture or background

    @property
    def points(self) -> Points:
        """All positions in drawing order, without repeating those shared by sections."""
        first = self.sections[0].points[:1]
        return np.vstack([first, *(section.points[1:] for section in self.sections)])

    @property
    def is_closed(self) -> bool:
        return np.array_equal(self.sections[0].points[0], self.sections[-1].points[-1])

    @property
    def connectors(self) -> tuple[RouteSection, ...]:
        return tuple(item for item in self.sections if item.kind is SectionKind.CONNECTOR)

    def length(self, kind: SectionKind) -> float:
        return sum(section.length for section in self.sections if section.kind is kind)


def plan_image_route(image: NormalizedImage, config: SingleLineConfig) -> RoutePlan:
    """Plan a route along the image's outlines, in working-resolution pixels."""
    outlines = find_outlines(image, config.detail, config.emphasis)
    graph = build_skeleton_graph(thin(outlines.to_mask(image)))
    size = max(image.width, image.height)
    # A connector stands out less where it follows an edge too faint to be drawn itself.
    disruption = 1 - measure_edge_strength(to_grayscale(image), smoothing=2)
    if config.emphasis.subject_focus:
        focus = config.emphasis.subject_focus / 100
        disruption *= 1 + 3 * focus * measure_importance(image, config.emphasis.subject_area)
    plan = plan_route(
        graph,
        disruption,
        min_component=size * config.min_component_percent / 100,
        min_spur=size * config.min_spur_percent / 100,
        costs=config.costs,
    )
    return replace(plan, suppressed_length=outlines.omitted_length)


def plan_route(
    graph: SkeletonGraph,
    disruption: NDArray[np.float32],
    min_component: float = 0.0,
    min_spur: float = 0.0,
    costs: RouteCosts | None = None,
) -> RoutePlan:
    """Plan a route through the graph.

    `disruption` covers the image and tells where a new line would stand out: 0 where it would
    not, and about 1 on plain areas. Higher values keep connectors away from important areas.
    The same input always gives the same route.
    """
    costs = costs or RouteCosts()
    if not graph.edges:
        raise RoutePlanningError("No lines were found. Try more detail.")
    network, omission = simplify(graph, min_component, min_spur)
    if not network.links:
        raise RoutePlanningError(
            "All lines are shorter than the minimum. Try more detail or a smaller minimum."
        )
    connector_costs = ConnectorCosts(costs, disruption)
    connected = connect_components(network, connector_costs)
    joined = sum(link.is_connector for link in connected.links)
    odd = connected.odd_nodes()
    copies = _make_drawable(connected, odd, connector_costs, costs.retrace)
    sections = _to_sections(connected, copies)
    return RoutePlan(
        sections=sections,
        joined_components=joined + 1,
        odd_nodes=len(odd),
        omission=omission,
        warnings=tuple(_find_warnings(sections, omission, max(disruption.shape))),
    )


@stage("Repeat or bridge lines")
def _make_drawable(
    network: Network, odd: set[int], costs: ConnectorCosts, retrace_cost: float
) -> set[int]:
    """Append repeated lines and bridges to the network. Return the indices of the repeats."""
    bridges = propose_bridges(network, sorted(odd), costs)
    original_count = len(network.links)
    options = [(link.start, link.end, link.length * retrace_cost) for link in network.links]
    options += bridges
    copies = set()
    for index in sorted(choose_extra_lines(len(network.positions), options, odd)):
        if index < original_count:
            copies.add(len(network.links))
            network.links.append(network.links[index])
        else:
            network.links.append(make_connector(network, *options[index][:2]))
    return copies


@stage("Order route")
def _to_sections(network: Network, copies: set[int]) -> tuple[RouteSection, ...]:
    sections = []
    drawn: dict[int, int] = {}  # line numbers by link; copies share the link of their original
    for index, is_reversed in order_links(network.links):
        link = network.links[index]
        if id(link) in drawn:
            kind = SectionKind.RETRACED
        else:
            kind = SectionKind.CONNECTOR if link.is_connector else SectionKind.DRAWN
        line = drawn.setdefault(id(link), len(drawn))
        points = link.points[::-1] if is_reversed else link.points
        sections.append(RouteSection(kind, points, line, is_reversed))
    retraced = sum(section.kind is SectionKind.RETRACED for section in sections)
    is_continuous = all(
        np.array_equal(before.points[-1], after.points[0])
        for before, after in zip(sections[:-1], sections[1:], strict=True)
    )
    if not is_continuous or retraced != len(copies):
        raise RoutePlanningError("The planned route is not continuous.")
    return tuple(sections)


def _find_warnings(
    sections: tuple[RouteSection, ...], omission: Omission, image_size: int
) -> list[str]:
    lengths = dict.fromkeys(SectionKind, 0.0)
    longest = 0.0
    for section in sections:
        lengths[section.kind] += section.length
        if section.kind is SectionKind.CONNECTOR:
            longest = max(longest, section.length)
    drawn = lengths[SectionKind.DRAWN]
    connector_share = lengths[SectionKind.CONNECTOR] / (drawn + lengths[SectionKind.CONNECTOR])
    omitted_share = omission.length / (drawn + omission.length)
    warnings = []
    if connector_share > _MAX_CONNECTOR_SHARE:
        warnings.append(f"{connector_share:.0%} of the visible line is not in the image.")
    if longest > _MAX_CONNECTOR_REACH * image_size:
        warnings.append(
            f"The longest added connection spans {longest / image_size:.0%} of the image size."
        )
    if lengths[SectionKind.RETRACED] > _MAX_RETRACED_SHARE * drawn:
        warnings.append(f"{lengths[SectionKind.RETRACED] / drawn:.0%} of the lines are retraced.")
    if omitted_share > _MAX_OMITTED_SHARE:
        warnings.append(f"{omitted_share:.0%} of the detected lines were left out as too short.")
    return warnings
