# Testing and validation

## Software checks

Run `python -m pytest -q` from the Version 3 folder. The suite checks CRS and image-axis conversion, complete bounded tiling, invalid AOIs, overlap suppression, NDVI thresholds and nodata behavior using a constructed grid, archived counts, CSV and GeoJSON, WUI export association and the result-aware assistant. Simulated vegetation tests are software checks only.

Chromium checks exercise the desktop and mobile layout, a Canada-to-Yukon-to-Canada roundtrip, coordinate and Ottawa place search, rectangle drawing, archived overlay visibility and opacity, GeoJSON download, analytics, assistant, successful live Kanata inference, the missing Earth Engine credentials message and reset. See [test entry point](../tests/browser_smoke.py). The notebook code cells were checked for Python syntax. The Colab proxy and live Earth Engine pipeline still require testing under an authorized account.

## Live imagery case studies

Runs executed on December 5, 2026 using Ontario GEO Imagery Data Service 2023–2027 over Kanata, EPSG:3857 export at approximately 0.30 projected metres per pixel, 512-pixel chips with overlapping windows, pinned YOLOv8s building weights, confidence 0.45, and cross-chip box IoU suppression at 0.45. Runtime includes retrieval and inference and may include model initialization. Use `python cases.py work/new-run` to repeat.

| Study area | Selected area | Chips | Incomplete chips | Raw candidates | Retained | Time |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| [Kanata core](../results/kanata-core.json) | 0.0574 km² | 9 | 0 | 86 | 55 | 22.48 s |
| [Kanata west](../results/kanata-west.json) | 0.0669 km² | 9 | 5 | 68 | 47 | 9.04 s |

The core rectangle was `[-75.926374, 45.311929, -75.923456, 45.314185]`. The west rectangle was `[-75.9324, 45.3116, -75.9292, 45.314]`. Coordinates are west, south, east, north. Chip counts describe requests and some windows overlap. Incomplete chip counts include chips with any transparent pixels. These totals cannot be used as an area coverage percentage.

For a qualitative review, the two sets of geographic boxes were projected onto independently requested full-rectangle images from the same Ontario service. In the core scene, many boxes followed visible detached roofs, while some adjacent boxes covered two partial segments of the same roof. A large light roof near the central curve was missed, and a small blue pool at the east side appeared inside a candidate box. In the west scene, many boxes followed the street-side roof pattern. A pool near the upper middle received a candidate and an unboxed roof was visible along the western side of the major road. Multiple boxes overlapped a roof near the centre of the west scene. Tiling and box suppression reduced repeated predictions but can retain partial overlaps with differing box footprints. Same-source overlays showed plausible spatial alignment by visual review. Absolute positional error was not measured against surveyed reference points.

Historical Ottawa runs yielded 34 and 60 candidates at threshold 0.45, with reported times of 62.8 s and 15.1 s. The original imagery requests, chip overlap handling and source mosaic may differ from Version 3. These counts are not a controlled performance comparison.

## LabelMe workflow

1. Select imagery whose documented terms permit annotation and model training. Record the provider, capture date or mosaic, terms, resolution, CRS and bounds. Keep originals and georeferencing separate from generated training copies.
2. Write a labeling guide before seeing predictions. Label visually identifiable building roofs with one `building` rectangle each. Include genuine negative chips. Use a consistent rule for attached roofs and boundary-truncated objects. Record ambiguous chips and exclude them from scoring until adjudicated.
3. Open each chip with [LabelMe](https://github.com/wkentaro/labelme). Select **Create Rectangle**, label it `building` and save JSON. Prefer a second independent reviewer for test imagery. Review sample omissions and duplicates. Set `reviewed=yes` only after human review.
4. Copy [manifest template](annotation_manifest.csv), add one row per chip and group nearby or overlapping imagery into one site. Assign each site to exactly one split. Hold out geographically separate sites, including negative scenes. Fix the test set before tuning.
5. Run the conversion, training and evaluation commands from Version 3. Use an authorized Colab GPU runtime for training.

```sh
python validation.py prepare work/manifest.csv work/yolo-dataset
python validation.py train work/yolo-dataset/dataset.yaml --epochs 50 --device 0
python validation.py evaluate work/manifest.csv --confidence 0.45 --iou 0.50
python validation.py evaluate work/manifest.csv --weights runs/canadian-buildings/weights/best.pt --confidence 0.45 --iou 0.50
```

Training transfers compatible layers into a YOLOv8s box detector because the labels are rectangles. Scoring matches at most one prediction to each reviewed target per chip using IoU and reports pooled precision, recall and F1. This chip-level check does not evaluate map accuracy or cross-tile seam behavior. The commands are supplied as a reproducible workflow. No reviewed label set, fine-tuned checkpoint or verified precision, recall or F1 is available for this delivery.
