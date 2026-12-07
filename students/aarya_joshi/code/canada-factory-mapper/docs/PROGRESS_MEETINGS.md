# Progress meeting record

Updated December 7, 2026, for final delivery. Dates follow the supplied course brief.
This is a retrospective index of actual preparation and evidence; it does not
backdate work or certify completion of every course requirement.

| Meeting | Focus and delivered work | Notebook and evidence | Original code checkpoint |
| --- | --- | --- | --- |
| Progress 1 — October 19 | Reference-data backend: NPRI ingestion, validation, manufacturing screening, 2,333 candidates, 30-site pilot, CSV/GeoJSON/map outputs and an imagery/annotation plan. Satellite detection was not implemented at this checkpoint. | [Progress 1 notebook](../notebooks/Progress_1.ipynb); [verification](VERIFICATION.md) | [400f6e1](https://github.com/jaarya7/canada-factory-mapper/commit/400f6e1e2277785e616b8be0a60114f534477017) |
| Progress 2 — November 9 | Standalone map/table UI connected to the Python API, filtering, details and exports. Follow-up to RA feedback added map buttons, box selection, a right-side intent chatbot and corrected external-ZIP Colab loading. | [Progress 2 notebook](../notebooks/Progress_2.ipynb); [verification](VERIFICATION_PROGRESS_2.md) | [357947d](https://github.com/jaarya7/canada-factory-mapper/commit/357947d49d3e7a277d43e26c170b21500442d91f), then [0f8f88c](https://github.com/jaarya7/canada-factory-mapper/commit/0f8f88cf63b7f46992e08cdb5325b139c965dddd) |
| Progress 3 — November 23 | Actual authenticated GEE Sentinel-2 retrieval and pretrained PyTorch Grounding DINO inference, map proposals/image preview/GeoJSON export, chatbot-triggered analysis and 44 software tests passing in Colab. | [Progress 3 notebook](../notebooks/Progress_3.ipynb); [verification and error analysis](PROGRESS_3_VERIFICATION.md); [live UI screenshot](progress3-live-preview.png); [recorded evidence](../results/vision_demo/) | [2759d41](https://github.com/jaarya7/canada-factory-mapper/commit/2759d41690b153167dcec5fd2817906b14ccf53e) |

## Progress 3 outcome and limitations

Aarya reported that the meeting went well. No additional RA acceptance criteria,
marks or specific feedback have been recorded. The live Colab UI demonstrates the
software integration. The private hosted UI supports inventory exploration and an
explicitly labelled replay; it does not execute new Python/GEE inference.

The demonstrated model box covered nearly the entire image and is flagged as a
localization failure. There is no reviewed factory-label dataset, Canadian-factory
fine-tuning or held-out detection accuracy. The 44 tests check software behavior,
not factory-detection performance. Shared class-dashboard integration still awaits
access. See [requirements status](REQUIREMENTS.md) for the remaining course work.

## Dataset scope

Current inventory: a fixed 2024 NPRI snapshot, not a multi-year or live inventory.
Historical NPRI data exist at the publisher but have not been imported. Satellite
analysis currently uses a summer-2024 Sentinel-2 composite. See [sources](SOURCES.md).

## Progress 4 — December 7

Work began after Aarya explicitly requested final delivery on December 7. The final
entry point is a Python-authored Streamlit tool with an external-ZIP Colab notebook
and separate-tab UI. The Colab run passed 53 software tests and executed three new
preselected GEE/PyTorch cases; all three returned flagged scene-spanning proposals.
Five inventory cases and saved-image threshold sensitivity were also reproduced.
The final-delivery folder contains the report, digital poster and supporting
materials. See [final verification](FINAL_VERIFICATION.md), [user manual](USER_MANUAL.md)
and [maintenance map](MAINTENANCE_MAP.md). Factory-specific training and independent
detection accuracy remain unestablished and are not claimed as completed.
