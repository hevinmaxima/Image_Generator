# LineArt Studio

LineArt Studio is a local-first desktop application for transforming photographs into editable vector line art.

## Two generation modes

### 1. Single Continuous Line
Creates one uninterrupted drawing trajectory. The path may cross itself, but the pen must not lift between separate drawing sections. The exported drawing must be one connected path, not several disconnected subpaths hidden inside one SVG element.

### 2. Artistic Multi-Line
Creates an illustration from multiple independent paths. Candidate techniques include contour drawing, directional flow lines, hatching, and density-based shading.

## Product principles
- Local processing; no cloud service required for core functionality.
- SVG is the primary output; PNG is also supported.
- Good visual results matter more than simply detecting every edge.
- Classical computer-vision and geometry algorithms come first. AI models are optional later enhancements.
- The two engines share data models and reusable utilities but have separate generation logic.
- Implement and verify the application incrementally.

## Documentation map

- `CLAUDE.md` — short, persistent instructions for Claude Code.
- `docs/PROJECT_SPEC.md` — what the application must do.
- `docs/ARCHITECTURE.md` — proposed module boundaries and data contracts.
- `docs/DEVELOPMENT_PLAN.md` — implementation sequence and phase gates.
- `docs/QUALITY_AND_TESTING.md` — correctness, visual review, and testing requirements.
- `docs/BENCHMARK.md` — measured speed, quality review, and recommended improvements.
- `docs/RELEASE.md` — release checklist, requirements, and known limitations.
- `docs/DECISIONS.md` — technical decisions and trade-offs.
- `docs/STATUS.md` — current project state and next approved task.
- `prompts/` — copy-paste prompts to give Claude one step at a time.

## Initial technology direction

The initial implementation is planned around Python 3.14, PySide6, OpenCV, NumPy, SciPy, scikit-image, Pillow, pytest, and SVG tooling. Confirm actual package and Python compatibility when setting up the environment. Avoid installing GPU frameworks or large AI models in the initial foundation.

## Build the Windows program

This creates `dist/LineArtStudio-<version>-windows-x64.zip`, a program that needs no Python. The ZIP file is only made if the finished program passes its self-test. See `docs/RELEASE.md`.

```powershell
uv run --group release python release/build.py
```

## Windows setup

Requires [uv](https://docs.astral.sh/uv/) and Python 3.14 (uv downloads it if it is missing). Run from the project root in PowerShell:

```powershell
uv sync                  # create .venv and install the locked dependencies
uv run python main.py    # start the application
```

You can open JPG, PNG, WebP, and BMP images, zoom with the mouse wheel or View menu, and drag to pan. Choose a mode: Artistic Multi-Line (contours, flow lines, or hatching) or Single Continuous Line. Adjust the settings and choose Generate. In both modes, Texture reduction removes clutter such as fur and foliage, and Subject focus simplifies the background. The subject is estimated; choose Mark Subject and drag a box in the source image to set it yourself. Thickness, line color, and the brush effect can be changed at any time without generating again. Export saves the drawing as SVG or PNG. Save Project keeps the drawing and settings in a `.lineart` file, which refers to the source image but does not contain it. Logs are written to `%LOCALAPPDATA%\LineArtStudio\logs`.

Development checks:

```powershell
uv run pytest
uv run ruff check .
uv run ruff format --check .
```

To inspect the image-processing stages for a photo, run the command below. It saves a picture of each stage and an `overview.png` in `exports/stages/<photo name>`, which Git ignores:

```powershell
uv run python -m tools.inspect_stages "C:\path\to\photo.jpg"
```

To inspect the line graph that single-line planning will use, run this command. It prints a summary and saves `exports/graph/<photo name>/graph.png`:

```powershell
uv run python -m tools.inspect_graph "C:\path\to\photo.jpg"
```

To plan a single continuous route and see where connections were added, run this command. It saves `exports/route/<photo name>/route.png`:

```powershell
uv run python -m tools.inspect_route "C:\path\to\photo.jpg"
```

To measure speed and compare all styles on a set of photos, put them in `evaluation_images` (ignored by Git) and run this command. It takes a few minutes, and other programs running at the same time distort the times:

```powershell
uv run python -m tools.benchmark
```

The report, comparison pictures, and a form for your own ratings are saved in `exports/benchmark`.

## Getting started with Claude

1. Create or open a project folder named `LineArtStudio`.
2. Copy the contents of this starter package into that folder.
3. Open the project root in Claude Code (not just an individual subfolder).
4. Start with `prompts/00_PROJECT_AUDIT.md`.
5. Continue with the numbered prompts in order. Send one prompt at a time and review the result before moving on.

If using ordinary Claude Desktop chat rather than Claude Code, attach the documentation files or add them to the project knowledge/context available in that workflow. Do not assume a normal chat session automatically reads local `CLAUDE.md` files.

## Important expectation

A technically continuous path can still look poor because disconnected image features must be joined by visible travel segments. This is a real artistic optimization problem, not something solved by putting multiple paths into one SVG element. The single-line engine must expose continuity and quality trade-offs instead of hiding them.
