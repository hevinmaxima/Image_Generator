"""Draw the program icon with the application's own brush strokes.

Run from the project root: uv run python release/make_icon.py
"""

import sys
from pathlib import Path

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from core.exporters.png_renderer import render_image
from core.models.line_art import CubicSegment, GenerationMode, LineArtResult, PathData
from core.models.line_style import LineStyle

_SIZE = 256


def main() -> None:
    # A leaf-like loop drawn in one stroke.
    path = PathData(
        (44, 212),
        (
            CubicSegment((84, 172), (112, 140), (150, 104)),
            CubicSegment((186, 70), (224, 60), (214, 44)),
            CubicSegment((196, 24), (84, 44), (66, 110)),
            CubicSegment((54, 160), (96, 196), (140, 176)),
            CubicSegment((186, 154), (204, 104), (214, 44)),
        ),
        False,
        17,
        "icon",
    )
    result = LineArtResult(_SIZE, _SIZE, GenerationMode.MULTI_LINE, "icon", (path,))
    line = render_image(result, _SIZE, True, LineStyle(color="#1f3a68", brush=70))
    icon = Image.new("RGBA", (_SIZE, _SIZE))
    draw = ImageDraw.Draw(icon)
    draw.rounded_rectangle((4, 4, _SIZE - 5, _SIZE - 5), 48, "#ffffff", "#1f3a68", 6)
    icon.alpha_composite(line)
    sizes = [(size, size) for size in (16, 24, 32, 48, 64, 128, 256)]
    icon.save(Path(__file__).with_name("icon.ico"), sizes=sizes)
    # The window icon. Qt reads PNG files without a plugin.
    window_icon = icon.resize((64, 64), Image.Resampling.LANCZOS)
    window_icon.save(Path(__file__).resolve().parents[1] / "app" / "icon.png")


if __name__ == "__main__":
    main()
