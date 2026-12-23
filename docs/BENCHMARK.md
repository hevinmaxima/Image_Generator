# Baseline Benchmark

Measured on 2026-12-23 with `uv run python -m tools.benchmark`: median of three runs, default settings, nothing else running. Machine: Intel i7-6700 (2015), 32 GB RAM, Windows 10, Python 3.14. There is no GPU code path.

## Image set

The images are in `evaluation_images/`, which Git ignores. They are public samples, mostly small. To repeat the benchmark with other photos, add them to that folder or pass `--images`.

| Image | Content | Size | Origin |
|---|---|---|---|
| 1-portrait | Astronaut Eileen Collins | 512x512 | `astronaut` from scikit-image, NASA, public domain |
| 2-animal | Cat | 451x300 | `chelsea` from scikit-image |
| 3-architecture | Temple with trees | 640x427 | `china.jpg` from scikit-learn, by danielbuechele, CC BY 2.0 |
| 4-landscape | The Tetons and the Snake River | 3000x2402 | Ansel Adams, Wikimedia Commons, public domain |
| 5-object | Coffee cup | 600x400 | `coffee` from scikit-image |
| 6-busy-scene | Motorcycle in a garage | 741x500 | `motorcycle` from scikit-image |

## Speed

Total time in milliseconds. Flow and hatching include contours; hatching includes cross-hatching.

| Image | Contours | Flow | Hatching | Single line |
|---|---|---|---|---|
| 1-portrait | 417 | 2331 | 455 | 694 |
| 2-animal | 145 | 1749 | 186 | 169 |
| 3-architecture | 791 | 2743 | 843 | 3048 |
| 4-landscape | 796 | 3772 | 860 | 1118 |
| 5-object | 308 | 1908 | 350 | 519 |
| 6-busy-scene | 717 | 2609 | 759 | 1511 |

Median share of the total time by stage:

| Stage | Contours | Flow | Hatching | Single line |
|---|---|---|---|---|
| Fit curves | 65 % | 64 % | 60 % | 37 % |
| Trace lines or build graph | 20 % | 5 % | 19 % | 21 % |
| Place strokes | | 18 % | 2 % | |
| Measure tone and direction | | 10 % | 3 % | 0 % |
| Connect, repair, and order route | | | | 16 % |
| Validate and measure | 1 % | 1 % | 2 % | 16 % |
| All OpenCV preparation and edge detection | 1 % | 0 % | 1 % | 0 % |

## Structure

| Image | Contour paths | Flow paths | Hatching paths | Single-line points | Added connections | Longest connection |
|---|---|---|---|---|---|---|
| 1-portrait | 346 | 1685 | 1877 | 1266 | 10 % | 12 % |
| 2-animal | 182 | 974 | 1071 | 294 | 24 % | 15 % |
| 3-architecture | 746 | 1840 | 1657 | 5089 | 6 % | 6 % |
| 4-landscape | 488 | 2126 | 1814 | 1518 | 19 % | 16 % |
| 5-object | 312 | 1321 | 1195 | 822 | 12 % | 15 % |
| 6-busy-scene | 620 | 1769 | 2126 | 2463 | 7 % | 4 % |

- All six single-line drawings passed the check with one move command and one subpath. Five carry quality warnings.
- SVG files have 9 to 317 KB.
- Crossings, point counts, stage times, and results at other working sizes are in the generated report.

## Memory and working size

- Generating from the 7-megapixel landscape added at most 57 MB to the memory in use. Loading the image can hide a lower peak, so this is an upper bound.
- For the landscape, the only image large enough to compare sizes, going from 1024 to 2048 pixels doubled the time for contours (0.8 to 1.6 s). It gave few additional paths (488 to 524) but more points per path.

## Visual review

These notes are by the AI assistant that wrote the code, from the comparison pictures. They do not replace a human review; the benchmark writes an empty form, `human_notes.csv`, for that.

| Image | Best preset | What works | What does not |
|---|---|---|---|
| 1-portrait | Flow or hatching | Helmet, suit, and hair have clear shape and depth | Face looks harsh and older; in the single line, a connector crosses the cheek to the mouth |
| 2-animal | Flow | Eyes are strong; flow follows the fur | Contours show fur as scattered dashes; the single line loses the face around the eyes |
| 3-architecture | Contours or flow | Building is precise and recognizable | Foliage is noise; roof tiles become two dark tangles in the single line |
| 4-landscape | Flow | Mountains, river, and sky read well | Outlines are fragmentary; long connectors in the single line look like landscape features that do not exist |
| 5-object | Flow | Round forms are convincing | Wood grain competes with the cup; reflections on the spoon look messy |
| 6-busy-scene | Contours or single line | Motorcycle is clear even as one line | Background is drawn as strongly as the subject |

- **Recognizability:** good in all cases except the single-line cat.
- **Detail:** follows contrast instead of importance. This is the common cause of most faults above.
- **Smoothness:** good for long edges. Short fragments look angular.
- **Density:** hatching and flow follow tone well, but fill dark backgrounds.
- **Composition:** there is no emphasis on the subject, and all lines of a layer have the same width.

## Where the limits are

| Kind | Finding |
|---|---|
| Algorithmic quality | The main limit. Texture and background are treated like the subject. More computing power would not change this. |
| CPU | Curve fitting dominates. It runs one small fit after another in Python: about 3000 fits of typically 14 points for the temple in flow style, at about 0.35 ms each. Most of that is call overhead, not arithmetic. Only one processor core is used. |
| Memory | Not a limit for generation. Opening very large photos needs more (see STATUS.md). |
| GPU | No opportunity in the current algorithms. The stages that a GPU speeds up take about 1 % of the time, and the fits are too small to benefit. |

**Hardware:** no upgrade is justified by these measurements.

## Recommendations, by priority

1. **Recognize texture.** Rate edges by how isolated and coherent they are, and thin out or drop those in dense, disordered areas. This addresses foliage, fur, wood grain, and roof tiles in every mode, and shortens the slowest single-line case.
2. **Emphasize the subject.** Start with a simple importance map (contrast, sharpness, and position, or an area marked by the user), and use it for line selection, stroke density, line width, and connector costs. The route planner already accepts such a map.
3. **Close gaps in outlines** before tracing, where two ends continue each other. This gives longer lines, and fewer connectors in single-line mode.
4. **Vary line width** by edge strength, or taper line ends, for a less mechanical look.
5. **Speed up curve fitting** by fitting many lines at once or with compiled code. This matters most for flow lines.
6. **Consider AI segmentation** only if steps 1 and 2 are not enough. It would serve step 2 and needs its own evaluation (Prompt 14).

Each change should be compared with this baseline on all six images, and preferably on the user's own photos.

## Update: texture reduction and subject focus

Recommendations 1 and 2 were implemented on 2026-12-23. This table compares the baseline with the new default (both settings at 50). The counts were taken just before a last rule against tangled lines was added, so they can differ slightly from the current version.

| Image | Contour paths | Single-line points | Added connections |
|---|---|---|---|
| 1-portrait | 346 to 223 | 1266 to 977 | 10 % to 10 % |
| 2-animal | 182 to 60 | 294 to 155 | 24 % to 27 % |
| 3-architecture | 746 to 197 | 5089 to 1079 | 6 % to 14 % |
| 4-landscape | 488 to 420 | 1518 to 1228 | 19 % to 22 % |
| 5-object | 312 to 117 | 822 to 406 | 12 % to 12 % |
| 6-busy-scene | 620 to 338 | 2463 to 1509 | 7 % to 8 % |

The share of connections rises in some images because the lines around them are gone, not because more connections were added.

Visual review by the AI assistant:

- **Better:** the temple stands clear of the foliage; wood grain and fur are mostly gone; the face in the portrait looks calmer and more natural; the subject has stronger lines and shading.
- **Remaining flaws:** one tangle of roof tiles in the single-line temple; some real detail in cluttered places is lost, such as parts around the motorcycle's handlebars; the line from the portrait's mouth to the collar.
- **Limit of the importance estimate:** in the portrait, the bright suit is rated above the face.

Speed is compared at the end of this document.

## Update: color edges and marked subject

Recommendation 3, closing gaps in outlines, turned out to be wrong: joining line ends had hardly any visible effect. The gaps had another cause. Edges were found by brightness only, so outlines broke where neighboring areas are equally bright.

Including color fixed this at the source. Visual review by the AI assistant: the saucer in 5-object is now completely outlined, the front fender in 6-busy-scene is one clear shape, and 1-portrait gained the left shoulder and the edge of the helmet. 2-animal hardly changed. The number of lines stayed about the same.

Marking the subject resolves the portrait problem noted above: with a box around the face, the face keeps its detail and stands out, while the suit becomes a light sketch. A box around the motorcycle also brings back its headlight.

### Speed of the new defaults

Processor time on all six images, alternating between the baseline behavior (all emphasis settings off) and the new defaults in one run, because another program was using part of the processor. Best of three runs for contours, two for single-line, and one for flow lines.

| Preset | Median change | Range over the images |
|---|---|---|
| Contours | 20 % slower | 0.14 to 1.2 s instead of 0.16 to 0.9 s |
| Single line | 5 % faster | 0.19 to 1.4 s instead of 0.17 to 3.0 s |
| Flow | unchanged | 1.7 to 4.3 s instead of 1.7 to 3.8 s |

The slowest single-line case, 3-architecture, went from 3.0 to 1.2 s, because its foliage no longer has to be connected.
