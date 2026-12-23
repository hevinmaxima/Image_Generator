"""SVG path syntax."""

from core.models.line_art import CubicSegment, PathData, Point


def to_svg_path_data(path: PathData) -> str:
    """Return the value of an SVG `d` attribute: one move command, then lines and curves."""
    commands = [f"M{_format(path.start)}"]
    for segment in path.segments:
        if isinstance(segment, CubicSegment):
            points = (segment.control1, segment.control2, segment.end)
            commands.append("C" + " ".join(_format(point) for point in points))
        else:
            commands.append(f"L{_format(segment.end)}")
    if path.closed:
        commands.append("Z")
    return "".join(commands)


def _format(point: Point) -> str:
    return f"{point[0]:.2f},{point[1]:.2f}"
