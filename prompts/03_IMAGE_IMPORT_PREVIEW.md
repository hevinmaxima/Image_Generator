# Prompt 03 — Image Import and Preview

Read the project instructions and inspect existing code before editing.

Implement image importing and original-image preview only.

Supported formats: JPG/JPEG, PNG, WebP, BMP.

Requirements:
1. Add an Open Image action connected to a real file dialog.
2. Load images safely and validate unsupported/corrupt files.
3. Correct EXIF orientation when present.
4. Preserve the original source file; never overwrite it.
5. Convert the loaded image into a consistent internal representation suitable for later processing.
6. Display the image in the central workspace without distorting its aspect ratio.
7. Display useful metadata such as filename and dimensions.
8. Show actionable errors in the UI and log technical details.
9. Avoid loading the full-resolution image into multiple unnecessary copies. Be deliberate about memory use.
10. Keep image loading/normalization in `core/image/`, and UI display in `ui/`.

Do not implement generation, edge detection, segmentation, or export yet.

Tests:
- Valid test image loading.
- Supported extension handling.
- Invalid/corrupt image handling.
- EXIF orientation test where practical.
- Confirm source files are not modified.
- Confirm image aspect ratio is preserved in the viewer.

Run the tests and update `docs/STATUS.md`. Stop after this task.
