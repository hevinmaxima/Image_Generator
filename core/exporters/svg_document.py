"""Write line art as a complete SVG document."""

import xml.etree.ElementTree as ET
from itertools import groupby

import cv2
import numpy as np

from core.exporters.single_line_validation import PRIMARY_LAYER
from core.exporters.svg_parser import find_continuity_errors
from core.exporters.svg_path import to_svg_path_data
from core.geometry.brush import make_brush_stroke, outline, uses_brush
from core.models.line_art import LineArtResult, PathData
from core.models.line_style import LineStyle

_NAMESPACE = "http://www.w3.org/2000/svg"
_OUTLINE_TOLERANCE = 0.015  # of the line width; more would cut off the fine tips of brush lines
_ROLE = "data-role"  # tells the claimed line of a single-line drawing from decoration


def to_svg_document(
    result: LineArtResult, transparent: bool = False, style: LineStyle | None = None
) -> str:
    """Return the drawing with one group per layer, in source-pixel coordinates.

    Even lines are written as strokes. SVG strokes cannot change their width, so brush lines are
    written as filled shapes.
    """
    style = style or LineStyle()
    is_brush = uses_brush(result, style)
    ET.register_namespace("", _NAMESPACE)
    root = ET.Element(
        _tag("svg"),
        {
            "width": str(result.width),
            "height": str(result.height),
            "viewBox": f"0 0 {result.width} {result.height}",
        },
    )
    ET.SubElement(root, _tag("desc")).text = f"LineArt Studio, {result.engine}"
    if not transparent:
        background = {"width": "100%", "height": "100%", "fill": "#ffffff", _ROLE: "decoration"}
        ET.SubElement(root, _tag("rect"), {"id": "background", **background})
    for layer, paths in groupby(result.paths, key=lambda path: path.layer):
        if is_brush:
            group = ET.SubElement(root, _tag("g"), {"id": layer, "fill": style.color})
            for path in paths:
                ET.SubElement(group, _tag("path"), {"d": _to_brush_data(path, style)})
            continue
        attributes = {
            "id": layer,
            "fill": "none",
            "stroke": style.color,
            "stroke-linecap": "round",
            "stroke-linejoin": "round",
        }
        group = ET.SubElement(root, _tag("g"), attributes)
        for path in paths:
            width = f"{path.stroke_width * style.thickness / 100:.3f}"
            ET.SubElement(group, _tag("path"), {"stroke-width": width, "d": to_svg_path_data(path)})
    ET.indent(root)
    return ET.tostring(root, encoding="unicode", xml_declaration=True) + "\n"


def _to_brush_data(path: PathData, style: LineStyle) -> str:
    stroke = make_brush_stroke(path, style, scale=2)
    tolerance = _OUTLINE_TOLERANCE * path.stroke_width * style.thickness / 100
    parts = []
    for ring in outline(stroke):
        points = cv2.approxPolyDP(ring.astype(np.float32), tolerance, closed=True)[:, 0]
        parts.append("M" + "L".join(f"{x:.2f},{y:.2f}" for x, y in points.tolist()) + "Z")
    return "".join(parts)


def find_single_line_document_errors(document: str) -> list[str]:
    """Explain why an SVG document does not contain exactly one continuous line."""
    try:
        root = ET.fromstring(document)
    except ET.ParseError as error:
        return [f"The SVG document is invalid: {error}"]
    drawn = [
        element
        for name in ("path", "line", "polyline", "polygon", "circle", "ellipse", "use")
        for element in root.iter(_tag(name))
    ]
    main = root.findall(f"{_tag('g')}[@id='{PRIMARY_LAYER}']/{_tag('path')}")
    if len(main) != 1:
        return [f"The document has {len(main)} main paths instead of one"]
    decoration = {
        id(element)
        for parent in root.iter()
        if parent.get(_ROLE) == "decoration"
        for element in parent.iter()
    }
    if any(element is not main[0] and id(element) not in decoration for element in drawn):
        return ["The document contains other lines that are not marked as decoration"]
    return find_continuity_errors(main[0].get("d", ""))


def _tag(name: str) -> str:
    return f"{{{_NAMESPACE}}}{name}"
