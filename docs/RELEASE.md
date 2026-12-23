# Windows Release

## Checklist for version 0.1.0

Checked on 2026-12-23 on one computer: Windows 10 Enterprise 22H2 (build 19045), 64-bit, Intel i7-6700, 32 GB RAM.

| Check | Result |
|---|---|
| Installation from the lockfile in a fresh copy, in a folder with spaces, German, and Russian letters | Passed, including all automated tests |
| Packaged program: load PNG, JPG, WebP, and BMP; generate all four styles; export SVG and PNG; save and reopen projects | Passed (self-test) |
| Single-line SVG from the packaged program is one continuous line | Passed (self-test) |
| Runs from a folder with non-English letters, without Python on the search path | Passed |
| No network connections from Python code; Qt's network library is not included | Passed |
| Writes nothing into its own folder; the log goes to `%LOCALAPPDATA%\LineArtStudio\logs` | Passed |
| Starts from the extracted ZIP file, shows its window, and closes cleanly | Passed |
| License texts included | Done, see below |
| Windows 11, another computer, or a Windows installation without developer tools | **Not tested** |
| Working with the packaged program by mouse and keyboard, including file dialogs | **Not tested yet** |
| Digital signature | **None**; Windows shows a warning on first start |

## How to build

`uv run --group release python release/build.py` builds the program with PyInstaller, adds the documents, runs the self-test on a copy in another folder, and creates the ZIP file only if it passes. To check an installed copy, run `LineArtStudio.exe --self-test <folder>` and read `self-test.json` in that folder.

For a new version, change `__version__` in `app/__init__.py`.

## Requirements

- Windows 10 or later, 64-bit. Only Windows 10 has been tested. Qt 6 does not support older versions.
- About 200 MB of disk space.
- Memory: 4 GB should be enough for ordinary photos. This is an estimate: generating needs little, but opening a 108-megapixel photo temporarily takes about 1.1 GB.
- Processor: with the Intel i7-6700 from 2015, most drawings take less than two seconds, and flow lines up to about four. Extremely textured images at full detail took 17 seconds in single-line mode before texture reduction was added.
- No graphics card is needed or used.

## Licenses

| Component | License | Note |
|---|---|---|
| Qt, PySide6, Shiboken | LGPL 3 (chosen from LGPL or GPL) | Shipped as separate, replaceable files. License texts are in `release/licenses`. |
| OpenCV | Apache 2.0 | Its FFmpeg library for video is left out. |
| NumPy | BSD 3-Clause and others | |
| Pillow | MIT-CMU | |
| Python | PSF License | |
| PyInstaller starter | GPL 2 with an exception for built programs | |

`THIRD_PARTY_NOTICES.txt` is generated from the installed packages for every build. This overview is not legal advice.

**Open point:** LineArt Studio itself has no license yet. Without one, others may not copy or share the program or its code. Decide on a license before distributing it.

## Known limitations

See "Current limitations" in `docs/STATUS.md`.
