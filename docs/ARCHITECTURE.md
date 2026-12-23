# Architecture — LineArt Studio

## 1. Architectural principles

- Modular monolith initially: one desktop application, clear internal modules.
- UI is a client of application services, not the owner of image algorithms.
- Engines operate on typed inputs/configuration and return typed results.
- Geometry is independent of PySide6 widgets and SVG serialization.
- Keep CPU implementation as the baseline; isolate optional GPU/AI integrations.
- Prefer simple, explicit interfaces over premature abstraction.

## 2. Proposed source layout

```text
LineArtStudio/
├── main.py
├── pyproject.toml
├── README.md
├── CLAUDE.md
├── app/
│   ├── application.py
│   ├── app_controller.py
│   ├── config.py
│   ├── logging_config.py
│   └── events.py
├── ui/
│   ├── main_window.py
│   ├── panels/
│   ├── widgets/
│   └── styles/
├── core/
│   ├── models/
│   ├── image/
│   ├── engines/
│   │   ├── base_engine.py
│   │   ├── single_line/
│   │   └── multi_line/
│   ├── geometry/
│   ├── exporters/
│   └── storage/
├── tools/            (developer tools, not packaged)
├── tests/
├── docs/
└── prompts/
```

The exact folder structure may evolve as implementation provides evidence. Record material changes in `DECISIONS.md` before broad refactoring.

## 3. Layer responsibilities

### UI (`ui/`)
- PySide6 windows, panels, dialogs, image viewers, and visual controls.
- Displays state supplied by application services.
- Sends user actions to the application controller.
- Does not import or manipulate engine internals directly.

### Application (`app/`)
- Coordinates workflows: open image, configure generation, start/cancel jobs, export, save project.
- Selects the requested engine and calls it through a stable interface.
- Owns task lifecycle and communicates progress/results/errors to the UI.
- Avoids embedding computer-vision algorithms.

### Models (`core/models/`)
Suggested conceptual data contracts:

`ImageDocument`
- image array or controlled image reference
- width, height, color mode
- source path and source metadata

`GenerationConfig`
- mode (`single_line` or `multi_line`)
- working resolution
- detail, density, smoothness, stroke width
- algorithm-specific settings in validated sub-configurations

`PathData`
- ordered geometric segments or points
- closed/open state
- stroke properties
- semantic role/layer name

`LineArtResult`
- canvas dimensions
- paths/layers
- generation mode
- engine/version metadata
- processing metrics
- validation report

Prefer immutable or carefully controlled data objects for results. Use NumPy arrays only at image-processing boundaries; avoid passing mutable image arrays through unrelated UI modules.

### Image (`core/image/`)
- Image loading and normalization.
- Preprocessing.
- Feature extraction.
- `normalize_image` turns an `ImageDocument` into a `NormalizedImage` (opaque RGB at working resolution), the common input of all processing. `operations.py` holds independent functions with one validated settings class each; callers choose the order.
- `find_outlines` traces edges and selects the lines worth drawing. Edges come from brightness and, optionally, color. `measure_importance` uses the area marked by the user, or estimates where the subject is. Both modes use them, controlled by `EmphasisConfig`.
- Optional segmentation interface.
- No dependency on UI widgets or exporters.

### Engines (`core/engines/`)
Common conceptual interface:

`BaseLineArtEngine.generate(image_document, generation_config, progress_callback=None) -> LineArtResult`

The multi-line engine is the function `generate_multi_line(document, config) -> LineArtResult`. It runs independent strategies (contours, flow lines, hatching), each with its own configuration, and stacks their layers. `core/engines/generate.py` is the shared entry point: `generate_line_art(document, config)` picks the engine by the type of the configuration. Engines report expected problems with `GenerationError`, whose message is shown to the user. Generated coordinates are in source-image pixels.

The exact typing/signature should be selected during implementation and documented. Engines should be deterministic when their algorithms and random seeds allow it.

`SingleLineEngine`
- Graph construction, route planning, connector selection, smoothing, and continuity-specific validation input.
- Implemented so far: `skeleton_graph.py`, which turns thinned outlines into nodes, edges, and components. It never adds connections that are not in the image. `route_planner.py` turns the graph into a `RoutePlan`: one ordered trajectory whose sections are marked as drawn, retraced, or added connector. It uses `connectors.py` (cost of new lines), `parity.py` (which lines to repeat or add), and `trail.py` (drawing order). `route_geometry.py` fits curves without changing order or connections. `validation.py` checks the finished drawing, including the SVG path data that would be written, with the parser in `core/exporters/svg_parser.py`. A drawing that fails is never returned. Exporters must run the same check again. In a single-line result, the layer `single_line` is the claimed line; any other layer is decoration.

`MultiLineEngine`
- Contours, flow lines, shading strokes, and multi-path composition.

Do not couple the two engines through inheritance beyond a small shared interface. They may share preprocessing and geometry utilities.

### Geometry (`core/geometry/`)
- Polyline and curve representations.
- Simplification and resampling.
- Bezier fitting.
- Intersections and path metrics.
- Structural validation.
- No PySide6 or database dependency.

### Exporters (`core/exporters/`)
- Convert validated `LineArtResult` geometry into SVG/PNG.
- Do not regenerate or mutate geometry during export.
- `LineStyle` (thickness, color, brush effect) is applied when lines are displayed or exported. It never changes the `LineArtResult`. `core/geometry/brush.py` gives strokes their varying width for the preview, SVG, and PNG alike.
- SVG exporter must enforce mode-specific structural rules.
- PNG exporter should render from the same vector result so both exports remain consistent.
- `export.py` is the service: it validates, renders, and writes. Files are written under a temporary name and then moved into place (`core/files.py`), so a failure never damages an existing file.

### Storage (`core/storage/`)
- SQLite project metadata and settings persistence. Each project is one `.lineart` file, checked completely when opened.
- `app/projects.py` opens a project together with its source image. The image is only used if its SHA-256 checksum still matches. Otherwise the saved drawing can be viewed and exported, but nothing new can be generated.
- File references and project manifests.
- No UI dependency.

## 4. Dependency direction

Preferred direction:

`ui -> app -> core interfaces/models -> image/engines/geometry/exporters/storage`

`main.py` is the composition root: it passes the main window to `app.application.run`, so `app` does not import `ui`.

Core algorithms must not import the UI or application controller. Avoid circular imports. If progress reporting is needed, use a small callback/protocol or task event abstraction rather than making engines depend on Qt.

## 5. Concurrency

- Image processing must not block the Qt UI thread.
- Select a suitable worker mechanism after checking the workload: Qt worker thread, process pool, or another appropriate approach.
- Image loading and generation share one worker thread in `AppController`; results return to the UI thread through a queued Qt signal, and results of superseded requests are discarded.
- Do not pass live QWidget instances into worker code.
- Define cancellation and error propagation behavior.
- Keep progress updates thread-safe.
- Do not add complicated concurrency before a measurable need exists.

## 6. Error handling and logging

- Use domain-specific exceptions where they improve clarity.
- Catch errors at application boundaries and show concise actionable messages.
- Preserve detailed stack traces in logs. `app.application.run` also logs unhandled errors, including those raised in Qt slots.
- Never silently fall back from single-line to multi-line output.
- Never silently skip failed features or exports.
- Processing stages are marked with `core.timing.stage`. Times are only recorded inside `record_stages`, which the benchmark uses.

## 7. Testing boundaries

- Unit-test pure geometry and image-processing functions.
- Test engine contracts with small synthetic images.
- Test SVG structure by parsing commands and subpaths.
- Test application workflows separately from algorithm internals.
- Add GUI tests only where they provide meaningful coverage and can run reliably in the selected environment.

## 8. Proposed technology choices (provisional)

- Python 3.14 for development; supported range 3.12 to 3.14 (see ADR-002).
- PySide6 for desktop UI.
- OpenCV, NumPy, SciPy, scikit-image, Pillow for image processing.
- Pytest for testing.
- SVG generation via a maintained Python SVG library or carefully validated direct serialization.
- CairoSVG or another suitable renderer for PNG export after verifying platform compatibility.
- Shapely only where its geometry operations are needed; do not add it just because it is listed here.
- SQLite via Python standard library unless a real need for an ORM appears.

No AI/GPU package is required for Phase 1.
