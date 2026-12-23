"""Draw and summarize the planned single-line route.

The upper picture shows the route as it would look, and the lower one what it is made of.
Run from the project root: uv run python -m tools.inspect_route "C:/path/to/photo.jpg"
"""

import sys
import time

import cv2
import numpy as np
from numpy.typing import NDArray
from PIL import Image

from core.engines.single_line.route_planner import (
    RoutePlan,
    RoutePlanningError,
    SectionKind,
    plan_image_route,
)
from core.image.loader import ImageLoadError
from core.image.normalization import normalize_image
from core.models.single_line_config import SingleLineConfig
from tools.command_line import read_arguments

_ZOOM = 2
_SUBPIXEL_BITS = 4
_COLORS = {
    SectionKind.DRAWN: (150, 150, 150),
    SectionKind.RETRACED: (40, 110, 230),
    SectionKind.CONNECTOR: (220, 0, 0),
}


def draw_route(plan: RoutePlan, width: int, height: int) -> Image.Image:
    """Draw the plain route, and below it the sections by kind with the start marked green."""
    plain = np.full((height * _ZOOM, width * _ZOOM, 3), 255, dtype=np.uint8)
    explained = plain.copy()
    _draw_line(plain, plan.points, (0, 0, 0))
    for kind, color in _COLORS.items():
        for section in plan.sections:
            if section.kind is kind:
                _draw_line(explained, section.points, color)
    for point, color in ((plan.points[-1], (255, 140, 0)), (plan.points[0], (0, 160, 0))):
        center = np.rint((point + 0.5) * _ZOOM).astype(int).tolist()
        cv2.circle(explained, center, 5 * _ZOOM, color, cv2.FILLED)
    return Image.fromarray(np.vstack([plain, explained]))


def summarize(plan: RoutePlan) -> list[str]:
    drawn = plan.length(SectionKind.DRAWN)
    connectors = [section.length for section in plan.connectors]
    omission = plan.omission
    return [
        f"Separate pieces joined: {plan.joined_components}; odd nodes then: {plan.odd_nodes}",
        f"Image lines drawn: {drawn:.0f} px",
        f"Connections added: {len(connectors)}, {sum(connectors):.0f} px in total, "
        f"longest {max(connectors, default=0):.0f} px",
        f"Retraced: {plan.length(SectionKind.RETRACED):.0f} px",
        f"Left out: {omission.components} small pieces ({omission.component_length:.0f} px) and "
        f"{omission.spurs} short branches ({omission.spur_length:.0f} px)",
        *(f"Warning: {warning}" for warning in plan.warnings),
    ]


def _draw_line(
    canvas: NDArray[np.uint8], points: NDArray[np.float64], color: tuple[int, int, int]
) -> None:
    pixels = np.rint((points + 0.5) * _ZOOM * (1 << _SUBPIXEL_BITS)).astype(np.int32)
    cv2.polylines(canvas, [pixels], False, color, _ZOOM, cv2.LINE_AA, _SUBPIXEL_BITS)


def main(arguments: list[str] | None = None) -> int:
    try:
        document, folder, working_size = read_arguments(__doc__, "route", arguments)
        image = normalize_image(document, working_size)
        start = time.perf_counter()
        plan = plan_image_route(image, SingleLineConfig(working_size=working_size))
    except (ImageLoadError, RoutePlanningError) as error:
        print(error, file=sys.stderr)
        return 1
    print(f"Planned in {1000 * (time.perf_counter() - start):.0f} ms")
    print("\n".join(summarize(plan)))
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / "route.png"
    draw_route(plan, image.width, image.height).save(path)
    print(f"Saved {path.resolve()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
