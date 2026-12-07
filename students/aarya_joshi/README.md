# Aarya Joshi — Canada Factory Mapper

OSS4008A, Project 2, final delivery December 7, 2026.

## Final delivery

The final tool is authored in Python using Streamlit/Folium and runs in Google
Colab. Its website opens in a separate browser tab.

- [Final Colab notebook](code/canada-factory-mapper/notebooks/Final_Delivery.ipynb)
- [Final report and digital poster](code/canada-factory-mapper/delivery/)
- [Python application](code/canada-factory-mapper/final_app.py)
- [User manual](code/canada-factory-mapper/docs/USER_MANUAL.md)
- [Maintenance map](code/canada-factory-mapper/docs/MAINTENANCE_MAP.md)
- [Verification and case studies](code/canada-factory-mapper/docs/FINAL_VERIFICATION.md)
- [Backend ZIP](code/canada-factory-mapper/colab/canada-factory-mapper-backend.zip)
- [Complete setup and project scope](code/canada-factory-mapper/README.md)

Run the final notebook top to bottom. It downloads and hash-checks a pinned ZIP,
installs dependencies, runs tests, authenticates GEE and launches the website.
Use your own authorized Google Cloud project for new imagery; the configured
project ID is not an API key or access grant. Keep Colab connected.

## Progress log

This is a retrospective checkpoint log. The class-repository upload occurred on
December 7; it does not imply weekly pushes on earlier dates.

| Checkpoint | Work delivered and evidence |
| --- | --- |
| October 19 — Progress 1 | NPRI reference-data pipeline, 2,333 manufacturing candidates, 30-site pilot, CSV/GeoJSON/map and an imagery/annotation plan. [Notebook](code/canada-factory-mapper/notebooks/Progress_1.ipynb), [verification](code/canada-factory-mapper/docs/VERIFICATION.md). |
| November 9 — Progress 2 | Python API and standalone map/table UI, filters/details/exports. Follow-up added map buttons, box selection, intent chatbot and corrected external-ZIP Colab setup. [Notebook](code/canada-factory-mapper/notebooks/Progress_2.ipynb), [verification](code/canada-factory-mapper/docs/VERIFICATION_PROGRESS_2.md). |
| November 23 — Progress 3 | Actual GEE imagery and pretrained PyTorch model connected to map proposals, previews and downloads; 44 software tests passed in Colab. Known scene-spanning output was flagged. [Notebook](code/canada-factory-mapper/notebooks/Progress_3.ipynb), [verification](code/canada-factory-mapper/docs/PROGRESS_3_VERIFICATION.md). |
| December 7 — final delivery | Python-authored final UI and chatbot, separate-tab Colab website, 53 software tests passing in Colab, five inventory cases, three new live satellite cases, threshold sensitivity/error analysis, user manual, maintenance map, final report and digital poster. See the final-delivery links above. |

## What the results establish

The inventory pipeline and application work. National: 2,333 candidates; Ontario:
1,107; Ontario Chemicals: 186; pilot: 30. The three new satellite cases all ran,
but all returned scene-spanning boxes. They demonstrate poor localization, not
three verified factory detections. No factory-specific training, reviewed image
labels, independent detection accuracy or calibrated probabilities are claimed.

The inventory is a fixed 2024 snapshot. Historical NPRI annual data exist but are
not loaded. The assistant is a small TF-IDF intent classifier, not an LLM. The
historical custom browser UI is archived; final_app.py is the final entry point.
Uploading here does not imply a merge into a separate shared dashboard.

See the [data guide](data/README.md), [results guide](results/README.md) and
[source provenance](code/canada-factory-mapper/docs/SOURCES.md). No Google
credentials, downloaded model weights or temporary authenticated URLs are included.
Prepared with AI assistance.
