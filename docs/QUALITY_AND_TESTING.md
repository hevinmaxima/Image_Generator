# Quality and Testing Strategy

## 1. Two separate quality dimensions

Do not confuse technical validity with visual quality.

- **Technical validity:** correct file formats, correct geometry structure, no invalid coordinates, valid SVG, real continuity in single-line mode.
- **Artistic quality:** recognizability, composition, detail hierarchy, clean curves, balanced density, and visually acceptable connectors.

A passing unit test cannot prove artistic quality. Visual outputs must also be reviewed.

## 2. Single-line acceptance checks

Automated checks should verify:
- The drawing trajectory has a valid starting point.
- There is exactly one connected drawing subpath.
- No later move command begins a disconnected subpath in the primary single-line path.
- All coordinates are finite and within an expected canvas range (with a documented tolerance if needed).
- There are no unintended zero-length or malformed segments.
- Reported path length is finite and non-negative.
- The engine does not report success when validation fails.

A one-element SVG containing multiple `M` commands is a failure for strict single-line mode.

Add synthetic test cases:
- One simple connected line.
- A loop.
- A self-crossing path.
- Two disconnected shapes requiring a connector.
- A graph with multiple odd-degree nodes.
- An empty image/no detected structure.

The tests must cover both valid output and expected failure/warning states.

## 3. Multi-line acceptance checks

Automated checks should verify:
- SVG parses successfully.
- Coordinates are finite.
- Paths are within canvas bounds or deliberately clipped.
- Path count and point count remain within configured safety limits.
- Empty/no-feature inputs return a clear result rather than crashing.

Visual review should evaluate:
- Subject recognizability.
- Preservation of major features.
- Noise removal.
- Line smoothness.
- Line density distribution.
- Unwanted overlap and clutter.
- Visual balance between outlines and shading.

## 4. Fixed evaluation image set

Create a local, user-controlled evaluation set containing varied examples:
1. Human portrait.
2. Animal portrait.
3. Building/architecture.
4. Landscape/tree.
5. Product/object.
6. Busy scene with a complex background.

Use images the user has permission to process. Record image identity/path and a short description. Do not commit copyrighted/private photographs to the repository without permission.

For each run record:
- Input identifier.
- Engine and algorithm version.
- Configuration values.
- Processing time by stage when available.
- Path count and point count.
- SVG file size.
- Validation report.
- Human quality notes.

## 5. Regression tests

When an algorithm change improves one sample but damages another, retain the previous sample and compare both. Save representative expected metrics or approved render images where practical. Avoid brittle exact-pixel tests for intentionally variable artistic output.

## 6. Performance tests

Benchmark at multiple image dimensions, for example 512, 1024, and 2048 pixels on the longest side when practical. Measure processing time and approximate memory use. Run on the current user's hardware before making a hardware purchase recommendation.

Do not optimize based on speculation. Profile first.

## 7. Failure behavior

- Invalid or unsupported image: show a useful message.
- No detected features: return an explicit empty/low-confidence result.
- Generation cancelled: clean up worker/task state.
- Invalid geometry: prevent export and report validation details.
- SVG export failure: preserve result and show error.
- Single-line route quality is poor: report warning/score; do not silently switch modes.
