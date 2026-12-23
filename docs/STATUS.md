# Project Status

**Project:** LineArt Studio  
**Current phase:** Phase 3 approved; Phase 4 graph foundation implemented, awaiting user review  
**Last updated:** 2026-12-23

## Completed
- Product concept defined.
- Single Continuous Line and Artistic Multi-Line modes specified.
- Initial architecture and technology direction documented.
- Development phases and quality/testing requirements documented.
- Claude prompt sequence prepared.
- Phase 0 environment audit.
- Phase 1.1 bootstrap: packaging, lockfile, startup module, and logging.
- Phase 1.2 main window shell: menus, toolbar, preview workspace, settings placeholder, and status area, with headless GUI tests.
- Phase 1.3 image import and preview: background loading, EXIF orientation, 8-bit RGB/RGBA normalization, error messages, and a fitted preview. Checked manually by the user.
- Phase 1.4 viewer navigation: fit, actual size, cursor-centered wheel zoom, drag to pan, and reset view.
- Phase 1.5 review: fixed images rejected because of damaged EXIF data, UI errors missing from the log, and window freezes with very large images; added dependency-boundary tests. Automated suite: 60 tests passing on Python 3.12, 3.13, and 3.14.
- Phase 2 foundation (Prompt 06): normalized image, grayscale, denoising, contrast, thresholds, Canny, Sobel, and the `tools.inspect_stages` preview tool.
- Phase 3 contour engine (Prompt 07): edge tracing, length filter, curve fitting, geometry validation, SVG path data, a Generate button with detail and minimum-length controls, and linked previews.
- Phase 3 flow lines and hatching (Prompt 08): style selector, density, stroke length, angle, optional cross-hatching, and optional outlines on top. Automated suite: 191 tests passing on Python 3.14.
- Phase 4 graph foundation (Prompt 09): topology-preserving thinning, skeleton graph with node kinds, degrees, odd nodes, and components, and the `tools.inspect_graph` diagnostic. No route is planned yet. Automated suite: 218 tests passing on Python 3.14.

### Phase 2 measurements
Median of 7 runs from a 24-megapixel image on an Intel i7-6700, for all stages together: 40 ms at 512 px, 43 ms at 1024 px, 80 ms at 2048 px. Loading the file is not included.

### Phase 2 photo review
Default settings on four scikit-image sample photos (portrait, cat, coffee cup, rocket at dusk), all 451 to 640 px wide:
- Canny gives clean, recognizable outlines for the portrait, cup, and rocket.
- Fur and wood grain become many short edges; contour filtering will have to deal with them.
- Denoising removes thin, low-contrast structures, such as part of a lattice tower and some whiskers.
- Otsu fails under uneven lighting; the adaptive threshold copes better but adds specks in textured areas.

### Phase 3 contour review
Compared on scikit-image sample photos (portrait, cat, cup, rocket, motorcycle) at several detail and length settings. This is a first baseline, not a finished illustration.
- Large shapes are recognizable with smooth, single strokes; the motorcycle, cup, and portrait work best.
- Fur, wood grain, and foliage remain cluttered. A minimum length of 5 % removes much of it but also loses real detail.
- Faces are harsh: small features such as eyes are incomplete, and soft shading can appear as hard lines.
- Outlines have gaps where the source edge is faint, and all lines have the same width.
- Generation took 0.1 to 0.8 s for these photos (up to 741 px wide) and about 3 s for an extremely textured 36-megapixel image.

### Phase 3 flow and hatching review
Compared on five scikit-image sample photos (portrait, cat, cup, rocket, motorcycle); the cat was not re-rendered after the final flow tuning.
- Both strategies add depth that contours alone lack. Flow lines suit rounded objects; hatching separates light and dark clearly.
- Dark or evenly toned backgrounds fill with strokes that compete with the subject, as in the rocket photo. There is no subject detection.
- Flow lines form small whirls in lattice-like or finely textured areas, and wander over irregular texture.
- Fine facial features come from the contours; neither shading strategy draws them well.
- All strokes of a layer have the same width.
- With default density, flow lines took about 2 to 3.5 s and hatching under 1 s, including outlines. Maximum-density flow lines on an extremely textured image took about 7 s.

### Phase 4 graph measurements
Default detail on five scikit-image sample photos:

| Photo | Components | Components of at least 2 % of the image size | Their share of the line length | Odd nodes in them |
|---|---|---|---|---|
| Portrait | 266 | 185 | 98 % | 894 |
| Coffee cup | 458 | 189 | 93 % | 1254 |
| Motorcycle | 614 | 329 | 95 % | 2034 |
| Cat | 139 | 114 | 98 % | 544 |
| Rocket | 210 | 102 | 96 % | 884 |

- No photo is close to having a natural single route: each needs well over a hundred connections and many repeated or added stretches. A simpler input with fewer, more important lines will be needed for attractive results.
- About a quarter to two fifths of all edges are spurs shorter than 5 pixels. They add odd nodes but hardly any visible detail. The graph keeps and reports them; a later step must decide about them openly.
- Gaps in Canny edges split outlines that look continuous in the photo.
- Thinning took 50 to 240 ms and graph construction 120 to 410 ms, with other work running at the same time.

## In progress
- None.

## Not started
- Single-line route planning, validation, and smoothing (Prompts 10 and 11).
- Export and project persistence.

## Current limitations
- Generation cannot be cancelled; opening another image discards its result.
- The photo review did not include high-resolution photos, landscapes, or buildings.
- Save Project, Export, and Reset are visible but disabled until implemented.
- Embedded color profiles are ignored, so wide-gamut photos may look slightly different.
- 16-bit images are reduced to 8-bit, and only the first frame of an animated image is used.
- Images above Pillow's safety limit (about 179 megapixels) are rejected.
- The status area shows messages only; progress display will be added with processing.
- Opening a 108-megapixel image temporarily needs about 1.1 GB of memory.

## Known risks
- High-quality single-line conversion is a difficult route-planning and artistic optimization problem. Strict continuity can introduce visible connector segments.
- Edge detection alone will not produce high-quality artistic results.
- AI repository requirements and licenses must be independently checked before integration.
- Exact hardware requirements are unknown until representative workloads are benchmarked.

## Next approved task
None approved yet. Next in sequence: `prompts/10_SINGLELINE_CONNECTIVITY.md`, awaiting user instruction.
