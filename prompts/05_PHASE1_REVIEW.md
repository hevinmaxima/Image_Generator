# Prompt 05 — Phase 1 Review and Gate

Perform a review of the entire Phase 1 foundation. Read the project requirements and inspect the actual implementation; do not assume previous tasks were correct.

Review:
1. Project layout and dependency boundaries.
2. Python packaging and clean setup instructions.
3. App startup and shutdown.
4. Main-window resizing and layout behavior.
5. Image loading for JPG, PNG, WebP, and BMP.
6. EXIF orientation and invalid-file behavior.
7. Aspect ratio preservation.
8. Fit-to-view, actual-size, zoom, pan, and reset.
9. UI responsiveness and memory handling for large images.
10. Logging and user-facing errors.
11. Test usefulness and actual test results.

Run the complete available test suite. Fix clear Phase 1 defects, but do not add image-processing or generation features.

Manually verify the UI if possible. If you cannot run a GUI in the current environment, clearly separate automated checks from unverified manual checks.

Update:
- `docs/STATUS.md`.
- `README.md` setup/run instructions if needed.
- `docs/ARCHITECTURE.md` or `docs/DECISIONS.md` if implementation forced a material change.

Return a Phase 1 report with completed acceptance criteria, test commands/results, manual checks, known limitations, and whether the Phase 1 exit criteria are met. Do not start Phase 2. Wait for my approval.
