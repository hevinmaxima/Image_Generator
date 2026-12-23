"""Draw and summarize the line graph used for single-line planning.

Run from the project root: uv run python -m tools.inspect_graph "C:/path/to/photo.jpg"
"""

import sys
import time
from collections import Counter
from pathlib import Path

import cv2
import numpy as np
from numpy.typing import NDArray
from PIL import Image, ImageDraw

from core.engines.single_line.skeleton_graph import (
    NodeKind,
    SkeletonGraph,
    build_skeleton_graph,
)
from core.image.loader import ImageLoadError
from core.image.normalization import normalize_image
from core.image.outlines import find_outlines
from core.image.thinning import thin
from core.models.contour_config import ContourConfig
from tools.command_line import read_arguments

_ZOOM = 2
_LEGEND_HEIGHT = 28
_NODE_COLORS = {
    NodeKind.END: (0, 150, 0),
    NodeKind.JUNCTION: (220, 0, 0),
    NodeKind.LOOP: (0, 0, 230),
    NodeKind.ISOLATED: (0, 0, 0),
}


def draw_graph(graph: SkeletonGraph, width: int, height: int) -> Image.Image:
    """Draw each component in its own color. Odd nodes are filled, and even ones are rings."""
    canvas = np.full((height * _ZOOM, width * _ZOOM, 3), 255, dtype=np.uint8)
    for number, component in enumerate(graph.components):
        for index in component.edges:
            pixels = _to_canvas(graph.edges[index].points)
            cv2.polylines(canvas, [pixels], False, _component_color(number), _ZOOM)
    for node, degree in zip(graph.nodes, graph.degrees, strict=True):
        center = _to_canvas(np.array([node.position]))[0].tolist()
        thickness = cv2.FILLED if degree % 2 else 1
        cv2.circle(canvas, center, 2 * _ZOOM, _NODE_COLORS[node.kind], thickness)

    sheet = Image.new("RGB", (width * _ZOOM, height * _ZOOM + _LEGEND_HEIGHT), "white")
    sheet.paste(Image.fromarray(canvas), (0, _LEGEND_HEIGHT))
    draw = ImageDraw.Draw(sheet)
    x = 8.0
    for kind, color in _NODE_COLORS.items():
        draw.text((x, 5), kind, fill=color, font_size=16)
        x += draw.textlength(f"{kind}   ", font_size=16)
    draw.text((x, 5), "filled = odd   line color = component", fill="black", font_size=16)
    return sheet


def summarize(graph: SkeletonGraph) -> list[str]:
    """Describe the graph, and what stands in the way of a single route."""
    kinds = Counter(node.kind for node in graph.nodes)
    lengths = sorted(
        (sum(graph.edges[index].length for index in part.edges) for part in graph.components),
        reverse=True,
    )
    share = 100 * lengths[0] / graph.total_length if graph.total_length else 0
    open_components = sum(
        any(graph.degrees[node] % 2 for node in part.nodes) for part in graph.components
    )
    return [
        "Nodes: " + ", ".join(f"{kinds[kind]} {kind}" for kind in NodeKind),
        f"Edges: {len(graph.edges)}, total length {graph.total_length:.0f} px",
        f"Components: {len(lengths)}; the longest holds {share:.0f} % of the length",
        f"Odd nodes: {len(graph.odd_nodes)}, in {open_components} components",
        _route_statement(graph),
    ]


def _route_statement(graph: SkeletonGraph) -> str:
    if not graph.edges:
        return "There are no lines to draw."
    if len(graph.components) == 1 and len(graph.odd_nodes) <= 2:
        return "One route can draw every line exactly once."
    return "No single route can draw these lines without added connections or repeated lines."


def _to_canvas(points: NDArray[np.float64]) -> NDArray[np.int32]:
    return np.rint((points + 0.5) * _ZOOM).astype(np.int32)


def _component_color(number: int) -> tuple[int, int, int]:
    # Steps of the golden angle keep neighboring numbers clearly different.
    hsv = np.uint8([[[number * 137.508 % 360 / 2, 200, 190]]])
    red, green, blue = cv2.cvtColor(hsv, cv2.COLOR_HSV2RGB)[0, 0].tolist()
    return red, green, blue


def main(arguments: list[str] | None = None) -> int:
    try:
        document, folder, working_size = read_arguments(__doc__, "graph", arguments)
    except ImageLoadError as error:
        print(error, file=sys.stderr)
        return 1
    image = normalize_image(document, working_size)
    edges = find_outlines(image, ContourConfig().detail).to_mask(image)
    start = time.perf_counter()
    skeleton = thin(edges)
    middle = time.perf_counter()
    graph = build_skeleton_graph(skeleton)
    components = graph.components
    end = time.perf_counter()

    print("\n".join(summarize(graph)))
    print(f"Thinning {1000 * (middle - start):.0f} ms, graph {1000 * (end - middle):.0f} ms")
    if components:
        folder.mkdir(parents=True, exist_ok=True)
        path: Path = folder / "graph.png"
        draw_graph(graph, image.width, image.height).save(path)
        print(f"Saved {path.resolve()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
