# Prompt 14 — Evaluate Optional AI and Research Integrations

Do not install or integrate anything immediately. This is a research and decision task first.

Evaluate optional approaches that may improve subject selection or artistic generation, including suitable local segmentation models and research single-line generation methods such as SLDgen.

For each candidate, verify using current primary sources:
- Repository and paper status.
- License and commercial-use restrictions.
- Supported operating systems and Python/CUDA/PyTorch versions.
- Model/checkpoint access requirements.
- VRAM, system RAM, and storage requirements.
- Whether runtime is fully offline after setup.
- Input/output compatibility with our engine interface.
- Maintenance activity and known issues.
- Measured or documented benefit over our classical baseline.

Do not fabricate hardware requirements. Cite official repository/paper/docs in the research report. Recommend integration only if expected quality benefit justifies dependency and hardware cost. Keep the core application working without the optional component. Record accepted/rejected decisions in `docs/DECISIONS.md`. Stop before implementation unless explicitly instructed.
