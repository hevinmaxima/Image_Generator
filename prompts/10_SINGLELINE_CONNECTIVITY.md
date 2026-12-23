# Prompt 10 — Single-Line Connectivity and Route Planning

Only begin after the graph representation has been reviewed.

Implement a first route-planning algorithm for the Single Continuous Line mode.

Requirements:
- Understand that an Eulerian trail exists only when a connected undirected graph has zero or two odd-degree vertices. Arbitrary image skeletons usually do not satisfy this.
- For graphs with more odd-degree vertices, evaluate an explicit graph-augmentation/edge-duplication strategy or a documented alternative route formulation.
- Candidate connector costs must consider more than distance: include direction/tangent compatibility, added length, visual disruption, and subject importance where available.
- Use a deterministic and testable strategy for a fixed configuration.
- Preserve the route as one ordered trajectory.
- Report how much connector travel was added and where.
- Handle disconnected components explicitly; do not pretend they were naturally connected.

Create tests for graphs with zero, two, and more than two odd-degree vertices, plus disconnected components. If the route must make visually poor compromises, return warnings/quality metrics rather than concealing them.

Do not yet add advanced AI optimization. Update status and stop.
