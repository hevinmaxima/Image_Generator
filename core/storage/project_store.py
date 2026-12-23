"""Projects as SQLite files.

A project holds settings, the drawing, and a reference to the source image. The image itself
stays where it is. Its path is also stored relative to the project, so both can move together.
"""

import json
import os
import sqlite3
import zlib
from contextlib import closing
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path

from core.exporters.single_line_validation import find_single_line_errors
from core.files import explain_write_error, write_safely
from core.geometry.validation import find_problems
from core.models.line_art import GenerationMode, LineArtResult
from core.models.line_style import LineStyle
from core.models.project import ExportRecord, Project, SourceReference
from core.storage.serialization import (
    config_from_json,
    config_to_json,
    result_from_json,
    result_to_json,
)

PROJECT_EXTENSION = ".lineart"

_APPLICATION_ID = 0x4C415354  # "LAST"; marks SQLite files that belong to this application
# Older versions stay readable. 2 added emphasis settings, 3 color edges and the marked subject,
# and 4 the line style.
_VERSION = 4
_MAX_RESULT_BYTES = 500_000_000  # uncompressed; protects against manipulated files
_SCHEMA = """
CREATE TABLE project (
    id TEXT NOT NULL,
    name TEXT NOT NULL,
    created_at TEXT NOT NULL,
    modified_at TEXT NOT NULL,
    source_path TEXT NOT NULL,
    source_relative_path TEXT,
    source_sha256 TEXT NOT NULL,
    source_width INTEGER NOT NULL,
    source_height INTEGER NOT NULL,
    source_format TEXT NOT NULL,
    settings TEXT NOT NULL,
    result_settings TEXT,
    result BLOB,
    style TEXT NOT NULL
);
CREATE TABLE export (
    path TEXT NOT NULL,
    exported_at TEXT NOT NULL
);
"""


class ProjectError(Exception):
    """A project could not be saved or opened. The message is suitable for the user."""


def save_project(project: Project, path: Path) -> None:
    """Write a complete project file, replacing an existing one only on success."""
    try:
        write_safely(path, lambda temporary: _write(project, path, temporary))
    except OSError as error:
        raise ProjectError(explain_write_error(path, error)) from error
    except sqlite3.Error as error:
        raise ProjectError(f"“{path.name}” could not be saved: {error}.") from error


def open_project(path: Path) -> Project:
    """Read and check a project file. The source image may be missing; see `locate_source`."""
    if not path.is_file():
        raise ProjectError(f"“{path.name}” could not be found.")
    try:
        with closing(sqlite3.connect(f"{path.resolve().as_uri()}?mode=ro", uri=True)) as database:
            return _read(database, path)
    except (sqlite3.Error, zlib.error, ValueError, TypeError, KeyError, OverflowError) as error:
        raise ProjectError(f"“{path.name}” is damaged or not a LineArt Studio project.") from error
    except OSError as error:
        raise ProjectError(f"“{path.name}” could not be read.") from error


def _write(project: Project, path: Path, temporary: Path) -> None:
    source = project.source
    try:
        relative = os.path.relpath(source.path, path.parent)
    except ValueError:  # on another drive
        relative = None
    result = result_settings = None
    if project.result is not None and project.result_settings is not None:
        result = zlib.compress(result_to_json(project.result).encode())
        result_settings = config_to_json(project.result_settings)
    row = (
        project.id,
        path.stem,
        project.created_at.isoformat(),
        datetime.now(UTC).isoformat(),
        str(source.path),
        relative,
        source.sha256,
        source.width,
        source.height,
        source.format,
        config_to_json(project.settings),
        result_settings,
        result,
        json.dumps(asdict(project.style)),
    )
    with closing(sqlite3.connect(temporary)) as database, database:
        database.executescript(_SCHEMA)
        database.execute(f"PRAGMA application_id = {_APPLICATION_ID}")
        database.execute(f"PRAGMA user_version = {_VERSION}")
        database.execute(f"INSERT INTO project VALUES ({', '.join('?' * len(row))})", row)
        database.executemany(
            "INSERT INTO export VALUES (?, ?)",
            [(str(record.path), record.exported_at.isoformat()) for record in project.exports],
        )


def _read(database: sqlite3.Connection, path: Path) -> Project:
    database.row_factory = sqlite3.Row
    if database.execute("PRAGMA application_id").fetchone()[0] != _APPLICATION_ID:
        raise ValueError("Not a project file")
    if database.execute("PRAGMA user_version").fetchone()[0] > _VERSION:
        raise ProjectError(f"“{path.name}” was saved by a newer version of LineArt Studio.")
    rows = database.execute("SELECT * FROM project").fetchall()
    if len(rows) != 1:
        raise ValueError("Expected exactly one project")
    row = rows[0]
    source = SourceReference(
        path=locate_source(Path(row["source_path"]), row["source_relative_path"], path),
        sha256=row["source_sha256"],
        width=int(row["source_width"]),
        height=int(row["source_height"]),
        format=row["source_format"],
    )
    result = None
    if row["result"] is not None:
        result = _read_result(row["result"], source)
    exports = database.execute("SELECT path, exported_at FROM export ORDER BY rowid")
    return Project(
        id=row["id"],
        created_at=datetime.fromisoformat(row["created_at"]),
        source=source,
        settings=config_from_json(row["settings"]),
        result=result,
        result_settings=None if result is None else config_from_json(row["result_settings"]),
        exports=tuple(
            ExportRecord(Path(item["path"]), datetime.fromisoformat(item["exported_at"]))
            for item in exports
        ),
        style=LineStyle(**json.loads(dict(row).get("style", "{}"))),
    )


def _read_result(data: bytes, source: SourceReference) -> LineArtResult:
    decompressor = zlib.decompressobj()
    text = decompressor.decompress(data, _MAX_RESULT_BYTES)
    if not decompressor.eof:
        raise ValueError("The drawing is incomplete or too large")
    result = result_from_json(text.decode())
    if (result.width, result.height) != (source.width, source.height):
        raise ValueError("The drawing does not belong to the source image")
    margin = max(2.0, 0.01 * max(result.width, result.height))
    if result.mode is GenerationMode.SINGLE_LINE:
        problems = find_single_line_errors(result, margin)
    else:
        problems = find_problems(result, margin)
    if problems:
        raise ValueError(problems[0])
    return result


def locate_source(absolute: Path, relative: str | None, project_path: Path) -> Path:
    """Prefer the original location, then the same place relative to the project.

    Returns the original location if the image is in neither.
    """
    if not absolute.is_file() and relative is not None:
        candidate = Path(os.path.normpath(project_path.resolve().parent / relative))
        if candidate.is_file():
            return candidate
    return absolute
