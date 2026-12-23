"""Measure quality indicators and speed on a fixed set of images.

Run from the project root: uv run python -m tools.benchmark
It reads the images in `evaluation_images` and writes a report, raw data, comparison pictures, and
a form for human notes to `exports/benchmark/<time>`.
"""

import argparse
import csv
import ctypes
import importlib.metadata
import json
import platform
import statistics
import subprocess
import sys
import time
from dataclasses import asdict, dataclass, replace
from datetime import datetime
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

from core.engines.assembly import GenerationError
from core.engines.generate import GenerationConfig, generate_line_art
from core.exporters.png_renderer import render_image
from core.exporters.svg_document import to_svg_document
from core.geometry.flattening import count_crossings, flatten
from core.image.loader import SUPPORTED_EXTENSIONS, load_image
from core.models.contour_config import ContourConfig
from core.models.image_document import ImageDocument
from core.models.line_art import LineArtResult
from core.models.multi_line_config import MultiLineConfig
from core.models.shading_config import FlowConfig, HatchingConfig
from core.models.single_line_config import SingleLineConfig
from core.storage.serialization import config_to_json
from core.timing import record_stages

PRESETS: dict[str, GenerationConfig] = {
    "contours": MultiLineConfig(),
    "flow": MultiLineConfig(shading=FlowConfig()),
    "hatching": MultiLineConfig(shading=HatchingConfig(cross=True)),
    "single-line": SingleLineConfig(),
}
WORKING_SIZES = (512, 1024, 2048)
_PICTURE_SIZE = 700
_ASPECTS = ("recognizability", "detail", "smoothness", "density", "composition")


@dataclass(frozen=True)
class Measurement:
    image: str
    source_size: str
    preset: str
    engine: str
    config: str
    working_size: int
    total_ms: float  # median of all repeats
    slowest_ms: float
    stage_ms: dict[str, float]  # medians
    paths: int = 0
    points: int = 0
    crossings: int = 0
    svg_kb: float = 0.0
    connector_share: float | None = None  # of the visible line; single-line only
    longest_connector: float | None = None  # relative to the image's longest side
    validation: str = "not applicable"
    notes: str = ""


def measure(
    name: str, document: ImageDocument, preset: str, config: GenerationConfig, repeats: int
) -> tuple[Measurement, LineArtResult | None]:
    """Generate one drawing several times and describe it."""
    totals: list[float] = []
    stages: list[dict[str, float]] = []
    result = None
    problem = ""
    for _ in range(repeats):
        start = time.perf_counter()
        with record_stages() as times:
            try:
                result = generate_line_art(document, config)
            except GenerationError as error:
                problem = str(error)
        totals.append(1000 * (time.perf_counter() - start))
        stages.append({key: 1000 * value for key, value in times.seconds.items()})
    working_size = config.working_size if isinstance(config, SingleLineConfig) else 1024
    if isinstance(config, MultiLineConfig) and config.contours is not None:
        working_size = config.contours.working_size
    measurement = Measurement(
        image=name,
        source_size=f"{document.width}x{document.height}",
        preset=preset,
        engine="" if result is None else result.engine,
        config=config_to_json(config),
        working_size=working_size,
        total_ms=statistics.median(totals),
        slowest_ms=max(totals),
        stage_ms={key: statistics.median(item[key] for item in stages) for key in stages[0]},
        notes=problem,
    )
    return (measurement, None) if result is None else (_describe(measurement, result), result)


def _describe(measurement: Measurement, result: LineArtResult) -> Measurement:
    report = result.report
    measurement = replace(
        measurement,
        paths=len(result.paths),
        points=result.segment_count + len(result.paths),
        crossings=report.intersections
        if report
        else count_crossings(flatten(path.start, path.segments) for path in result.paths),
        svg_kb=len(to_svg_document(result).encode()) / 1024,
        notes=" ".join(result.notes),
    )
    if report is None:
        return measurement
    visible = report.path_length - report.retraced_length
    return replace(
        measurement,
        connector_share=report.connector_length / visible,
        longest_connector=report.longest_connector / max(result.width, result.height),
        validation=f"{report.status}, {report.move_commands} move, {report.subpaths} subpath",
    )


def measure_memory(image: Path, preset: str) -> float:
    """Return the peak memory in MB that one generation adds, measured in a fresh process."""
    command = [sys.executable, "-m", "tools.benchmark", "--memory-probe", str(image), preset]
    completed = subprocess.run(command, capture_output=True, text=True, check=True)
    return float(completed.stdout)


def _probe_memory(image: Path, preset: str) -> float:
    document = load_image(image)
    small = Image.linear_gradient("L").resize((64, 64)).convert("RGB")
    # A first run loads libraries, which should not count.
    warm_up = ImageDocument(np.asarray(small), image, "PNG")
    try:
        generate_line_art(warm_up, PRESETS[preset])
    except GenerationError:
        pass
    before = _current_and_peak_memory()[0]
    generate_line_art(document, PRESETS[preset])
    return (_current_and_peak_memory()[1] - before) / 1e6


def _current_and_peak_memory() -> tuple[int, int]:
    """Return this process's committed memory in bytes. Windows only."""

    class Counters(ctypes.Structure):
        _fields_ = [
            ("size", ctypes.c_ulong),
            ("faults", ctypes.c_ulong),
            *((f"value{index}", ctypes.c_size_t) for index in range(6)),
            ("committed", ctypes.c_size_t),
            ("peak_committed", ctypes.c_size_t),
        ]

    counters = Counters(size=ctypes.sizeof(Counters))
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.GetCurrentProcess.restype = ctypes.c_void_p
    query = kernel.K32GetProcessMemoryInfo
    query.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_ulong]
    if not query(kernel.GetCurrentProcess(), ctypes.byref(counters), counters.size):
        raise ctypes.WinError(ctypes.get_last_error())
    return counters.committed, counters.peak_committed


def draw_comparison(document: ImageDocument, results: dict[str, LineArtResult]) -> Image.Image:
    """Show the source and all drawings of one image next to each other."""
    source = Image.fromarray(document.pixels).convert("RGB")
    source.thumbnail((_PICTURE_SIZE, _PICTURE_SIZE))
    pictures = {"source": source}
    for name, result in results.items():
        pictures[name] = render_image(result, _PICTURE_SIZE, transparent=False).convert("RGB")
    width = max(item.width for item in pictures.values())
    height = max(item.height for item in pictures.values())
    columns = 3
    rows = -(-len(pictures) // columns)
    sheet = Image.new("RGB", (columns * (width + 10), rows * (height + 30)), "white")
    draw = ImageDraw.Draw(sheet)
    for index, (name, picture) in enumerate(pictures.items()):
        x, y = index % columns * (width + 10), index // columns * (height + 30)
        draw.text((x + 4, y + 4), name, fill="black", font_size=18)
        sheet.paste(picture, (x, y + 28))
    return sheet


def _with_working_size(config: GenerationConfig, size: int) -> GenerationConfig:
    if isinstance(config, SingleLineConfig):
        return replace(config, working_size=size)
    return replace(config, contours=replace(config.contours or ContourConfig(), working_size=size))


def write_report(
    folder: Path, main: list[Measurement], sizes: list[Measurement], memory: dict[str, float]
) -> None:
    lines = ["# Benchmark report", "", *(f"- {key}: {value}" for key, value in _system().items())]
    lines += ["", "## Results at default settings", ""]
    lines += _table(
        ["Image", "Source", "Preset", "Total ms", "Slowest ms", "Paths", "Points", "Crossings"]
        + ["SVG KB", "Connectors", "Longest", "Single-line check"],
        [
            [item.image, item.source_size, item.preset, f"{item.total_ms:.0f}"]
            + [f"{item.slowest_ms:.0f}", item.paths, item.points, item.crossings]
            + [f"{item.svg_kb:.0f}", _percent(item.connector_share)]
            + [_percent(item.longest_connector), item.validation]
            for item in main
        ],
    )
    lines += ["", "## Time per stage", "", "Median over all images, in milliseconds.", ""]
    for preset in dict.fromkeys(item.preset for item in main):
        chosen = [item for item in main if item.preset == preset]
        names = dict.fromkeys(name for item in chosen for name in item.stage_ms)
        medians = {
            name: statistics.median(item.stage_ms.get(name, 0) for item in chosen) for name in names
        }
        total = statistics.median(item.total_ms for item in chosen)
        lines += [f"### {preset}", ""]
        ranked = sorted(medians.items(), key=lambda pair: -pair[1])
        rows = [[name, f"{value:.0f}", f"{value / total:.0%}"] for name, value in ranked]
        lines += [*_table(["Stage", "ms", "Share"], rows), ""]
    if sizes:
        lines += ["## Working size", ""]
        rows = [
            [item.image, item.preset, item.working_size, f"{item.total_ms:.0f}", item.paths]
            + [item.points, _percent(item.connector_share)]
            for item in sizes
        ]
        header = ["Image", "Preset", "Working size", "ms", "Paths", "Points", "Connectors"]
        lines += [*_table(header, rows), ""]
    if memory:
        lines += ["## Peak additional memory for the largest image", ""]
        lines += _table(["Preset", "MB"], [[key, f"{value:.0f}"] for key, value in memory.items()])
    (folder / "report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    data = {
        "system": _system(),
        "results": [asdict(item) for item in main],
        "working_sizes": [asdict(item) for item in sizes],
        "peak_memory_mb": memory,
    }
    (folder / "data.json").write_text(json.dumps(data, indent=1), encoding="utf-8")
    with (folder / "human_notes.csv").open("w", newline="", encoding="utf-8-sig") as file:
        writer = csv.writer(file)
        writer.writerow(["image", "preset", *(f"{name} (1-5)" for name in _ASPECTS), "comments"])
        writer.writerows([item.image, item.preset] for item in main)


def _table(header: list[str], rows: list[list[object]]) -> list[str]:
    cells = [header, ["---"] * len(header), *rows]
    return ["| " + " | ".join(str(cell) for cell in row) + " |" for row in cells]


def _percent(value: float | None) -> str:
    return "" if value is None else f"{value:.0%}"


def _system() -> dict[str, str]:
    try:
        command = ["git", "describe", "--always", "--dirty"]
        revision = subprocess.run(command, capture_output=True, text=True).stdout.strip()
    except OSError:
        revision = ""
    packages = ("numpy", "opencv-python-headless", "pillow")
    return {
        "Date": datetime.now().isoformat(timespec="minutes"),
        "Revision": revision or "unknown",
        "System": platform.platform(),
        "Processor": platform.processor(),
        "Python": platform.python_version(),
        "Packages": ", ".join(f"{name} {importlib.metadata.version(name)}" for name in packages),
        "GPU": "not used; there is no GPU code path",
    }


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--images", type=Path, default=Path("evaluation_images"))
    parser.add_argument("--output", type=Path, help="default: exports/benchmark/<time>")
    parser.add_argument("--repeats", type=int, default=3)
    parser.add_argument("--quick", action="store_true", help="skip working sizes and memory")
    parser.add_argument("--memory-probe", nargs=2, help=argparse.SUPPRESS)
    options = parser.parse_args(arguments)
    if options.memory_probe:
        print(_probe_memory(Path(options.memory_probe[0]), options.memory_probe[1]))
        return 0
    if options.repeats < 1:
        parser.error("--repeats must be at least 1")
    files = [
        path
        for path in (sorted(options.images.iterdir()) if options.images.is_dir() else [])
        if path.suffix.lower() in SUPPORTED_EXTENSIONS
    ]
    if not files:
        print(f"There are no images in {options.images.resolve()}", file=sys.stderr)
        return 1
    stamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    folder: Path = options.output or Path("exports", "benchmark", stamp)
    folder.mkdir(parents=True, exist_ok=True)

    measurements, sizes = [], []
    for path in files:
        document = load_image(path)
        results = {}
        for preset, config in PRESETS.items():
            item, result = measure(path.stem, document, preset, config, options.repeats)
            measurements.append(item)
            print(f"{path.stem:<20}{preset:<14}{item.total_ms:8.0f} ms")
            if result is not None:
                results[preset] = result
        draw_comparison(document, results).save(folder / f"{path.stem}.png")
        for size in () if options.quick else WORKING_SIZES:
            for preset in ("contours", "single-line"):
                config = _with_working_size(PRESETS[preset], size)
                sizes.append(measure(path.stem, document, preset, config, 1)[0])
    memory = {}
    if not options.quick:
        largest = max(files, key=lambda path: np.prod(Image.open(path).size))
        memory = {preset: measure_memory(largest, preset) for preset in PRESETS}
    write_report(folder, measurements, sizes, memory)
    print(f"Saved {folder.resolve()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
