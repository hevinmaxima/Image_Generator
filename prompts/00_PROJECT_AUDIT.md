# Prompt 00 — Project and Environment Audit

Read `CLAUDE.md`, `README.md`, and all files in `docs/`. Also read `prompts/README.md`.

We are starting the LineArt Studio project. Before coding, inspect the current project folder and development environment.

Tasks:
1. Confirm the project root and list existing files. Do not overwrite or delete anything.
2. Identify operating system, available Python versions, Git availability, and relevant package/environment tools.
3. Confirm whether this session is Claude Code with terminal and project-file access. If not, explain what capabilities are unavailable.
4. Check whether an existing virtual environment or Python project already exists.
5. Identify any conflicts between the existing files and the project documentation.
6. Review the Phase 1 requirements and propose small implementation tasks in dependency order.
7. State which commands would be used to create and verify the environment, but do not run modifying commands yet.

Restrictions:
- Do not create, edit, install, delete, or rename anything during this audit.
- Do not implement any image-processing or line-art generation algorithms.
- Do not install PyTorch, CUDA, SAM 2, SLDgen, or other AI models.

Return:
- Environment summary.
- Existing repository summary.
- Issues or missing prerequisites.
- A concrete Phase 1 plan with expected files and tests.
- Any question that genuinely blocks progress.

Then stop and wait for my next instruction.
