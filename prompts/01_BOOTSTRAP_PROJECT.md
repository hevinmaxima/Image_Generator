# Prompt 01 — Bootstrap the Python Project

Read the root `CLAUDE.md`, `docs/PROJECT_SPEC.md`, `docs/ARCHITECTURE.md`, `docs/DEVELOPMENT_PLAN.md`, `docs/DECISIONS.md`, and `docs/STATUS.md`. Review the completed environment audit before making changes.

Implement only the project bootstrap needed for Phase 1.

Tasks:
1. Create a clean, maintainable Python package structure based on `docs/ARCHITECTURE.md`.
2. Add `pyproject.toml` with project metadata, a supported Python version range based on verified dependency compatibility, runtime dependencies needed now, and development/test dependencies.
3. Add a `.gitignore` suitable for Python, virtual environments, IDE files, local caches, logs, generated exports, and private user images/projects. Do not ignore source documentation or tests.
4. Create the minimal application entry point and application startup module.
5. Configure basic structured logging.
6. Add a basic smoke test proving that the project imports and the app's non-visual startup components can be imported without launching the GUI.
7. Add a README section with exact Windows setup and run commands.
8. Update `docs/STATUS.md` and any changed architecture/decision documentation.

Rules:
- Do not implement image import, image viewer, zoom, pan, or generation algorithms yet.
- Do not install GPU or AI dependencies.
- Do not pin arbitrary versions without checking compatibility. Use bounded versions or a lock strategy appropriate to the chosen tooling.
- Do not create empty modules just to fill the proposed tree. Create only folders/files that have a purpose in this task.
- Do not overwrite user files without inspecting them first.

Verification:
- Give exact commands to create the virtual environment and install the project.
- Run the smoke tests if the environment permits.
- Report actual results and any installation issue.

Stop after bootstrap and wait for my next instruction.
