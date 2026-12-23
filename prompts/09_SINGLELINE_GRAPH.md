# Prompt 09 — Single-Line Skeleton Graph Foundation

Only begin after the user approves the Phase 4 graph milestone.

Build the graph representation and diagnostics for the Single Continuous Line engine. Do not yet claim to produce a final route.

Tasks:
1. Select an appropriate structural/skeleton input from existing image-processing stages.
2. Thin the binary structure if needed, using a tested method.
3. Convert skeleton pixels into a graph representation.
4. Classify endpoints, junctions, and ordinary chain points.
5. Find connected components.
6. Compute node degrees and identify odd-degree vertices.
7. Provide debug visualization of graph nodes, edges, and components.
8. Add synthetic graph tests: line, T-junction, loop, disconnected segments, and multi-branch structure.

Do not use nearest-neighbor links to claim a continuous drawing. Do not yet implement connector optimization or final SVG generation. Explain any limitations in graph extraction and update status. Stop.
