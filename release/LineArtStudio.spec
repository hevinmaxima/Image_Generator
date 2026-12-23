# PyInstaller configuration. Built by release/build.py.
from pathlib import Path

ROOT = Path(SPECPATH).parent

analysis = Analysis(
    [str(ROOT / "main.py")],
    pathex=[str(ROOT)],
    datas=[(str(ROOT / "app" / "icon.png"), "app")],
    # Parts of Qt and Python that the application does not use.
    excludes=[
        "PySide6.QtNetwork",
        "PySide6.QtOpenGL",
        "PySide6.QtPrintSupport",
        "PySide6.QtQml",
        "PySide6.QtQuick",
        "PySide6.QtSql",
        "PySide6.QtSvg",
        "PySide6.QtTest",
        "tkinter",
        "unittest",
        "pytest",
    ],
)
UNUSED = (
    "opencv_videoio_ffmpeg",  # video files
    "opengl32sw",  # software 3D graphics
    "qt6network",
    "qt6pdf",
    "qt6qml",
    "qt6quick",
    "qt6svg",
    "qt6virtualkeyboard",
    "translations",
    "plugins/tls",
    "plugins/networkinformation",
    "plugins/imageformats",  # Pillow reads all images
)


def is_used(entry):
    name = entry[0].replace("\\", "/").lower()
    return not any(part in name for part in UNUSED)


analysis.binaries = [entry for entry in analysis.binaries if is_used(entry)]
analysis.datas = [entry for entry in analysis.datas if is_used(entry)]

program = EXE(
    PYZ(analysis.pure),
    analysis.scripts,
    exclude_binaries=True,
    name="LineArtStudio",
    icon=str(ROOT / "release" / "icon.ico"),
    version=str(ROOT / "build" / "version_info.txt"),
    console=False,
    upx=False,
)
# A folder instead of a single file: it starts faster, and users can replace the Qt libraries,
# which their license (LGPL) requires.
COLLECT(program, analysis.binaries, analysis.datas, name="LineArtStudio", upx=False)
