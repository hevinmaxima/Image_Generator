"""Write line art as a complete SVG document."""

import xml.etree.ElementTree as ET
from itertools import groupby

from core.exporters.single_line_validation import PRIMARY_LAYER
from core.exporters.svg_parser import find_continuity_errors
from core.exporters.svg_path import to_svg_path_data
from core.models.line_art import LineArtResult

_NAMESPACE = "http://www.w3.org/2000/svg"
_ROLE = "data-role"  # tells the claimed line of a single-line drawing from decoration


def to_svg_document(result: LineArtResult, transparent: bool = False) -> str:
    """Return the drawing with one group per layer, in source-pixel coordinates."""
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
        style = {
            "id": layer,
            "fill": "none",
            "stroke": "#000000",
            "stroke-linecap": "round",
            "stroke-linejoin": "round",
        }
        group = ET.SubElement(root, _tag("g"), style)
        for path in paths:
            width = f"{path.stroke_width:.3f}"
            ET.SubElement(group, _tag("path"), {"stroke-width": width, "d": to_svg_path_data(path)})
    ET.indent(root)
    return ET.tostring(root, encoding="unicode", xml_declaration=True) + "\n"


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
