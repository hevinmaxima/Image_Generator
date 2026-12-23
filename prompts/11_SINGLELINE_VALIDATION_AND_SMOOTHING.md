# Prompt 11 — Single-Line Continuity Validation and Smoothing

Only begin after route planning has produced ordered trajectories.

Implement:
1. Geometry conversion into the shared path representation.
2. Curve smoothing and simplification that preserve a single connected route.
3. Validation of finite coordinates and valid geometry.
4. Strict SVG subpath validation for the primary single-line drawing path.
5. Detection of later `M` commands that create disconnected subpaths.
6. Metrics for path length, intersections where feasible, connector length, and point count.
7. Clear success, warning, and failure states.

Rules:
- Do not rely only on counting SVG path elements.
- Do not let smoothing create breaks or reorder route points.
- Do not silently remove difficult image features to obtain a passing result.
- A failed continuity check must block a successful single-line export.
- Keep decorative elements separate from the primary drawing trajectory and identify them as such.

Add robust unit tests including loops, self-crossings, a disconnected SVG path encoded in one element, and a valid one-move trajectory. Test SVG parsing, not just string matching, where feasible. Update docs/status and stop.
