# Prompt 13 — Visual Quality and Performance Benchmarking

Review the existing system and the fixed evaluation set. Do not add a new generation algorithm until the baseline has been measured.

Build a repeatable benchmark process recording:
- Input image identifier and dimensions.
- Engine/version and configuration.
- Stage-by-stage processing time.
- Total time.
- Approximate RAM use where feasible.
- GPU use only if a GPU path exists.
- Path count, point count, intersections where measurable, connector length, and SVG size.
- Single-line validator result.
- Human reviewer notes on recognizability, detail, smoothness, density, and composition.

Compare representative portrait, animal, architecture, landscape, object, and cluttered-background images. Do not commit private/copyrighted images without permission.

Identify actual bottlenecks before suggesting hardware or algorithm changes. Separate CPU limitations, memory limitations, GPU opportunities, and algorithmic quality issues. Update documentation and status. Stop with a benchmark report and prioritized recommendations.
