# Prompt 07 — First Multi-Line Contour Engine (Phase 3)

Only begin after Phase 2 has been reviewed and approved.

Implement the first real Artistic Multi-Line generation path using contours. Keep the engine independent of the UI and return the shared `LineArtResult` structure.

Scope:
1. Extract contours from selected preprocessing output.
2. Filter noise using explicit configurable criteria.
3. Simplify points while preserving important shape structure.
4. Convert contours into geometry objects.
5. Fit smooth curves only where this improves shape quality and does not cause excessive deviation.
6. Render preview from generated geometry.
7. Provide real controls for detail and minimum contour size where implemented.

Requirements:
- Do not claim the output is a finished professional illustration; it is the first contour-based baseline.
- Do not use a raster edge image as the final vector output.
- Avoid thousands of tiny noisy paths.
- Add synthetic tests for rectangles, circles, and simple shapes.
- Add at least a basic set of photo-based visual comparisons.
- Ensure the output is valid SVG geometry internally, even if final export work is scheduled separately.

Do not implement flow-field, hatching, single-line generation, AI models, or project history in this task. Test, update status, and stop.
