# Prompt 08 — Multi-Line Flow and Shading Extensions

Only begin after the contour engine has been reviewed and approved.

Extend the Artistic Multi-Line mode with separately selectable strategies. Do not destabilize the existing contour engine.

Part A — Flow-field strokes:
- Estimate local orientation from image structure.
- Seed strokes using a controllable density/importance policy.
- Trace directionally coherent curves with configurable length and stopping conditions.
- Reduce redundant overlap and avoid excessive clutter.

Part B — Shading strokes:
- Map tone to line density.
- Implement a controlled hatching baseline.
- Add curved hatching only if it can be generated coherently from local structure.
- Treat cross-hatching as a separate optional extension, not an automatic overlay everywhere.

Each strategy must expose only controls that actually work. Keep outputs reproducible where practical. Add synthetic tests and visual comparisons using the fixed evaluation set. Report failure cases. Do not implement the single-line engine or AI integrations. Update docs/status and stop.
