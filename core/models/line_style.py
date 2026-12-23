"""How lines look. This never changes the drawing itself, so it can be adjusted at any time."""

import re
from dataclasses import dataclass

_COLOR = re.compile("#[0-9a-f]{6}")


@dataclass(frozen=True)
class LineStyle:
    """The default is a plain, even line."""

    thickness: int = 100  # percent of the width chosen by the engine
    color: str = "#000000"
    brush: int = 0  # 0 is an even line; 100 tapers and swells strongly, like a brush stroke

    def __post_init__(self) -> None:
        if not 10 <= self.thickness <= 500:
            raise ValueError("thickness must be from 10 to 500")
        if not _COLOR.fullmatch(self.color):
            raise ValueError("color must have the form #rrggbb, in lower case")
        if not 0 <= self.brush <= 100:
            raise ValueError("brush must be from 0 to 100")

    @property
    def rgb(self) -> tuple[int, int, int]:
        red, green, blue = bytes.fromhex(self.color[1:])
        return red, green, blue
