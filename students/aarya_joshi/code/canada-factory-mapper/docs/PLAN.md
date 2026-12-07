# Architecture and next steps

## Backend contract

```text
Official NPRI facility service
  -> saved JSON snapshot + source URL and retrieval timestamp
  -> year/sector/coordinate checks + NAICS flags + facility-ID deduplication
  -> manufacturing candidate CSV + WGS84 point GeoJSON + audit summary
  -> sector-balanced regional pilot + satellite tile request manifest

NEXT: Earth Engine imagery -> manual LabelMe boxes -> reviewed spatial splits
  -> PyTorch training -> held-out-site evaluation -> prediction GeoJSON -> shared UI
```

The current public-data output is a GeoJSON FeatureCollection. Point coordinates
are `[longitude, latitude]`. Properties include `facility_id`, name, company,
sector, raw NAICS, NAICS verification status, year, and `label_status`. The final detector should export geographic
boxes/polygons and confidence scores in a separate layer. Keep inventory references
and model predictions distinguishable in the shared UI.

## Proposed pilot scope

Greater Toronto and Hamilton; configurable WGS84 box `[-80.2, 42.8, -78.4, 44.4]`.
Select up to 30 candidates, taking turns across available industrial sectors.
Use summer 2024 imagery to align broadly with the reference reporting year and
reduce snow. Dates end September 1, exclusive in Earth Engine. These are design
choices for a manageable first experiment, not mandated course parameters.

"Major factory" is not yet quantitatively defined. NPRI reporting eligibility is
not a size label. Agree on the definition with the RA before accepting training
positives. Provisionally leave NAICS 324 out of this pilot to reduce overlap with
the oil-industry project; the instructor can change this choice.

## Image and annotation plan

1. Authenticate to Earth Engine using your Cloud project. Inspect scene availability
   and cloud masking. Retrieve 2 km by 2 km approximate site windows at 10 m as a
   feasibility check; keep source IDs, dates, projection, transform, masks, and licence.
2. Inspect image quality and target visibility. A 100 m structure is about 10 pixels
   across at 10 m resolution. Resampling to smaller pixels cannot reveal new detail.
   If factories cannot be distinguished from warehouses, source higher-resolution
   openly licensed imagery, or agree on a site-level task with the RA.
3. Convert imagery to an annotation-friendly image format while retaining the
   original GeoTIFF and pixel-to-world transform. No conversion is implemented yet.
4. Draw `factory` rectangles in LabelMe on visually confirmed factory structures.
   Establish one consistent object definition with the RA: individual building
   versus industrial complex. Never turn an NPRI point into a guessed positive box.
5. Include negative images of warehouses, shopping centres, residential blocks,
   farms, and parking lots. Record reviewed negatives with `shapes: []`; distinguish
   them from unreviewed images. Use `validate_labelme` for structural checks and
   manually check semantic correctness and actual image dimensions.

Keep images in `data/images/` and corresponding LabelMe JSON in `data/annotations/`.
The folders are currently empty. Pilot requests are plans, not downloaded images.

## Proposed model and evaluation

Fine-tune TorchVision Faster R-CNN with a ResNet-50 FPN backbone using PyTorch on
a Colab GPU, with background and one `factory` class. Pretrained COCO weights can
initialize features; they are not an existing Canadian-factory detector. Replace
the classification head and train only after the reviewed dataset is ready.

Use the proposed 70/20/10 geographic block split as a starting point. All dates and
tiles from one physical site must stay together. Before training, check that
overlapping tiles and neighbouring factories do not cross a split boundary; quarter-
degree grouping alone does not guarantee separation. Keep an independent region
for final evaluation if the sample size permits. The 30-site list is an acquisition
pilot, not evidence that the training dataset is large enough.

Report precision/recall at a chosen confidence threshold, AP at IoU 0.5, and
representative false positives/negatives. Tune thresholds only on validation sites.
Model scores are not automatically calibrated probabilities. No metrics exist yet.

## Milestones from the course brief

| Date | Brief milestone | Proposed evidence |
| --- | --- | --- |
| October 19 | Orchestration of backends on GitHub | Organized code, working reference pipeline, map, notebook, documented plan |
| November 9 | Uniform and comprehensive UI connection | Shared UI agreement, project button, map and backend contract |
| November 23 | AI and testing portion | Reviewed images/labels, model checkpoint, validation and error analysis |
| December 7 | Testing and case studies / delivery | Held-out cases, stable app, user manual, poster, maintenance plan |

The dates and milestone names come from page 20 of the supplied course PDF. The
proposed evidence is our implementation plan; the brief does not give an exact
minimum checklist for each checkpoint.
