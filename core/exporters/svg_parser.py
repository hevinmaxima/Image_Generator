"""Read SVG path data and check that it is one uninterrupted line.

Checks work on the commands themselves. Counting `<path>` elements proves nothing, because one
element can contain many disconnected subpaths.
"""

import re
from dataclasses import dataclass, field

from core.models.line_art import Point

_SEPARATOR = re.compile(r"[ \t\r\n\f]*,?[ \t\r\n\f]*")
_NUMBER = re.compile(r"[+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?")
_ARGUMENTS = {"M": 2, "L": 2, "H": 1, "V": 1, "C": 6, "S": 4, "Q": 4, "T": 2, "A": 7, "Z": 0}
_ARC_FLAGS = (3, 4)


@dataclass
class Subpath:
    """A part drawn without lifting the pen."""

    points: list[Point]  # the start and the end of every segment
    extent: list[Point] = field(default_factory=list)  # control points
    is_closed: bool = False

    @property
    def has_length(self) -> bool:
        return any(point != self.points[0] for point in self.points + self.extent)


@dataclass(frozen=True)
class ParsedPath:
    move_commands: int
    subpaths: tuple[Subpath, ...]


def parse_path_data(data: str) -> ParsedPath:
    """Parse the complete SVG path grammar. Raises ValueError for malformed data."""
    subpaths: list[Subpath] = []
    moves = 0
    current: Point = (0.0, 0.0)
    for command, values in _read_commands(data):
        kind = command.upper()
        if not subpaths and kind != "M":
            raise ValueError("Path data must begin with a move command")
        if kind == "M":
            moves += 1
            current = _end_point(command, values, current)
            subpaths.append(Subpath([current]))
            continue
        if subpaths[-1].is_closed:
            # Drawing after a close command begins a new subpath at the same start point.
            subpaths.append(Subpath([subpaths[-1].points[0]]))
        subpath = subpaths[-1]
        if kind == "Z":
            subpath.is_closed = True
            current = subpath.points[0]
            continue
        if kind in "CSQ":
            subpath.extent += [
                _end_point(command, values[index : index + 2], current)
                for index in range(0, len(values) - 2, 2)
            ]
        current = _end_point(command, values, current)
        subpath.points.append(current)
    return ParsedPath(moves, tuple(subpaths))


def find_continuity_errors(data: str) -> list[str]:
    """Explain why path data is not exactly one connected line. Empty means that it is."""
    try:
        path = parse_path_data(data)
    except ValueError as error:
        return [f"The path data is invalid: {error}"]
    errors = []
    if path.move_commands != 1:
        errors.append(f"The path has {path.move_commands} move commands instead of one")
    elif len(path.subpaths) != 1:
        errors.append("The path continues after it was closed")
    if not any(subpath.has_length for subpath in path.subpaths):
        errors.append("The path draws nothing")
    return errors


def _end_point(command: str, values: list[float], current: Point) -> Point:
    is_relative = command.islower()
    kind = command.upper()
    if kind == "H":
        return (values[0] + (current[0] if is_relative else 0), current[1])
    if kind == "V":
        return (current[0], values[0] + (current[1] if is_relative else 0))
    x, y = values[-2:]
    return (x + current[0], y + current[1]) if is_relative else (x, y)


def _read_commands(data: str) -> list[tuple[str, list[float]]]:
    commands = []
    position = _skip_separator(data, 0)
    while position < len(data):
        command = data[position]
        if command.upper() not in _ARGUMENTS:
            raise ValueError(f"unexpected {command!r} at position {position}")
        position = _skip_separator(data, position + 1)
        count = _ARGUMENTS[command.upper()]
        if count == 0:
            commands.append((command, []))
            continue
        is_first = True
        while is_first or (position < len(data) and not data[position].isalpha()):
            values = []
            for index in range(count):
                is_flag = command.upper() == "A" and index in _ARC_FLAGS
                value, position = _read_number(data, position, is_flag)
                values.append(value)
            commands.append((command, values))
            if is_first and command.upper() == "M":
                command = "l" if command == "m" else "L"  # further pairs are lines
                count = 2
            is_first = False
    return commands


def _read_number(data: str, position: int, is_flag: bool) -> tuple[float, int]:
    if is_flag:
        if data[position : position + 1] not in ("0", "1"):
            raise ValueError(f"expected an arc flag at position {position}")
        return float(data[position]), _skip_separator(data, position + 1)
    match = _NUMBER.match(data, position)
    if match is None:
        raise ValueError(f"expected a number at position {position}")
    value = float(match.group())
    if value in (float("inf"), float("-inf")):
        raise ValueError(f"number out of range at position {position}")
    return value, _skip_separator(data, match.end())


def _skip_separator(data: str, position: int) -> int:
    match = _SEPARATOR.match(data, position)
    return match.end() if match else position
