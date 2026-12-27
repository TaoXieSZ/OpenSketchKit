# Pencil infrastructure icons

Five editable architecture symbols: **CVM, CLB, DNS, COS, TKE**. The raster sketch below was approved as the visual direction on 2026-09-22. The native files are vector adaptations for review, not pixel-identical conversions.

[Download library](./output/pencil.excalidrawlib) · [Editable sheet](./output/icon-sheet.excalidraw) · [Preview page](./output/index.html) · [TKE preview](./assets/TKE.png)

Import the `.excalidrawlib` through Excalidraw's library menu. Each icon is grouped for placement; ungroup to edit its hatching, outlines and label. Individual `.excalidraw` files are also available in `output/`.

[Install the original four-icon set](https://excalidraw.com/#addLibrary=https%3A%2F%2Fraw.githubusercontent.com%2Fexcalidraw%2Fexcalidraw-libraries%2F7c5d88a1cc3944719a8cf91a6dab37af42a2d8cf%2Flibraries%2Ftaoxiesz%2Ftencent-cloud-pencil.excalidrawlib) from the pinned upstream revision. That installation link does not include the new local TKE item.

## Public library submission

[Upstream review #2882](https://github.com/excalidraw/excalidraw-libraries/pull/2882) was closed on 2026-12-01 with maintainer confirmation that the four-icon library has been accepted into the new Excalidraw Marketplace (it will appear publicly once the new Marketplace goes live; the legacy repository PR was not merged). The installation link above remains pinned to that submitted revision and contains only the original four icons (CVM, CLB, DNS, COS), not TKE. It uses the official repository URL exposed by the pull request because Excalidraw blocks URL imports from personal forks. That four-icon link was tested through the import confirmation and rendered items in the library sidebar. TKE is currently available only in the local downloadable `.excalidrawlib` and has not been submitted publicly.

## Approved visual reference

![Approved pencil-style study](./assets/approved-reference.png)

The reference was generated with the D096 example from [handraw-style](https://github.com/yang0/handraw-style), revision `161efafdce982b16287f589dbf18fcf5b4f021c9`, supplied as a style-only reference. Its subject matter was not copied. The original generated PNG is preserved without modification.

TKE additionally follows the user-supplied EKS sketch's pencil treatment and square-frame composition, while replacing the EKS hexagon with TKE's ring and four-blade symbol. Its specification and final prompt are recorded in `data/brief.json` and `data/image-prompt.txt`.

## Editable adaptation

![Native Excalidraw rendering](./assets/native-sheet.png)

- 160 × 160 square base geometry; subtle graphite strands may vary by 0.3 px.
- Orange CVM server, pink CLB branching nodes, lavender DNS globe, green COS bucket and blue-gray TKE symbol.
- Simple black contours, white interior silhouettes, dominant diagonal shading and a lighter cross pass.
- Close overlapping strokes approximate pencil texture. Raster paper grain is intentionally simplified; this is not an embedded image or an exact texture reconstruction.
- Native line and text elements only; English labels use Excalifont. The lightweight SVG preview may use the browser's fallback handwriting font.
- Category colors are design choices, not official Tencent Cloud color specifications. CVM, CLB, DNS and COS are generic infrastructure pictograms; TKE preserves the product's ring and four-blade mark.
- This local set covers five subjects. The earlier 455-item catalog has not been restyled.

## Rebuild and validation

Run `python3 tencent-cloud/pencil-icons/scripts/build.py` from the repository root. It uses Python's standard library. The build checks unique IDs, finite geometry, square bases, grouping, five library items, native element types, label fonts, English page text and 13 local links. Results are saved in `data/validation.json`.

`scripts/render.cjs` loads the sheet in a fresh, isolated browser context on the live Excalidraw editor, checks native TKE selection and saves `assets/native-sheet.png` plus the standalone `assets/TKE.png`. It uses the existing Codex runtime's Playwright and installed Google Chrome; no project dependency is installed. The five-icon sheet has 982 native elements, primarily fine hatching. Large diagrams containing many copies have not been performance-tested.

The line geometry is shared between the HTML/SVG preview and native files. Rebuild the native screenshot after changing geometry. Export structures follow the [Excalidraw export examples](https://github.com/excalidraw/excalidraw/blob/master/packages/utils/README.md).
