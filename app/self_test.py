"""Check a finished installation: `LineArtStudio.exe --self-test <folder>`.

Runs the complete workflow without a window, using a folder name with spaces and non-English
letters. The report is written to `self-test.json`, because the packaged program has no console.
"""

import json
import logging
import platform
import sys
import time
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import cv2
import numpy as np
from PIL import Image

from app import __version__
from app.projects import open_with_source
from core.engines.generate import GenerationConfig, generate_line_art
from core.exporters.export import ExportFormat, ExportOptions, export_line_art
from core.exporters.svg_document import find_single_line_document_errors
from core.image.loader import load_image
from core.models.line_style import LineStyle
from core.models.multi_line_config import MultiLineConfig
from core.models.project import Project, SourceReference
from core.models.shading_config import FlowConfig, HatchingConfig
from core.models.single_line_config import SingleLineConfig
from core.storage.project_store import save_project

logger = logging.getLogger(__name__)

_FOLDER = "Prüfung – проверка 検査 (1)"
_STYLE = LineStyle(thickness=120, color="#203050", brush=60)
_CONFIGS: dict[str, GenerationConfig] = {
    "contours": MultiLineConfig(),
    "flow": MultiLineConfig(shading=FlowConfig()),
    "hatching": MultiLineConfig(shading=HatchingConfig(cross=True)),
    "single-line": SingleLineConfig(),
}


def run_self_test(target: Path) -> int:
    """Run all checks and return the process exit code: 0 if everything works."""
    connections: list[str] = []

    def watch(event: str, details: tuple[Any, ...]) -> None:
        if event in ("socket.connect", "socket.getaddrinfo"):
            connections.append(f"{event} {details[-1]!r}")

    sys.addaudithook(watch)
    folder = target / _FOLDER
    folder.mkdir(parents=True, exist_ok=True)
    checks: dict[str, str] = {}

    def check(name: str, action: Callable[[], None]) -> None:
        start = time.perf_counter()
        try:
            action()
            checks[name] = f"ok, {1000 * (time.perf_counter() - start):.0f} ms"
        except Exception as error:
            logger.exception("Self-test failed: %s", name)
            checks[name] = f"FAILED: {type(error).__name__}: {error}"

    for extension in ("png", "jpg", "webp", "bmp"):
        check(f"load {extension}", lambda path=folder / f"фото.{extension}": _check_loading(path))
    for name, config in _CONFIGS.items():
        check(name, lambda name=name, config=config: _check_workflow(folder, name, config))
    if connections:
        checks["no network"] = "FAILED: " + "; ".join(connections)
    else:
        checks["no network"] = "ok"

    passed = all(result.startswith("ok") for result in checks.values())
    report = {
        "passed": passed,
        "version": __version__,
        "packaged": bool(getattr(sys, "frozen", False)),
        "program": sys.executable,
        "system": platform.platform(),
        "python": platform.python_version(),
        "checks": checks,
    }
    text = json.dumps(report, indent=2, ensure_ascii=False)
    (target / "self-test.json").write_text(text, encoding="utf-8")
    logger.info("Self-test %s: %s", "passed" if passed else "FAILED", target)
    return 0 if passed else 1


def _draw_test_image() -> Image.Image:
    pixels = np.full((360, 480, 3), 235, np.uint8)
    cv2.circle(pixels, (150, 180), 90, (60, 60, 160), -1)
    cv2.rectangle(pixels, (290, 90), (420, 270), (150, 70, 40), -1)
    return Image.fromarray(pixels)


def _check_loading(path: Path) -> None:
    _draw_test_image().save(path)
    document = load_image(path)
    if (document.width, document.height) != (480, 360):
        raise ValueError(f"Wrong size: {document.width} x {document.height}")


def _check_workflow(folder: Path, name: str, config: GenerationConfig) -> None:
    source = folder / "фото.png"
    document = load_image(source)
    result = generate_line_art(document, config)

    svg, png = folder / f"{name}.svg", folder / f"{name}.png"
    export_line_art(result, svg, ExportOptions(ExportFormat.SVG, style=_STYLE))
    options = ExportOptions(ExportFormat.PNG, transparent=True, longest_side=960, style=_STYLE)
    export_line_art(result, png, options)
    with Image.open(png) as image:
        if image.size != (960, 720) or not image.getchannel("A").getextrema()[1]:
            raise ValueError("The PNG file is wrong")
    if result.report is not None:
        errors = find_single_line_document_errors(svg.read_text(encoding="utf-8"))
        if errors:
            raise ValueError(errors[0])

    reference = SourceReference(
        source, document.source_sha256, document.width, document.height, document.source_format
    )
    project = Project(name, datetime.now(UTC), reference, config, result, config, style=_STYLE)
    save_project(project, folder / f"{name}.lineart")
    opened = open_with_source(folder / f"{name}.lineart")
    if opened.document is None or opened.project != project:
        raise ValueError("The project was not restored completely")
