# Prompt 02 — Build the PySide6 Main Window

Read `CLAUDE.md` and the relevant project documents. Inspect the current implementation before editing.

Implement only the Phase 1 main-window shell.

Requirements:
- Create a PySide6 main window with a sensible title and minimum size.
- Add a top toolbar/menu area with Open, Save Project, Export, and Reset actions only where their state is clearly disabled or connected to a real implemented action. Do not make fake buttons appear functional.
- Create a central workspace reserved for source/generated previews.
- Create a settings panel placeholder that clearly indicates generation controls are not implemented yet.
- Create a bottom status area for messages and future processing progress.
- Use layouts and size policies so the window resizes correctly.
- Keep UI files under `ui/`; keep application orchestration out of widgets.
- Do not add processing algorithms or generation controls that do not work.

Quality requirements:
- Use readable, maintainable PySide6 code.
- Avoid giant main-window classes; extract widgets only when that makes responsibilities clearer.
- Ensure closing the window exits cleanly.

Tests/checks:
- Add a basic GUI smoke test if the selected environment supports headless Qt testing. If not, provide a clear manual verification checklist and explain the limitation.
- Run available tests.
- Update `docs/STATUS.md`.

Stop after the main-window shell is complete.
