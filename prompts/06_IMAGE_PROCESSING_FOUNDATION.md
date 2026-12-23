# Prompt 06 — Image Processing Foundation (Phase 2)

Start Phase 2 only after the user has explicitly approved Phase 1 completion.

Read all relevant project documents and inspect the current code. Implement image-processing building blocks as independent, testable functions. Do not attempt to produce finished artwork in this task.

Implement in this task only:
1. A documented normalized image representation.
2. Grayscale conversion.
3. Denoising with a justified baseline method.
4. Contrast normalization.
5. Configurable thresholding.
6. Canny edge detection.
7. Sobel gradient diagnostics.
8. Intermediate result previews or a developer-only way to inspect each output.

Keep each operation independently callable and configurable. Avoid blindly combining outputs. Ensure the UI remains responsive by using the established task execution architecture if processing can be slow.

Add tests using synthetic images with known properties, plus at least a small manual photo review. Record limitations and processing times. Do not implement contour-based vector generation, skeleton graph routing, or AI segmentation yet.

Run tests, update documentation/status, and stop.
