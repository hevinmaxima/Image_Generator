"""Build the Windows program, test it, and pack it as a ZIP file.

Run from the project root: uv run --group release python release/build.py
The ZIP file is only created if the finished program passes its self-test.
"""

import importlib.metadata
import json
import os
import platform
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app import __version__  # noqa: E402

BUILD, DIST = ROOT / "build", ROOT / "dist"
PROGRAM = DIST / "LineArtStudio"
SHIPPED = ("numpy", "opencv-python-headless", "pillow", "pyside6-essentials", "shiboken6")

_VERSION_INFO = """VSVersionInfo(
  ffi=FixedFileInfo(filevers={numbers}, prodvers={numbers}),
  kids=[
    StringFileInfo([StringTable("040904B0", [
      StringStruct("FileDescription", "LineArt Studio"),
      StringStruct("FileVersion", "{version}"),
      StringStruct("ProductName", "LineArt Studio"),
      StringStruct("ProductVersion", "{version}"),
      StringStruct("OriginalFilename", "LineArtStudio.exe")])]),
    VarFileInfo([VarStruct("Translation", [1033, 1200])])
  ]
)
"""


def main() -> int:
    build_program()
    add_documents()
    report = test_program()
    print(json.dumps(report, indent=2, ensure_ascii=False))
    if not report.get("passed"):
        print("The self-test failed. No ZIP file was created.", file=sys.stderr)
        return 1
    name = f"LineArtStudio-{__version__}-windows-x64"
    archive = shutil.make_archive(str(DIST / name), "zip", DIST, PROGRAM.name)
    size = sum(file.stat().st_size for file in PROGRAM.rglob("*") if file.is_file())
    print(f"Program {size / 1e6:.0f} MB, {archive} {Path(archive).stat().st_size / 1e6:.0f} MB")
    return 0


def build_program() -> None:
    BUILD.mkdir(exist_ok=True)
    numbers = tuple(int(part) for part in __version__.split(".")) + (0,)
    info = _VERSION_INFO.format(numbers=numbers, version=__version__)
    (BUILD / "version_info.txt").write_text(info, encoding="utf-8")
    command = [sys.executable, "-m", "PyInstaller", "--noconfirm", "--log-level", "WARN"]
    command += ["--distpath", str(DIST), "--workpath", str(BUILD)]
    subprocess.run([*command, str(ROOT / "release" / "LineArtStudio.spec")], cwd=ROOT, check=True)


def add_documents() -> None:
    shutil.copy(ROOT / "release" / "USER_GUIDE.txt", PROGRAM)
    shutil.copytree(ROOT / "release" / "licenses", PROGRAM / "licenses", dirs_exist_ok=True)
    (PROGRAM / "THIRD_PARTY_NOTICES.txt").write_text(collect_notices(), encoding="utf-8")


def collect_notices() -> str:
    """Join the license texts of everything that is part of the program."""
    parts = [
        "LineArt Studio contains the following software. Qt, PySide6, and Shiboken are used under",
        "the GNU Lesser General Public License version 3; see licenses/lgpl-3.0.txt and",
        "licenses/gpl-3.0.txt. Their source code is available at https://code.qt.io/.",
        "The program starter comes from PyInstaller; its license permits this unconditionally.",
    ]
    python_license = Path(sys.base_prefix, "LICENSE.txt").read_text(encoding="utf-8")
    parts += _section(f"Python {platform.python_version()}", python_license)
    for name in SHIPPED:
        distribution = importlib.metadata.distribution(name)
        title = f"{distribution.metadata['Name']} {distribution.version}"
        if name in ("pyside6-essentials", "shiboken6"):
            parts += _section(title, "GNU Lesser General Public License version 3, see above.")
            continue
        texts = [
            Path(distribution.locate_file(file)).read_text(encoding="utf-8", errors="replace")
            for file in distribution.files or []
            if "license" in file.name.lower() and ".dist-info" in str(file)
        ]
        if not texts:
            raise RuntimeError(f"No license text found for {name}")
        parts += _section(title, "\n\n".join(texts))
    return "\n".join(parts) + "\n"


def _section(title: str, text: str) -> list[str]:
    return ["", "", "=" * 80, title, "=" * 80, "", text.strip()]


def test_program() -> dict[str, object]:
    """Run the self-test on a copy in another folder, without any sign of Python around it."""
    before = _list_files(PROGRAM)
    with tempfile.TemporaryDirectory(prefix="LineArt Prüfung ") as folder:
        copy = Path(folder, "Programme – тест", PROGRAM.name)
        shutil.copytree(PROGRAM, copy)
        system = os.environ["SYSTEMROOT"]
        environment = {
            "SYSTEMROOT": system,
            "PATH": f"{system}\\System32;{system}",
            "TEMP": folder,
            "TMP": folder,
            "LOCALAPPDATA": str(Path(folder, "AppData")),
        }
        output = Path(folder, "output")
        command = [str(copy / "LineArtStudio.exe"), "--self-test", str(output)]
        completed = subprocess.run(command, env=environment, cwd=folder, timeout=120)
        report_file = output / "self-test.json"
        if not report_file.exists():
            return {"passed": False, "error": f"Exit code {completed.returncode}, no report"}
        report: dict[str, object] = json.loads(report_file.read_text(encoding="utf-8"))
        if _list_files(copy) != before:
            report["passed"] = False
            report["error"] = "The program wrote into its own folder"
        report["log written"] = any(Path(folder, "AppData").rglob("*.log"))
    return report


def _list_files(folder: Path) -> dict[str, tuple[int, int]]:
    return {
        str(file.relative_to(folder)): (file.stat().st_size, file.stat().st_mtime_ns)
        for file in folder.rglob("*")
        if file.is_file()
    }


if __name__ == "__main__":
    sys.exit(main())
