# Prompt 15 — Windows Release Preparation

Only begin after the user approves a release candidate.

Review the actual implemented application and prepare a Windows release checklist.

Tasks:
1. Confirm fresh-environment installation steps.
2. Evaluate an appropriate Windows packaging method (for example, PyInstaller or another maintained option) based on the dependencies actually used.
3. Check included licenses and third-party notices.
4. Test image loading, generation, validation, export, and project reopening in a clean environment.
5. Check paths with spaces and non-ASCII characters.
6. Check behavior without internet access after installation, excluding explicitly documented optional model downloads.
7. Ensure logs and user projects are stored in appropriate writable locations, not inside a read-only installation directory.
8. Document known limitations and minimum/recommended hardware based on real benchmarks.
9. Do not claim broad Windows compatibility without testing on target systems.

Do not create an installer or release artifact until the clean-environment tests pass. Update README, status, and dependency/license documentation. Report failures honestly and stop.
