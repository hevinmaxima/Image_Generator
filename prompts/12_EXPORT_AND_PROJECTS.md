# Prompt 12 — SVG/PNG Export and Project Persistence

Only begin after the relevant generation mode has a validated geometry result.

Implement export and persistence as separate services.

SVG:
- Export the canonical geometry without modifying it.
- Set a correct viewBox and canvas dimensions.
- Preserve stroke styling and layers.
- Enforce strict continuity validation for single-line mode.
- Return useful errors for invalid geometry or write failures.

PNG:
- Render from the same canonical vector geometry so SVG and PNG correspond.
- Support configurable output dimensions.
- Support white background and transparent background where renderer compatibility allows.

Projects:
- Store project metadata and settings in SQLite or a justified simple alternative.
- Keep large source/output images as files rather than database blobs by default.
- Define missing/moved source-file behavior.
- Save enough settings and result data to reopen the project honestly; do not claim full reproducibility if required assets are missing.

Add tests for valid SVG, invalid single-line SVG, PNG output dimensions, export failures, project save/reopen, and missing source files. Verify renderer/library compatibility on Windows. Update docs/status and stop.
