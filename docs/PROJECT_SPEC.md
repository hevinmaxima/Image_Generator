# Project Specification — LineArt Studio

## 1. Product definition

Build a professional local-first desktop application for Windows that transforms user-provided photographs into high-quality line-art illustrations. The application is an image-analysis and vector-geometry tool, not merely a grayscale or edge-detection filter.

The product has two independent output modes:

- **Single Continuous Line:** one connected drawing trajectory that can be drawn without lifting the pen.
- **Artistic Multi-Line:** multiple independent paths arranged into a coherent line illustration.

The same input image should be usable in either mode. Users should be able to adjust generation settings, inspect the result, and export SVG or PNG.

## 2. Goals

1. Produce artwork that remains recognizable as the source subject.
2. Provide a strict single-trajectory mode with verifiable continuity.
3. Provide an artistic multi-path mode with controllable detail and line density.
4. Keep core processing local and usable without cloud APIs.
5. Keep algorithms independently testable and replaceable.
6. Make SVG the primary editable output format.
7. Measure actual performance before choosing expensive hardware or adding GPU-only dependencies.

## 3. Non-goals for the first version

- Training a new foundation model.
- Requiring an RTX-class GPU.
- Requiring internet access at runtime.
- Delivering a full-featured vector illustration editor with manual node editing.
- Implementing every artistic style in the first milestone.
- Integrating SAM 2, SLDgen, Stable Diffusion, or other large models in the foundation phase.

## 4. Supported input and output

### Input
- JPG/JPEG, PNG, WebP, BMP.
- Correct EXIF orientation where available.
- Validate file type and handle unreadable/corrupt files gracefully.
- Never modify or overwrite the original image.
- Preserve source dimensions and metadata where practical, but use a configurable working resolution for initial processing.

### Output
- SVG: editable vector paths, explicit canvas dimensions/viewBox, configurable stroke color and width, optional white or transparent background.
- PNG: rendered raster output with configurable dimensions and white or transparent background when supported.
- Export must not silently change the generated geometry.

## 5. Main application workflow

1. User opens an image.
2. Application loads and displays the original image.
3. User chooses Single Continuous Line or Artistic Multi-Line.
4. User configures available settings.
5. User requests generation.
6. Application processes the image on a worker thread/task so the UI remains responsive.
7. User inspects the result and can compare it with the source.
8. User adjusts settings and regenerates.
9. User exports SVG or PNG and may save the project.

## 6. Main UI requirements

### Main window
- Standard desktop application window with sensible minimum dimensions.
- Menu/toolbar actions for Open, Save Project, Export, Undo/Redo when implemented, and Reset.
- Central workspace for source and generated previews.
- Settings panel for mode and generation parameters.
- Status/progress area for current processing stage, progress where measurable, elapsed time, and errors.

### Image viewer
- Fit-to-view and actual-size display.
- Zoom and pan.
- Clear indication of source versus generated output.
- No mutation of source image pixels.

### Settings
Settings should be represented by validated configuration models. Potential controls include:
- Generation mode.
- Detail level.
- Line density.
- Smoothness.
- Stroke width.
- Processing resolution.
- Background handling.
- Edge thresholds or style-specific controls.
Only expose controls that have a real effect in the implemented engine. Do not add decorative controls that do nothing.

## 7. Generation mode A — Single Continuous Line

### Definition
The output is one continuous route/trajectory. It may self-intersect, revisit a region, or contain loops, but the path cannot jump to a disconnected starting point without a connecting segment.

### SVG continuity rule
A compliant export must have one connected trajectory. For the primary single-line drawing element, use one SVG path with one initial `M` command and subsequent drawing commands such as `L`, `C`, `Q`, or `Z`; it must not contain a later `M` that starts a disconnected subpath. If additional decorative paths or background shapes are included, they must be explicitly separated from the single-line drawing layer and must not be counted as part of the claimed continuous drawing. The validator must inspect actual path commands, not only the number of `<path>` elements.

### Algorithm direction
Begin with a classical, CPU-compatible method:
1. Preprocess the image.
2. Extract selected edges or structural features.
3. Thin suitable binary structures to a skeleton.
4. Convert skeleton pixels to a graph.
5. Identify nodes, endpoints, junctions, and connected components.
6. Estimate meaningful traversal and candidate connector edges.
7. Account for odd-degree vertices and route coverage; simple nearest-neighbor linking is insufficient.
8. Optimize connector placement using geometric distance, tangent/direction compatibility, visual disruption, subject importance, and added path length.
9. Produce one route.
10. Smooth and simplify without breaking connectivity.
11. Validate the final route and report metrics.

### Required validation metadata
- `is_single_connected_path` (computed by validator, never asserted by engine without validation).
- Number of SVG subpaths/move commands.
- Number of connected components in source graph and final route representation where measurable.
- Total path length.
- Number of intersections/crossings when measurable.
- Number and estimated cost of connector segments.
- Validation errors/warnings.

### Quality warning
A connected path is not automatically attractive. Joining unrelated image components may create long visible connector lines. The engine must expose this trade-off. It must not fake continuity by exporting disconnected paths or silently discard difficult features.

## 8. Generation mode B — Artistic Multi-Line

Multiple independent paths are allowed. The aim is an intentional illustration, not a literal trace of every detected pixel edge.

Candidate strategies:

### Contour-based
- Detect edges and contours.
- Remove insignificant/noisy components using configurable thresholds.
- Simplify contours while preserving important corners.
- Fit curves where appropriate.
- Generate one or more SVG paths.

### Flow-field-based
- Estimate local image structure and preferred stroke directions.
- Seed strokes according to subject importance and desired density.
- Trace strokes along coherent directions.
- Stop at boundaries, low-importance regions, or configured maximum length.
- Remove redundant or excessive overlaps.

### Shading-based
- Convert tonal intensity into controlled line density.
- Support hatching and curved hatching initially; cross-hatching can be added later.
- Preserve clear hierarchy between outline and shading.

Only implement one strategy at a time and compare it against the same source-image test set.

## 9. Image processing capabilities

Candidate reusable operations:
- Grayscale conversion.
- Denoising / bilateral filtering.
- Contrast normalization.
- Adaptive thresholding.
- Canny edge detection.
- Sobel gradients.
- Contour extraction.
- Skeletonization/thinning.
- Distance transforms.
- Structure-tensor or other local orientation estimation.
- Saliency/importance maps.

Do not combine all detected features blindly. Every processing stage should be inspectable during development, preferably through optional debug previews.

## 10. Geometry requirements

Reusable geometry utilities should eventually support:
- Polyline measurement and resampling.
- Douglas-Peucker or comparable simplification.
- Cubic Bezier fitting.
- Curve smoothing.
- Curvature-aware point reduction.
- Intersection detection.
- Path length calculation.
- Continuity and SVG subpath validation.

Geometry must be represented independently from the UI and export implementation.

## 11. Project persistence

Use SQLite for project metadata and application history when persistence is implemented. Store references to image/output files rather than placing large images in database rows by default.

Persist:
- Project ID and name.
- Source image reference and basic metadata.
- Generation mode and settings.
- Generated geometry or sufficient reproducibility data.
- Export paths.
- Created/modified timestamps.

Define what happens when a source file is moved or deleted. Do not claim a project can be reproduced if its required source asset is unavailable.

## 12. Local-first and privacy requirements

- Core import, processing, preview, project, and export features must not send images to external services.
- Optional AI features must clearly identify which model runs locally and whether any network access is needed for initial model download.
- Do not add analytics or telemetry by default.
- Do not upload user images or generated work.

## 13. Performance expectations

The first version should run on a normal modern Windows PC using CPU-compatible algorithms. Start with a configurable working image size around 1024 pixels on the longest side, then benchmark and tune. This is an initial engineering default, not a permanent quality ceiling.

Measure:
- Processing time by stage.
- Peak or approximate RAM use where practical.
- GPU use if a GPU path exists.
- Number of output paths and points.
- SVG/PNG export time and file size.

Do not select expensive hardware before the implemented pipeline has been profiled on representative images.

## 14. Visual quality evaluation

Maintain a fixed evaluation set with varied subjects:
- Human portrait.
- Animal portrait.
- Architecture/building.
- Landscape or tree/plant.
- Object/product with clear structure.
- Busy image with cluttered background.

Compare outputs using:
- Subject recognizability.
- Preservation of distinctive features.
- Line cleanliness and smoothness.
- Detail hierarchy.
- Density balance.
- Unnecessary intersections/overlaps.
- For single-line: strict continuity and connector quality.

Record source image, settings, algorithm version, output, processing time, and reviewer notes. Do not rely on a single image to judge quality.

## 15. Acceptance standard

A feature is accepted only when:
- It meets the functional behavior defined for that feature.
- It has meaningful automated tests where applicable.
- Failure cases are handled and surfaced clearly.
- Its actual limitations are documented.
- It has been checked against representative images where visual output is involved.

Do not claim the application produces professional-quality art merely because it exports a valid SVG. Visual quality must be evaluated separately.
