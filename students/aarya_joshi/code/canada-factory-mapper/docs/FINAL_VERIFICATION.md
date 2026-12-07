# Final delivery verification — December 7, 2026

## Evidence and interpretation

The final entry point is `final_app.py`, a Python-authored Streamlit/Folium
application. The historical custom HTML/JS UI remains in `dashboard/` for the
earlier progress checkpoints; it is not executed by the final Python entry point.
Streamlit and Folium generate their own standard browser assets.

The final notebook's backend download is pinned to an immutable shared-repository
commit and checked by SHA-256. A branch-based download initially returned stale
bytes and was rejected correctly. The immutable-commit URL passed in actual Colab.
The embedded file picker stalled during browser automation; the automatic verified
download is the primary path, with manual ZIP upload retained as a fallback.

## Actual Colab execution

- Streamlit 1.68.0, Folium 0.20.0, PyTorch 2.14.1+cpu and Transformers 4.57.6 imported.
- Data pipeline reproduced from the included raw 2024 NPRI snapshot.
- **53 software tests passed in actual Colab** (57.473 s for the initial final-UI
  run) and locally. Later local UI revisions also pass the suite. Test fixtures
  check plumbing and validation, not detection accuracy.
- The user completed Google consent. GEE initialization and a real read succeeded
  for project `first-project-508720`. No credentials were copied or committed.
- The Streamlit website opened in a separate Colab proxy tab with normal origin
  and XSRF protections retained. No public tunnel was used.
- The live UI's Analyze selected area button requested actual GEE pixels, executed
  the pretrained model and displayed an image layer, proposal, provenance and warning.

## Reproducible inventory and threshold cases

`results/final_cases/case_results.json` records five passing inventory tasks:
national 2,333; Ontario 1,107; Ontario Chemicals 186; pilot 30; nonexistent facility 0.
The chatbot's Ontario request returned the same actual record count.

New local model inference on the saved November 23 Hamilton raster returned one
scene-spanning proposal at score threshold 0.25 and zero at 0.50. This compares
threshold behavior on saved real pixels; it is not a new GEE acquisition or a
labelled accuracy benchmark.

## Three new live image cases

`tools/run_live_cases.py` fixed pilot indices 0, 10, 20 before inference. All three
completed in actual Colab on December 7. Every result was retained:

| Pilot | City | Scenes | RGB raster | Valid pixels | Proposals at 0.25 | Scene-spanning flags |
| --- | --- | ---: | --- | ---: | ---: | ---: |
| 109 | Hamilton | 9 | 200 × 200, native 10 m | 100% | 1 | 1 |
| 1480 | Toronto | 5 | 200 × 200, native 10 m | 100% | 1 | 1 |
| 2737 | Mississauga | 9 | 200 × 200, native 10 m | 100% | 1 | 1 |

The source PNG hashes match the provenance saved with each case. The images,
annotated images, geographic proposals and execution metadata are under
`results/final_live_cases/`. Those three outputs are localization failures, not
three successfully detected factories. A source image can contain several land
uses and buildings; a box around nearly the whole image does not identify the
specific factory boundary.

## Remaining scientific limits

No reviewed Canadian-factory image-label dataset, factory-specific fine-tuning or
independent precision/recall/AP exists. No score is a calibrated probability.
NPRI is not a complete factory census, and “major” is not an established size
class here. The fixed 2024 inventory has no imported historical time series.
The class repository contains the submission, but that is not a merge into a
different shared dashboard. The final report and poster must preserve these limits.
