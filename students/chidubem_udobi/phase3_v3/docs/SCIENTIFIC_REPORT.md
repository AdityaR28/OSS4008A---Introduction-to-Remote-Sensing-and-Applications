# Scientific evaluation of candidate-building mapping and vegetation proximity

Oje Udobi · Carleton University · OSS4008A · December 9, 2026

## Abstract

A six-site Ontario evaluation tested the same pretrained YOLOv8s segmentation checkpoint under 30 inference configurations. The reference baseline produced 173 candidates across the six study areas. A 20% nominal overlap configuration with a cross-chip seam safeguard and native outlines produced 139. On five sites with mapped OpenStreetMap reference ways, the alternative improved box agreement precision but reduced recall and F1. The baseline remains the dashboard default. Four additional Sentinel-2 case studies examined four NDVI cutoffs and five proximity radii. The analysis identifies buildings near mapped green vegetation, with no inference about residential use, wildfire hazards or regulatory WUI status.

## Research questions and architecture

How sensitive are building candidates to detector configuration across Ontario settings? How do the NDVI cutoff and distance affect the share of candidates near mapped vegetation?

![Dashboard and scientific batch data flow](architecture.svg)

The course dashboard design and archived runs are preserved. Forecasts are outside the study scope.

## Building methods

The dashboard retrieves EPSG:3857 image chips at nominal pixel spacing of 0.30 projected metres. This is an output grid setting. Native aerial resolution and per-chip capture dates were not verified. The baseline uses 512-pixel chips on a nominal 448-pixel stride with last-window anchoring, 640-pixel model input, confidence 0.45, tile NMS IoU 0.70 and cross-tile box IoU 0.45. Anchoring can increase overlap at the edges. Decoded pixel boxes are transformed through the exact requested chip extent and reprojected to WGS84. Predictions whose centres fall on invalid imagery are rejected. Experimental overlaps 0%, 20% and 30% use truncated edge chips on a consistent grid.

The alternative uses a 410-pixel stride and truncated edge windows. Its seam safeguard can reject close, strongly contained cross-chip duplicates when either prediction touches an internal chip edge. It does not merge objects. Optional native mask contours use the chip affine, preserve polygon holes and disconnected components, and fall back to boxes where needed. The alternative configuration was not made the dashboard default. The outline toggle keeps baseline detection settings.

## Building results

| Environment | Baseline candidates | 20% seam candidate | Baseline partial tiles | Alternative partial tiles | Approx. selected km² |
| --- | ---: | ---: | ---: | ---: | ---: |
| Kanata suburban core | 55 | 46 | 0 | 0 | 0.0574 |
| Barrhaven subdivision | 52 | 34 | 0 | 0 | 0.0537 |
| Downtown Toronto | 6 | 7 | 0 | 0 | 0.0552 |
| Rural North Gower | 14 | 12 | 0 | 0 | 0.0539 |
| Muskoka wooded development fringe | 2 | 2 | 5 | 7 | 0.0541 |
| Ottawa industrial and commercial | 44 | 38 | 2 | 2 | 0.0555 |

See the manifest for full precision, timestamps, timings, source and parameters. Runtime is descriptive because the sequence shares an in-process imagery cache and the first run loads the model. The two pre-change controlled reruns reproduced the archived baseline counts of 55 in Kanata core and 47 in Kanata west. These differ from the earlier dashboard’s 34/60 archive runs.

At confidence 0.25, 0.35, 0.45 and 0.60, Kanata produced 89, 64, 55 and 37 candidates, while Toronto produced 21, 14, 6 and 3. The 0%, 20% and 30% overlap variants in Kanata yielded 43, 50 and 46 candidates. A 960-pixel model input gave 60 candidates in Kanata and 6 in Toronto. Coarser 0.40 projected-metre pixels gave 42 in Kanata, while 0.20 gave 74. More candidates did not guarantee better reference agreement. Tightening Kanata global NMS to 0.30 reduced the count to 51; tile NMS 0.50 had no count change.

### Qualitative imagery audit

A separate same-extent Ontario image was requested per site and inspected with the baseline boxes. Boxes frequently aligned with detached Kanata rooftops, though some roofs were split or missed. Barrhaven imagery showed attached residential rows that the detector variously grouped, split and missed. Downtown Toronto had visible roofs without candidates and small, partial detections near high-rise shadows. North Gower mixed large rural roofs with small uncertain targets. The Muskoka extent mostly covered woodland, open ground and a road junction, with one roof near a corner; counts there have little statistical power. Industrial Ottawa showed grouped or partial boxes on large and adjoining roofs. Visual alignment is approximate because absolute positional accuracy and roof displacement were not independently surveyed. Aerial source imagery is not redistributed.

## Independent reference agreement

We queried OpenStreetMap for closed mapped building ways strictly inside each rectangle, excluding building parts, unmapped relations and certain non-target tags. Predictions touching the AOI edge were excluded. Matching uses one-to-one, confidence-ordered assignment in EPSG:3857 with the highest available box IoU; metrics are provided at 0.50 and 0.75. Five sites had 232 qualifying ways in total. Muskoka contained zero and is excluded from the pooled comparison. The manifest stores feature IDs and versions, retrieval times and response hashes. OpenStreetMap may contain omissions, different capture dates, split addresses and footprint geometry that differs from aerial rooftop bounds.

| Settings | Proxy matches | Unmatched predictions | Unmatched reference ways | Precision | Recall | F1 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Baseline | 57 | 110 | 175 | 0.341 | 0.246 | 0.286 |
| 20% overlap + seam safeguard | 49 | 79 | 183 | 0.383 | 0.211 | 0.272 |

These are **OSM proxy** estimates. They measure agreement with a separate map, while classification accuracy, mAP50, and mAP50–95 still require a frozen, independently reviewed holdout. No fine-tuned model was produced. Confidence is the model score used for thresholding and ranking. The 0.40 m variant improved proxy F1 from 0.259 to 0.328 in Kanata and 0.321 to 0.383 in Barrhaven, but matched no OSM buildings in Toronto at IoU 0.50. This makes it a useful suburban follow-up rather than a new Canada-wide default.

## Sentinel-2 and experimental WUI

The reproducible batch defaults to public Sentinel-2 L2A COGs from Earth Search. It selects up to three distinct acquisition days ranked by catalog tile cloud percentage within June–August 2025. The manifest gives exact UTC timestamps. Reflectance uses the asset scale and offset. SCL 4, 5 and 6 are retained, excluding cloud, cirrus, shadow and other uncertain classes. NDVI is (B8 − B4)/(B8 + B4), with invalid samples excluded, and the pixelwise temporal median is mapped on a 10 m local UTM grid. A 520 m padded window supports 500 m building-centre WGS84 geodesic proximity to valid pixel centres. A candidate is near if a mapped qualifying cell is within radius; otherwise it is outside only if in-radius cells were observed. The rest are unknown. The archived 60/60 result from Colab is a separate dataset and workflow.

| Study area | Valid AOI pixels | Mean / median NDVI | NDVI ≥ 0.40 of valid pixels | Near at 30 / 50 / 100 / 200 / 500 m | Unknown at 30 m |
| --- | ---: | ---: | ---: | --- | ---: |
| Kanata core | 18.1% | 0.833 / 0.856 | 98.0% | 50 / 55 / 55 / 55 / 55 of 55 | 5 |
| Toronto | 95.6% | 0.317 / 0.245 | 32.2% | 6 / 6 / 6 / 6 / 6 of 6 | 0 |
| North Gower | 40.4% | 0.723 / 0.780 | 88.7% | 14 / 14 / 14 / 14 / 14 of 14 | 0 |
| Muskoka | 27.5% | 0.590 / 0.586 | 63.8% | 2 / 2 / 2 / 2 / 2 of 2 | 0 |

Near counts were monotonic across all radii for every site and cutoff. Low valid coverage biases summaries toward the retained pixels and prevents inference about the full extent. A high value can represent lawns, crops or other green vegetation. Roof coordinates and Sentinel-2 cells measure at different scales. Distances refer to the closest **mapped** qualifying cell inside the padded grid; a nearer masked or out-of-grid cell is possible. The WUI indicator gives no verified vegetation/fuel type, fire probability, or regulatory classification.

### Independent land cover check

We aligned ESA WorldCover 2021 v200 classes to the Sentinel grid by nearest-neighbour resampling and evaluated only jointly valid in-AOI cells. WorldCover tree, shrub, grass, cropland, wetland and the applicable vegetated classes were grouped. At cutoff 0.40, the numbers marked vegetated by both products were 22 of 102 jointly valid pixels in Kanata, 36 of 522 in Toronto, 97 of 222 in North Gower, and 38 of 152 in Muskoka. NDVI alone flagged 78, 132, 100 and 59 cells, respectively. These cross-tabs reflect discrepancies between a seasonal 2025 index and a 2021 thematic map. They do not establish classification accuracy. The dates, mixed pixels, masking, and class definition may all contribute.

## Reproduction, limitations and next steps

Follow the [research guide](../research/README.md) for commands and the [training guide](../research/TRAINING.md) for the minimum manual review needed. [Results](../results/dec09/) include per-run CSV and GeoJSON, tile and timing evidence, confidence and proxy figures, georeferenced NDVI and masks, proximity and buffer layers, screenshots and diagnostic logs. The desktop and mobile browser smoke tests exercised navigation, basemaps, place search, selection, archives, opacity, analytics, assistant, export and reset. A separate live check exercised baseline mask inference and GeoJSON. Colab authentication and OpenAI billing remain user-specific. A shared production URL was not provisioned.

Recommended scientific follow-up is prediction-blind annotation on geographically held-out areas, review of missed roofs and ambiguous candidates, trained-versus-pretrained comparison on the same holdout, and vegetation checks using better clear-sky coverage and an independent reference. For maintenance, preserve exact input scene IDs, recheck service and licensing changes before redistributing imagery, and maintain exported manifests and fixtures alongside new experiments.

## Sources

- Ontario GEO Imagery Data Service 2023–2027. [ImageServer](https://ws.geoservices.lrc.gov.on.ca/arcgis5/rest/services/AerialImagery/GEO_Imagery_Data_Service_2023to2027/ImageServer)
- Keremberke YOLOv8s building segmentation. [Pinned checkpoint](https://huggingface.co/keremberke/yolov8s-building-segmentation/tree/379e92998612ca3f9c5e64cc566c11bd79f6999d)
- © OpenStreetMap contributors. [Data and ODbL](https://www.openstreetmap.org/copyright)
- Contains modified Copernicus Sentinel data (2025), accessed via [Element 84 Earth Search](https://earth-search.aws.element84.com/v1).

- ESA WorldCover 2021 v200, © ESA WorldCover project, CC BY 4.0. [Dataset and documentation](https://esa-worldcover.org/en/data-access)
