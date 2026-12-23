"""Tests for the stage inspection tool."""

from pathlib import Path

import pytest
from PIL import Image

from tools.inspect_stages import main


def test_saves_every_stage_and_overview(tmp_path: Path) -> None:
    source = tmp_path / "фото.png"
    Image.linear_gradient("L").resize((90, 60)).save(source)
    output = tmp_path / "out"
    assert main([str(source), "--output", str(output), "--working-size", "45"]) == 0

    stages = sorted(output.glob("[0-9]*.png"))
    assert len(stages) == 9
    for stage in stages:
        with Image.open(stage) as image:
            assert image.size == (45, 30)
    assert (output / "overview.png").exists()


def test_reports_unreadable_image(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    output = tmp_path / "out"
    assert main([str(tmp_path / "missing.png"), "--output", str(output)]) == 1
    assert "could not be found" in capsys.readouterr().err
    assert not output.exists()


def test_refuses_to_write_next_to_source(tmp_path: Path) -> None:
    source = tmp_path / "overview.png"
    Image.new("RGB", (4, 4)).save(source)
    before = source.read_bytes()
    with pytest.raises(SystemExit):
        main([str(source), "--output", str(tmp_path)])
    assert source.read_bytes() == before
