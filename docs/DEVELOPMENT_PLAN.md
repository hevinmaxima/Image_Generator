# Development Plan — LineArt Studio

## Working method

Build one small, verifiable task at a time. The coding agent must not implement an entire phase in one uncontrolled change. At the end of each task, run checks, update `STATUS.md`, report limitations, and stop.

## Phase 0 — Repository and environment audit

- Confirm operating system, Python installation, Git availability, and project root.
- Inspect existing files before changing anything.
- Confirm whether Claude is running in Claude Code with access to the project folder.
- Review all project documents.
- No source-code changes in this phase.

Exit criteria: environment report and a task-sized implementation plan.

## Phase 1 — Desktop foundation

### 1.1 Bootstrap
- Establish Python project metadata and supported Python range.
- Create minimal package structure.
- Create virtual environment instructions.
- Add dependency groups sensibly (core, development; optional AI later).
- Configure logging and basic application startup.
- Add a minimal smoke test.

### 1.2 Main window shell
- Create PySide6 main window.
- Build toolbar, workspace, settings placeholder panel, and status area.
- Use layouts that resize correctly.
- Do not add nonfunctional controls that appear implemented.

### 1.3 Image loading and preview
- Add image-open dialog for supported formats.
- Correct EXIF orientation.
- Validate errors.
- Display original image and basic metadata.
- Keep original data unmodified.

### 1.4 Viewer interaction
- Implement fit-to-view, zoom, and pan.
- Preserve cursor-relative zoom where practical.
- Avoid image distortion; maintain aspect ratio.

### 1.5 Foundation review
- Run automated tests.
- Manually verify loading, resizing, high-resolution image handling, and error cases.
- Review UI responsiveness and architecture.
- Update docs/status.

Phase 1 exit criteria: a working desktop app that opens and displays images with zoom/pan. No line-art generation is required yet.

## Phase 2 — Image-processing foundation

- Implement normalized image representation.
- Add grayscale, denoise, contrast, and threshold operations.
- Add Canny and Sobel diagnostics.
- Add contour extraction and skeletonization as separate functions.
- Provide developer/debug previews for intermediate stages.
- Add synthetic image tests and representative photo checks.

Exit criteria: stable, inspectable intermediate outputs and unit tests. Do not yet claim finished artistic generation.

## Phase 3 — Multi-line engine

Implement in small substeps:
1. Contour extraction and filtering.
2. Polyline simplification.
3. Curve fitting and SVG generation.
4. Style/detail/density configuration.
5. Flow-field stroke generation.
6. Shading/hatching strategy.
7. Visual comparison and performance evaluation.

Exit criteria: multi-line results that are visually reviewed across the evaluation image set, with working SVG and PNG export.

## Phase 4 — Single-line engine

Implement in small substeps:
1. Skeleton graph representation.
2. Pixel-to-graph conversion and node classification.
3. Connected component and odd-degree analysis.
4. Candidate connector generation and cost functions.
5. Route construction / graph augmentation.
6. Continuous trajectory creation.
7. Curve smoothing that preserves connectivity.
8. SVG subpath validator.
9. Connector/intersection quality metrics.
10. Visual comparisons across evaluation images.

Do not assume an Eulerian traversal exists for arbitrary skeleton graphs. Graphs with more than two odd-degree vertices require augmentation or an alternative route-planning formulation. Document the quality trade-offs.

Exit criteria: validated one-trajectory output for supported cases, honest failure/warning behavior for poor cases, and visual review. Do not claim perfect one-line conversion for every photograph.

## Phase 5 — Quality and usability

- Subject-aware feature importance.
- Background/foreground handling where useful.
- Better presets and parameter controls.
- Before/after comparison.
- Repeatable evaluation and user feedback loop.
- Save generation settings and result history.

Exit criteria: improved quality supported by recorded comparisons rather than subjective claims alone.

## Phase 6 — Optional AI and acceleration

Evaluate optional integrations only after baseline metrics exist:
- Foreground segmentation such as SAM 2.
- Local learned image understanding.
- Research single-line generation methods such as SLDgen.
- GPU acceleration for proven bottlenecks.

Before adoption, check current repository status, installation compatibility, licensing, model access, VRAM/RAM needs, offline behavior, and integration complexity. Keep the core app usable without these components.

Exit criteria: measured improvement that justifies the dependency and hardware cost.

## Phase 7 — Production readiness

- Project save/reopen.
- Undo/redo where supported by the workflow.
- Robust exports and failure handling.
- Packaging for Windows.
- Dependency/license review.
- Performance profiling on representative machines.
- User documentation and release checklist.

## Phase gate rule

Do not start the next phase merely because the previous code compiles. Each phase must meet its explicit exit criteria and be reviewed by the user.
