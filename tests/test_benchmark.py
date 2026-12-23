"""Tests for stage timing and the benchmark tool."""

import csv
import json
import time
from pathlib import Path

import pytest
from PIL import Image

from core.timing import record_stages, stage
from tools.benchmark import PRESETS, main, measure_memory


def test_stage_times_exclude_inner_stages() -> None:
    @stage("inner")
    def work() -> None:
        time.sleep(0.03)

    with record_stages() as times:
        with stage("outer"):
            work()
            time.sleep(0.01)
            work()
    assert list(times.seconds) == ["outer", "inner"]
    assert times.seconds["inner"] >= 0.06
    assert 0.01 <= times.seconds["outer"] < 0.05


def test_stages_are_ignored_without_recording_and_survive_errors() -> None:
    with stage("unrecorded"):
        pass
    with record_stages() as times:
        with pytest.raises(ValueError, match="x"), stage("failing"):
            raise ValueError("x")
        with stage("next"):
            pass
    assert set(times.seconds) == {"failing", "next"}


@pytest.fixture
def images(tmp_path: Path) -> Path:
    folder = tmp_path / "images"
    folder.mkdir()
    image = Image.new("RGB", (120, 90), "white")
    image.paste("black", (30, 20, 80, 70))
    image.save(folder / "shape.png")
    Image.new("RGB", (50, 40)).save(folder / "empty.png")
    (folder / "notes.txt").write_text("ignored")
    return folder


def test_benchmark_records_results_and_failures(images: Path, tmp_path: Path) -> None:
    output = tmp_path / "out"
    assert (
        main(["--images", str(images), "--output", str(output), "--quick", "--repeats", "2"]) == 0
    )
    results = json.loads((output / "data.json").read_text(encoding="utf-8"))["results"]
    assert [(item["image"], item["preset"]) for item in results] == [
        (name, preset) for name in ("empty", "shape") for preset in PRESETS
    ]
    by_name = {(item["image"], item["preset"]): item for item in results}
    single = by_name["shape", "single-line"]
    assert single["validation"] == "success, 1 move, 1 subpath"
    assert single["paths"] == 1
    assert "No lines" in by_name["empty", "single-line"]["notes"]
    for item in results:
        assert sum(item["stage_ms"].values()) <= item["slowest_ms"] * 1.05
    assert (output / "shape.png").exists()
    assert "| shape | 120x90 | flow |" in (output / "report.md").read_text(encoding="utf-8")
    with (output / "human_notes.csv").open(encoding="utf-8-sig") as file:
        assert len(list(csv.reader(file))) == 1 + len(results)


def test_missing_images_are_reported(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["--images", str(tmp_path / "none")]) == 1
    assert "no images" in capsys.readouterr().err


def test_memory_is_measured_in_a_fresh_process(images: Path) -> None:
    assert 0 < measure_memory(images / "shape.png", "contours") < 2000
