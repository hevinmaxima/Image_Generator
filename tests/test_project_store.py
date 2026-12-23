"""Tests for saving and opening project files."""

import sqlite3
import zlib
from contextlib import closing
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from core.engines.generate import generate_line_art
from core.image.loader import load_image
from core.models.contour_config import ContourConfig
from core.models.emphasis_config import NO_EMPHASIS, EmphasisConfig
from core.models.line_style import LineStyle
from core.models.multi_line_config import MultiLineConfig
from core.models.project import ExportRecord, Project, ProjectConfig, SourceReference
from core.models.shading_config import FlowConfig, HatchingConfig
from core.models.single_line_config import SingleLineConfig
from core.storage.project_store import ProjectError, open_project, save_project
from core.storage.serialization import config_from_json, config_to_json

CONFIGS: list[ProjectConfig] = [
    MultiLineConfig(
        ContourConfig(detail=33), emphasis=EmphasisConfig(10, 90, False, (0.1, 0.25, 0.5, 1.0))
    ),
    MultiLineConfig(None, FlowConfig(density=70, max_length_percent=5)),
    MultiLineConfig(ContourConfig(), HatchingConfig(angle=120, cross=True)),
    SingleLineConfig(detail=12, min_component_percent=9),
]


@pytest.fixture
def folder(tmp_path: Path) -> Path:
    folder = tmp_path / "Проект #1 100%"  # characters that are special in URIs
    folder.mkdir()
    image = Image.new("RGB", (300, 200), "white")
    image.paste("black", (60, 50, 200, 150))
    image.save(folder / "photo.png")
    return folder


def _project(folder: Path, config: ProjectConfig = CONFIGS[0]) -> Project:
    document = load_image(folder / "photo.png")
    source = SourceReference(
        document.source_path,
        document.source_sha256,
        document.width,
        document.height,
        document.source_format,
    )
    now = datetime.now(UTC)
    return Project(
        "abc",
        now,
        source,
        CONFIGS[1],
        generate_line_art(document, config),
        config,
        (ExportRecord(folder / "a.svg", now),),
        LineStyle(thickness=150, color="#204060", brush=70),
    )


@pytest.mark.parametrize("config", CONFIGS)
def test_settings_survive_conversion(config: ProjectConfig) -> None:
    assert config_from_json(config_to_json(config)) == config


@pytest.mark.parametrize("config", CONFIGS)
def test_project_is_restored_exactly(folder: Path, config: ProjectConfig) -> None:
    project = _project(folder, config)
    save_project(project, folder / "a.lineart")
    assert open_project(folder / "a.lineart") == project
    assert sorted(item.name for item in folder.iterdir()) == ["a.lineart", "photo.png"]


def test_project_without_drawing_is_supported(folder: Path) -> None:
    project = replace(_project(folder), result=None, result_settings=None)
    save_project(project, folder / "a.lineart")
    assert open_project(folder / "a.lineart") == project


def test_image_is_referenced_but_not_stored(folder: Path) -> None:
    noise = np.random.default_rng(0).integers(0, 256, (200, 300, 3), dtype=np.uint8)
    project = _project(folder)
    Image.fromarray(noise).save(folder / "photo.png")
    save_project(project, folder / "a.lineart")
    assert (folder / "a.lineart").stat().st_size < 60_000 < (folder / "photo.png").stat().st_size


def test_moved_together_finds_source_and_missing_source_keeps_path(folder: Path) -> None:
    project = _project(folder)
    save_project(project, folder / "a.lineart")
    moved = folder.with_name("moved")
    folder.rename(moved)
    assert open_project(moved / "a.lineart").source.path == moved / "photo.png"

    (moved / "photo.png").unlink()
    opened = open_project(moved / "a.lineart")
    assert opened.source.path == project.source.path
    assert opened.result == project.result


def test_failed_save_keeps_old_project(folder: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    project = _project(folder)
    save_project(project, folder / "a.lineart")
    before = (folder / "a.lineart").read_bytes()

    def fail(*args: object) -> str:
        raise sqlite3.OperationalError("disk full")

    monkeypatch.setattr("core.storage.project_store.config_to_json", fail)
    with pytest.raises(ProjectError, match="could not be saved"):
        save_project(project, folder / "a.lineart")
    assert (folder / "a.lineart").read_bytes() == before
    assert len(list(folder.iterdir())) == 2
    with pytest.raises(ProjectError):
        save_project(project, folder / "missing" / "a.lineart")


def _change(path: Path, statement: str, *values: object) -> None:
    with closing(sqlite3.connect(path)) as database, database:
        database.execute(statement, values)


@pytest.mark.parametrize(
    ("statement", "values"),
    [
        ("PRAGMA application_id = 5", ()),
        ("DELETE FROM project", ()),
        ("DROP TABLE export", ()),
        ("UPDATE project SET settings = ?", ('{"mode": "other"}',)),
        ("UPDATE project SET settings = replace(settings, '70', '700')", ()),
        ("UPDATE project SET result = ?", (b"not compressed",)),
        ("UPDATE project SET result = ?", (zlib.compress(b"[1, 2]"),)),
        ("UPDATE project SET source_width = 5", ()),
        ("UPDATE project SET created_at = 'yesterday'", ()),
        ("UPDATE project SET style = '{\"thickness\": 0}'", ()),
    ],
)
def test_damaged_projects_are_refused(folder: Path, statement: str, values: tuple) -> None:
    path = folder / "a.lineart"
    save_project(_project(folder), path)
    _change(path, statement, *values)
    with pytest.raises(ProjectError, match="damaged"):
        open_project(path)


def test_manipulated_single_line_is_refused(folder: Path) -> None:
    path = folder / "a.lineart"
    save_project(_project(folder, SingleLineConfig()), path)
    with closing(sqlite3.connect(path)) as database:
        data = zlib.decompress(database.execute("SELECT result FROM project").fetchone()[0])
    doubled = data.replace(b'"layer":"single_line"', b'"layer":"other"')
    assert doubled != data
    _change(path, "UPDATE project SET result = ?", zlib.compress(doubled))
    with pytest.raises(ProjectError, match="damaged"):
        open_project(path)


def test_other_files_are_refused(folder: Path) -> None:
    with pytest.raises(ProjectError, match="damaged or not"):
        open_project(folder / "photo.png")
    with pytest.raises(ProjectError, match="could not be found"):
        open_project(folder / "none.lineart")
    save_project(_project(folder), folder / "a.lineart")
    _change(folder / "a.lineart", "PRAGMA user_version = 99")
    with pytest.raises(ProjectError, match="newer version"):
        open_project(folder / "a.lineart")


@pytest.mark.parametrize("config", [CONFIGS[0], CONFIGS[3]])
def test_projects_from_before_emphasis_settings_still_open(
    folder: Path, config: ProjectConfig
) -> None:
    path = folder / "old.lineart"
    save_project(replace(_project(folder, config), settings=config), path)
    remove = "json_remove({0}, '$.emphasis')"
    columns = ", ".join(
        f"{name} = {remove.format(name)}" for name in ("settings", "result_settings")
    )
    _change(path, f"UPDATE project SET {columns}")
    _change(path, "ALTER TABLE project DROP COLUMN style")
    _change(path, "PRAGMA user_version = 1")
    opened = open_project(path)
    assert opened.style == LineStyle()
    assert opened.settings == opened.result_settings == replace(config, emphasis=NO_EMPHASIS)
