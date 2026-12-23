# Prompt 04 — Image Viewer Zoom and Pan

Inspect the existing image viewer and project instructions before editing.

Implement viewer navigation only:
- Fit image to available view.
- Actual-size (100%) view.
- Zoom in and out.
- Mouse-wheel zoom where appropriate.
- Pan by dragging when zoomed in.
- Maintain image aspect ratio.
- Keep zoom centered around the cursor or viewport center where practical.
- Add a reset-view action.
- Avoid unbounded memory copies when zooming.
- Ensure the viewer responds correctly when the window is resized or a new image is loaded.

Do not implement line-art generation or unrelated UI features.

Add meaningful tests for coordinate/scale math where possible, plus a manual GUI test checklist. Run the tests and update `docs/STATUS.md`.

Stop after zoom/pan is implemented.
