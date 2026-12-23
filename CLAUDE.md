# LineArt Studio — Claude Project Instructions

## Mission
Build a local-first Windows desktop application that converts photographs into clean, attractive, editable vector line art. It must have two distinct modes: (1) genuinely single-continuous-line artwork and (2) artistic multi-line artwork.

## Read Before Work
- Read `README.md` for project orientation.
- Read `docs/PROJECT_SPEC.md` for product requirements.
- Read `docs/ARCHITECTURE.md` before changing module boundaries.
- Read `docs/DEVELOPMENT_PLAN.md` and `docs/STATUS.md` before starting a task.
- Read `docs/QUALITY_AND_TESTING.md` when implementing or reviewing algorithms.
- Use the relevant prompt in `prompts/` when following the planned sequence.

## Non-negotiable Product Requirements
1. Run locally. No cloud API or image upload is required for core features.
2. Support both Single Continuous Line and Artistic Multi-Line modes.
3. SVG is the primary editable output; PNG is also supported.
4. A single SVG `<path>` element is not proof of continuity. Single-line output must have exactly one connected drawing trajectory, with one initial move command and no later disconnected move commands/subpaths.
5. Do not silently label a disconnected result as single-line. Validate it and report failure or repair it.
6. Prioritize recognizable subjects, intentional composition, clean curves, and controlled detail over raw edge count.

## Engineering Rules
- Keep UI, application orchestration, image processing, geometry, engines, export, and persistence separate.
- Keep generation engines independent of the UI.
- Use typed data models and explicit interfaces.
- Avoid monolithic classes, circular dependencies, hidden global state, and unnecessary abstraction.
- Keep configuration in structured objects, not scattered hardcoded constants.
- Do not perform expensive processing on the UI thread.
- Keep CPU-compatible functionality as the baseline. GPU/AI support is optional and must be justified by measured need.
- Do not add a large model, CUDA dependency, or complex research repository during the foundation phase.
- Do not invent completed functionality. No fake buttons, placeholder algorithms presented as real, or tests that only assert trivial conditions.
- Handle errors with useful messages and structured logging.
- Preserve original input files; never overwrite them.

## Work Protocol
1. Inspect the existing repository and current status before editing.
2. Read the relevant documentation and prompt.
3. State the task scope, files expected to change, and verification plan.
4. Implement only the requested task. Do not jump to later phases.
5. Add or update meaningful tests.
6. Run the relevant tests and report the actual commands and results.
7. Update `docs/STATUS.md` and relevant documentation after meaningful progress.
8. Identify incomplete work, limitations, assumptions, and follow-up risks honestly.
9. Stop at the task boundary. Do not begin the next milestone without a new user instruction.

## Decision Discipline
- If a requirement is ambiguous, inspect this documentation and current code first. Ask one focused question only if implementation cannot proceed responsibly.
- If a requirement is technically impossible, contradictory, or likely to reduce output quality, explain the issue and propose the safest alternative before changing the specification.
- Do not change the architecture or selected technology without explaining the reason and recording a decision in `docs/DECISIONS.md`.

## Definition of Done
A task is complete only when its acceptance criteria are met, relevant tests have been run, the application behavior has been checked where practical, documentation/status has been updated, and known limitations are reported. A successful import or a generated file alone does not prove artistic quality or geometric correctness.
