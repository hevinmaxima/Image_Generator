# Project Status

**Project:** LineArt Studio  
**Current phase:** Phase 3 approved; Baseline benchmark approved; quality improvements approved; Windows package built, awaiting user testing  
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
- Phase 4 graph foundation (Prompt 09): topology-preserving thinning, skeleton graph with node kinds, degrees, odd nodes, and components, and the `tools.inspect_graph` diagnostic.
- Phase 4 route planning (Prompt 10): reported simplification, connectors, repeated lines, and one ordered trajectory, with metrics, warnings, and the `tools.inspect_route` diagnostic.
- Phase 4 validation and smoothing (Prompt 11): curve fitting that keeps the route connected, strict SVG subpath validation, a report with success, warning, and failure states, and the Single Continuous Line mode in the application. Automated suite: 358 tests passing on Python 3.14.
- Export and projects (Prompt 12): validated SVG export, PNG export with size and background options, and `.lineart` project files with save, save as, and open. Automated suite: 421 tests passing on Python 3.14.
- Baseline benchmark (Prompt 13): stage timing, the `tools.benchmark` command, and the report in `docs/BENCHMARK.md`. Automated suite: 426 tests passing on Python 3.14.
- Texture reduction and subject focus for all styles, following the benchmark's first two recommendations. Automated suite: 440 tests passing on Python 3.14.
- Color edges, and marking the subject by hand. Automated suite: 449 tests passing on Python 3.14.
- Line styles: thickness, color, and a brush effect with tapered ends, applied immediately and used by exports and projects. Automated suite: 471 tests passing on Python 3.14.
- Release preparation (Prompt 15): warning about unsaved work, About window, self-test, icon, Windows package, and license notices; see `docs/RELEASE.md`. Automated suite: 481 tests passing on Python 3.14.

### Export measurements
Rendering the motorcycle photo as PNG, in processor time: 0.1 to 0.9 s at 1100 px, 0.4 to 1.3 s at 3000 px, and 1.1 to 2.2 s at 10000 px, from single-line to flow lines with brush effect.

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

### Phase 4 route measurements
Default settings (detail 30, pieces of at least 5 %) on the same photos, at 451 to 741 pixels wide:

| Photo | Pieces joined | Image lines drawn | Connections added | Longest | Retraced | Left out |
|---|---|---|---|---|---|---|
| Portrait | 104 | 11381 px | 1089 px | 60 px | 5088 px | 1200 px |
| Coffee cup | 69 | 6913 px | 855 px | 87 px | 2953 px | 2274 px |
| Motorcycle | 160 | 21380 px | 1441 px | 30 px | 8603 px | 5254 px |
| Cat | 38 | 1997 px | 512 px | 63 px | 1427 px | 412 px |
| Rocket | 47 | 5157 px | 770 px | 115 px | 2671 px | 1358 px |

- The portrait, cup, and motorcycle are clearly recognizable as one line. The cat is reduced to its eyes, some fur, and part of the muzzle.
- Some connections cross sensitive areas, such as the portrait's cheek next to the mouth. The planner accepts an importance map but has none yet.
- Retracing is invisible on screen, but a pen or plotter draws those lines twice.
- Wood grain and other texture still take up much of the route.
- These figures were measured with the first connection search. The grid search introduced with Prompt 11 changes them slightly.

### Phase 4 single-line review
- All five photos give one move command and one subpath.
- Smoothed lines look clean, and connectors blend in better than straight ones. Long connectors remain visible.
- Retraced lines can look slightly heavier on screen, because they are painted twice.
- The strongest results come from clear shapes on calm backgrounds. Texture makes the line restless.
- Generation took 0.2 to 1.8 s for these photos, and 17 s for an extremely textured image at full detail with no minimum piece length.

## In progress
- None.

## Not started

## Current limitations
- Generation cannot be cancelled; opening another image discards its result.
- The evaluation set has only one high-resolution photo, and nobody but the AI assistant has rated the results yet.
- The subject is estimated without recognizing faces or objects. It can be marked by hand, but only with one rectangular box.
- Reset is visible but disabled until implemented.
- The Windows package is not signed and has only been tested on one Windows 10 computer.
- LineArt Studio has no license of its own yet.
- A project whose image was moved elsewhere cannot be pointed to the new location inside the application.
- All lines of a drawing share one color.
- With the brush effect, SVG lines are filled shapes instead of editable strokes.
- Preparing the brush effect takes about 0.5 s for 1000 lines, so the preview follows the slider with a short delay.
- The export history is stored in projects but not shown.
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
None approved yet. Testing of the Windows package by the user comes first. `prompts/14_OPTIONAL_AI_RESEARCH.md` was skipped so far and remains optional.
