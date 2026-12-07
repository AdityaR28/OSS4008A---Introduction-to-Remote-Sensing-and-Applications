# Aarya Joshi — Canada Factory Mapper

OSS4008A · Project 2: Where are industries in Canada? Major factories

This submission preserves the Progress 1–3 project prepared through November 23.
Uploaded to the shared class repository on December 7, 2026. The log below is
retrospective; the upload date does not imply weekly pushes to this repository.
Progress 4 has not been started and is not claimed as completed.

## Open in Google Colab

- [Progress 1 notebook](code/canada-factory-mapper/notebooks/Progress_1.ipynb)
- [Progress 2 notebook](code/canada-factory-mapper/notebooks/Progress_2.ipynb)
- [Progress 3 notebook — live GEE/PyTorch workflow](code/canada-factory-mapper/notebooks/Progress_3.ipynb)
- [Backend ZIP — download raw](code/canada-factory-mapper/colab/canada-factory-mapper-backend.zip)

For the current live workflow, open Progress 3 in Colab and download the backend
ZIP. Upload it through Colab's Files pane, then run notebook sections in order.
The external ZIP contains the backend; do not upload individual Python files.
Authenticate Earth Engine with your own authorized account/project and keep the
Colab runtime connected while viewing its output website. The project ID in the
configuration identifies a project; it does not grant access or replace sign-in.

## Project

The Python backend prepares a 2024 NPRI manufacturing-candidate inventory and
serves map filtering, record details and exports. The standalone Leaflet interface
includes region/sector/pilot/box controls and an intent-based chatbot. In Colab,
GEE Sentinel-2 images can be analyzed by a pretrained Grounding DINO PyTorch model,
with unreviewed geographic proposals and downloadable images/GeoJSON.

The backend, imagery, model execution and notebook workflow run in Python/Colab.
HTML/CSS/JavaScript files are the existing browser interface, not Python analysis.
This upload preserves the demonstrated implementation; it does not assert that
the standalone UI has been merged into the shared course dashboard.

## Progress log

| Checkpoint | Work and evidence | Status at that checkpoint |
| --- | --- | --- |
| October 19 — Progress 1 | NPRI ingestion, validation, 2,333 manufacturing candidates, 30 Toronto–Hamilton pilot sites, CSV/GeoJSON/map outputs and an imagery/annotation plan. [Verification](code/canada-factory-mapper/docs/VERIFICATION.md). | Reference-data backend; satellite detector not implemented. |
| November 9 — Progress 2 | Python API connected to standalone dashboard. Follow-up added map filter buttons, box selection, a right-side intent chatbot and external-ZIP Colab setup. [Verification](code/canada-factory-mapper/docs/VERIFICATION_PROGRESS_2.md). | Working inventory UI/API; course dashboard merge pending. |
| November 23 — Progress 3 | Actual authenticated GEE imagery, pretrained PyTorch inference, mapped proposals, image preview/downloads, chatbot-triggered analysis and 44 software tests passing in Colab. [Verification/error analysis](code/canada-factory-mapper/docs/PROGRESS_3_VERIFICATION.md). | Integration demonstrated; first box was scene-spanning and flagged as a localization failure. |
| December 7 — shared-repository upload | Published the existing Progress 1–3 materials here with their original evidence and limitations. | Documentation/upload only; no Progress 4 implementation. |

No Canadian-factory fine-tuning, reviewed training-label dataset or held-out
detection accuracy is claimed. The 44 tests check software behavior, not detection
quality. Inventory points and model proposals are separate; neither establishes
verified factory boundaries. The assistant is a small intent classifier, not an LLM.

## Data and results

- [Data guide](data/README.md): fixed 2024 NPRI snapshot; no historical years imported.
- [Results guide](results/README.md): inventory outputs and actual recorded vision case.
- [Full source and setup](code/canada-factory-mapper/README.md)
- [Requirements status](code/canada-factory-mapper/docs/REQUIREMENTS.md)
- [Source provenance](code/canada-factory-mapper/docs/SOURCES.md)

The source project used for this upload is commit
`a9d7a5b7e95396ba966cd6ff7cc8fd159933cd7e` of
`jaarya7/canada-factory-mapper`. Original commit links in the detailed history may
require access to that private repository; all submitted files are included here.
No Google credentials, model weights or temporary authenticated URLs are included.
The project was prepared with AI assistance.

