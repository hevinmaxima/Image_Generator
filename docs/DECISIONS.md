# Architecture Decision Record Log

Record material technical decisions here. Each entry should include context, decision, alternatives considered, consequences, and date.

## ADR-001 — Local-first desktop application

- **Status:** Accepted
- **Decision:** Build a local desktop application; core image processing and exports must not depend on cloud APIs.
- **Reason:** User requires local control and wants to determine hardware requirements by implementing and profiling algorithms first.
- **Consequences:** Package dependencies and optional models locally. Clearly identify any optional network access used for downloads or updates.

## ADR-002 — Python and PySide6 as initial stack

- **Status:** Accepted; amended 2026-12-23 (originally Python 3.11, provisional)
- **Decision:** Develop on Python 3.14 with a declared range of `>=3.12,<3.15`. Use PySide6, with OpenCV/NumPy/SciPy/scikit-image/Pillow for image processing.
- **Reason:** Fast iteration, mature computer-vision ecosystem, and practical desktop UI support.
- **Why not 3.11:** Current NumPy requires Python 3.12 or later, and 3.14 is already installed on the development machine.
- **Evidence:** The planned stack resolved to prebuilt Windows wheels on 3.11 to 3.14. PySide6, Pillow, NumPy, and the development tools have been installed from the lockfile, and the Phase 1 test suite passes on 3.12, 3.13, and 3.14.
- **Consequences:** Day-to-day development uses 3.14; recheck 3.12 and 3.13 at phase gates. Verify the image-processing packages when they are added. Revisit only if actual constraints justify a change.

## ADR-003 — Independent generation modes

- **Status:** Accepted
- **Decision:** Single-line and multi-line generation are separate engines that share models, preprocessing, and geometry utilities where appropriate.
- **Reason:** Their output constraints and optimization goals are materially different.
- **Consequences:** Do not force both modes into one algorithm or one complicated inheritance tree.

## ADR-004 — SVG as primary vector output

- **Status:** Accepted
- **Decision:** Maintain vector geometry as the canonical generated result; export SVG directly and render PNG from the same geometry.
- **Reason:** SVG is editable and resolution-independent.
- **Consequences:** Geometry and export layers must remain separate; exporters must not silently alter the source result.

## ADR-005 — Defer AI and GPU dependencies

- **Status:** Accepted for initial milestones
- **Decision:** Build and benchmark CPU-compatible algorithms before adding large AI models or GPU-only processing.
- **Reason:** Hardware demand and quality benefit are not yet measured.
- **Consequences:** Keep extension points, but do not install PyTorch/CUDA/SAM2/SLDgen in Phase 1.

## ADR-006 — uv and setuptools for environment and packaging

- **Status:** Accepted
- **Date:** 2026-12-23
- **Decision:** Use uv with bounded dependencies in `pyproject.toml` and exact versions in `uv.lock`. Build with setuptools, listing the `app`, `core`, and `ui` packages explicitly.
- **Alternatives:** pip with requirements files (no built-in lock); a `src/lineart_studio` package (avoids generic top-level names but departs from the documented layout).
- **Consequences:** Setup is reproducible with `uv sync`. New top-level packages must be added to `pyproject.toml`. The generic package names are acceptable for an application but not for a published library.

## ADR-007 — Baseline image-processing methods

- **Status:** Accepted as a baseline; revisit with evidence from generated line art
- **Date:** 2026-12-23
- **Decision:** Use `opencv-python-headless` with a bilateral filter for denoising, CLAHE for contrast, adaptive/Otsu/fixed thresholds, Canny edges, and 3x3 Sobel gradients. Process at 1024 pixels on the longest side by default.
- **Reason:** The bilateral filter reduces noise while keeping the edges that later become lines. Denoising runs before CLAHE because CLAHE amplifies noise. The headless OpenCV build avoids shipping a second GUI toolkit beside Qt.
- **Alternatives:** Gaussian blur (softens edges), median filter (rounds corners and removes thin lines), non-local means (much slower).
- **Consequences:** Settings measured in pixels depend on the working size. Sobel and Canny share one unit, gray levels per pixel.

## ADR-008 — Trace edge centers for the first multi-line engine

- **Status:** Accepted as a baseline
- **Date:** 2026-12-23
- **Decision:** Follow the one-pixel Canny edges directly, join lines that continue each other at junctions, remove short lines, and fit lines and cubic Bezier curves (Schneider's algorithm) with sharp corners kept.
- **Alternatives:** OpenCV `findContours` walks around both sides of a thin edge and draws every line twice. Outlines of a threshold mask avoid that but follow tone areas instead of edges.
- **Consequences:** Lines are single strokes with few points. Quality is limited by Canny: broken or faint edges leave gaps, and texture becomes clutter. Lengths and widths are percentages of the image's longest side.

## ADR-009 — Flow lines and hatching as separate multi-line strategies

- **Status:** Accepted as a baseline
- **Date:** 2026-12-23
- **Decision:** Add flow lines (evenly spaced streamlines after Jobard and Lefer, along a multi-scale structure-tensor orientation, with spacing set by tone and edges) and straight hatching (parallel lines switched on in a fixed order as tone darkens). Cross-hatching is optional and starts at half darkness. Contours can be drawn on top of either.
- **Curved hatching:** Not a separate option. Flow lines already are strokes that bend with local structure and get denser with tone.
- **Alternatives:** Random stroke placement (uneven, overlapping), and one engine mixing all techniques (harder to control and test).
- **Consequences:** The contour strategy is unchanged. Flow lines use a fixed random seed, so results are repeatable. Most of their time goes into curve fitting.

## ADR-010 — Skeleton graph input and thinning for the single-line engine

- **Status:** Accepted for the graph milestone; the input may change with route-planning evidence
- **Date:** 2026-12-23
- **Decision:** Build the graph from the same Canny outlines as the contour strategy, thinned by a small in-house method that only removes simple points. Touching junction pixels are merged into one node.
- **Reason:** Outlines are the lines that make a subject recognizable. Merging junction pixels keeps a plain crossing at degree four; otherwise it often becomes two odd junctions, which would mislead route planning.
- **Alternatives:** Skeletons of threshold masks follow the middle of dark areas instead of their outlines. scikit-image offers thinning but adds several dependencies for one function; the headless OpenCV build has none. Zhang-Suen thinning can erase small shapes.
- **Consequences:** Thinning provably keeps connections and holes, and tests check this. Merging can absorb holes of about one pixel inside a junction.

## ADR-011 — Route planning for the single-line engine

- **Status:** Accepted as a first version
- **Date:** 2026-12-23
- **Decision:** Leave out short spurs and small components and report them. Join the remaining components with their cheapest connectors (Boruvka's algorithm, with a grid search for neighbors). Then repeat lines or bridge gaps until at most two odd nodes remain (a T-join from a spanning tree, improved along cycles). Finally order the lines into an Eulerian trail that passes junctions as straight as possible.
- **Connector cost:** Length, multiplied up for sharp turns and for areas without a faint edge to follow, plus a fixed cost for attaching anywhere but at a line's end. Retracing costs a quarter of new line, because it adds nothing visible.
- **Alternatives:** Nearest-neighbor linking ignores parity and direction. Exact minimum-weight matching gives the cheapest repeats but needs a large algorithm or a new dependency.
- **Consequences:** Routes are complete, continuous, and repeatable, but not optimal. On 150 small random graphs, the extra lines were optimal in 55 % of cases and cost 20 % more than the optimum on average. Connecting components and fixing parity are solved one after the other, which can also miss better combinations.

## ADR-012 — Continuity validation and smoothing of single-line drawings

- **Status:** Accepted
- **Date:** 2026-12-23
- **Decision:** Parse the SVG path data with a small in-house parser and accept exactly one move command and one subpath. Drawing on after a close command is refused too, because it begins a new subpath. A failed check raises an error instead of returning a result.
- **Smoothing:** Every line is fitted once between fixed end points, and retraced sections reuse the same curve. Lines that continue each other share a direction, and connectors bend into the lines they join.
- **Alternatives:** Smoothing the whole trajectory at once would pull the two passes of a retraced line apart. An SVG library would add a dependency for one check, and lenient parsers may hide the errors that this check has to find.
- **Consequences:** Continuity follows from the construction and is then verified independently. Turns sharper than 50 degrees stay corners.

## ADR-013 — PNG rendering with OpenCV instead of CairoSVG

- **Status:** Accepted
- **Date:** 2026-12-23
- **Decision:** Draw center lines with OpenCV and compute ink from the distance to them, with oversampling.
- **Reason:** CairoSVG needs a native Cairo library that Windows does not have. Qt's renderer would tie the core to the UI toolkit. OpenCV's own thick lines are one to three pixels too wide, so they are not used.
- **Consequences:** No new dependency. On two test drawings, the ink is within 4 % of a high-precision rendering of the SVG. Overlapping strokes do not get darker.
- **Update:** The rendering method was replaced by the one in ADR-017.

## ADR-014 — One SQLite file per project

- **Status:** Accepted
- **Date:** 2026-12-23
- **Decision:** Store each project in its own SQLite file with the extension `.lineart`: metadata, settings, the drawing as compressed JSON, export history, and a reference to the source image (absolute path, relative path, checksum, and dimensions).
- **Alternatives:** One central database would make projects hard to copy or back up. A plain JSON file would also work, but the specification asks for SQLite, which adds a file signature, a version number, and room for history.
- **Consequences:** Projects can be moved together with their image. A missing or changed image is reported. Newer file versions are refused with a clear message; changes to the format need a new version number and a migration.

## ADR-015 — Texture reduction and subject focus

- **Status:** Accepted as a first version
- **Date:** 2026-12-23
- **Context:** The baseline benchmark showed that drawings follow contrast instead of importance.
- **Decision:** Rate each traced line by its edge strength relative to its surroundings (surround suppression), and drop lines that do not stand out. Estimate importance from color difference to the image border, sharpness, and position. Importance changes how strictly texture is removed, which small background lines are kept, contour line width, shading density, and where single-line connectors may run. Both settings are 50 by default, and 0 reproduces the earlier drawings exactly.
- **Alternatives:** Stronger denoising also blurs real edges. A minimum line length alone removes small features such as eyes. Learned segmentation is left for Prompt 14.
- **Consequences:** Foliage, fur, and wood grain are strongly reduced in all modes. Coarse patterns with hard edges count as shapes and stay. The importance estimate does not recognize faces or objects. Project files have version 2; version 1 still opens, with both settings at 0.

## ADR-016 — Color edges and a subject marked by the user

- **Status:** Accepted
- **Date:** 2026-12-23
- **Color edges:** Before Canny edge detection, each pixel takes the strongest change among contrast-enhanced brightness and two weighted color channels (Lab). Outlines often broke where two areas have equal brightness but different colors. On by default.
- **Marked subject:** A box drawn by the user replaces the importance estimate. It is stored relative to the image, as part of the settings, and forgotten when another image is opened.
- **Rejected: closing gaps between line ends.** It was built and tried on the evaluation images. It joined only 3 to 14 of the contour lines per image, even with gaps of up to 4 % of the image size, with hardly any visible effect. Most interruptions came from missing color information instead.
- **Consequences:** With color edges off and both emphasis settings at 0, drawings are identical to the baseline. Project files have version 3; older versions still open, without color edges.

## ADR-017 — Line style and brush strokes

- **Status:** Accepted
- **Date:** 2026-12-23
- **Decision:** Keep the look of lines (thickness, color, brush effect) apart from the drawing, so that it can change without generating again. The brush effect tapers open ends and swells lines slightly at places that depend on where a line starts.
- **SVG:** Strokes cannot vary their width there, so brush lines are written as filled shapes. They look the same everywhere but are harder to edit. With a brush effect of 0, lines are written as strokes, as before.
- **Single-line mode:** Always uses an even stroke. A filled shape would no longer be one continuous line.
- **PNG:** All lines are now put together from small filled pieces and disks with corrected sizes. The earlier method made one pass per line width. It became very slow (3.7 s instead of 0.1 s at 900 pixels) when subject focus gave nearly every line its own width.
- **Consequences:** Project files have version 4. Older projects open with an even black line.

## ADR-018 — Packaging with PyInstaller as a folder

- **Status:** Accepted
- **Date:** 2026-12-23
- **Decision:** Package with PyInstaller as a folder in a ZIP file. Depend on PySide6-Essentials instead of PySide6. Include a self-test in the program itself.
- **Reason:** PyInstaller supports Python 3.14 and Qt. A folder starts faster than a single file and lets users replace the Qt libraries, as the LGPL requires. The full PySide6 contains a web engine and other unused parts; the smaller package saves over 400 MB during development.
- **Alternatives:** Nuitka compiles to C, which needs a compiler and long builds. An installer would add start menu entries, but needs another tool and does not avoid the warning about unsigned programs.
- **Consequences:** The program takes about 200 MB, or about 80 MB packed. OpenCV is the largest part.
