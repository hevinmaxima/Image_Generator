"""Checks the dependency direction described in docs/ARCHITECTURE.md."""

import ast
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]


def _imported_packages(path: Path) -> set[str]:
    packages = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            packages.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            packages.add(node.module.split(".")[0])
    return packages


@pytest.mark.parametrize(
    ("layer", "forbidden"), [("core", {"app", "ui", "PySide6"}), ("app", {"ui"})]
)
def test_layer_does_not_import_forbidden_packages(layer: str, forbidden: set[str]) -> None:
    files = list((PROJECT_ROOT / layer).rglob("*.py"))
    assert files
    violations = {
        str(path): found for path in files if (found := _imported_packages(path) & forbidden)
    }
    assert not violations
