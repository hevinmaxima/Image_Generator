# Claude Prompt Sequence

## How to use these prompts

- Open Claude Code at the `LineArtStudio` project root so the root `CLAUDE.md` is loaded.
- Paste only one numbered prompt at a time.
- Review Claude's findings and code before moving to the next prompt.
- Do not paste all prompts together.
- Do not let Claude skip phase gates or implement future phases early.
- If Claude makes a wrong assumption, correct it before continuing.

## Recommended order

### Phase 0 — Audit
1. `00_PROJECT_AUDIT.md` — inspect environment and repository; no code edits.

### Phase 1 — Desktop foundation
2. `01_BOOTSTRAP_PROJECT.md` — project skeleton, environment instructions, packaging, smoke tests.
3. `02_MAIN_WINDOW.md` — basic PySide6 main window and responsive layout.
4. `03_IMAGE_IMPORT_PREVIEW.md` — load and display supported image formats safely.
5. `04_ZOOM_PAN.md` — fit-to-view, zoom, and pan.
6. `05_PHASE1_REVIEW.md` — test, review, document, and stop at Phase 1 gate.

### Phase 2 — Image processing
7. `06_IMAGE_PROCESSING_FOUNDATION.md` — preprocessing and intermediate diagnostics only.

### Phase 3 — Multi-line engine
8. `07_MULTILINE_CONTOURS.md` — first contour-based engine.
9. `08_MULTILINE_FLOW_AND_SHADING.md` — flow-field and shading features as separate additions.

### Phase 4 — Single-line engine
10. `09_SINGLELINE_GRAPH.md` — skeleton graph and graph diagnostics.
11. `10_SINGLELINE_CONNECTIVITY.md` — connector planning and route construction.
12. `11_SINGLELINE_VALIDATION_AND_SMOOTHING.md` — strict continuity validation and geometry quality.

### Phase 5–7 — Quality and release
13. `12_EXPORT_AND_PROJECTS.md` — validated SVG/PNG export and project persistence.
14. `13_QUALITY_BENCHMARKING.md` — visual quality, performance, and hardware profiling.
15. `14_OPTIONAL_AI_RESEARCH.md` — investigate optional AI methods without destabilizing the core app.
16. `15_RELEASE_PREPARATION.md` — packaging and release checks.

These prompts are task instructions, not permission to ignore the project specification. Claude must inspect the actual repository and adapt safely to its current state.
