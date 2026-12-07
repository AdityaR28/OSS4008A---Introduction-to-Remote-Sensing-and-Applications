# Canada Factory Mapper — Final Delivery

Aarya Joshi, OSS4008A, December 7, 2026

An interactive Python tool for exploring Canadian manufacturing candidates,
retrieving Sentinel-2 imagery and reviewing pretrained image-model proposals.

## Start here

Use [notebooks/Final_Delivery.ipynb](notebooks/Final_Delivery.ipynb) in Google Colab.
It downloads a hash-verified external backend ZIP, installs dependencies, reproduces
the pipeline/tests, authenticates GEE, runs three cases and opens the final
Python-authored Streamlit website in a **new browser tab**.

- [User manual](docs/USER_MANUAL.md)
- [Maintenance map and release procedure](docs/MAINTENANCE_MAP.md)
- [Final verification and limitations](docs/FINAL_VERIFICATION.md)
- [Final report and digital poster](delivery/)
- [Progress 1–3 history](docs/PROGRESS_MEETINGS.md)
- [Sources and temporal coverage](docs/SOURCES.md)

The live website needs the connected Colab runtime. It is not a permanent hosted
Python service. Each user needs their own authorized GEE account/project for new
imagery requests. The inventory and clearly labelled saved cases work without a
new imagery request. The default project ID identifies Aarya's project; it is not
an API key or a grant of access.

## What the tool does

- Searches, filters and exports a fixed 2024 NPRI manufacturing-candidate snapshot.
- Displays 2,333 candidates across ten represented provinces and 30 pilot sites.
- Combines province, sector, search, pilot and bounded drawn-area filters.
- Offers a map/table, facility details, CSV/GeoJSON exports and selection statistics.
- Runs a small Python TF-IDF intent chatbot for map commands, counts and summaries.
- Retrieves actual summer-2024 GEE Sentinel-2 RGB imagery and runs pinned pretrained
  Grounding DINO Tiny weights through PyTorch.
- Converts pixel proposals into WGS84 polygons, flags scene-spanning boxes, and
  exports real images, model output and source provenance.
- Replays retained actual cases with an explicit “not live” label.

The final app is [final_app.py](final_app.py). Streamlit/Folium generate their
standard browser assets. The older authored HTML/JS dashboard is retained under
dashboard/ for the Progress 2–3 archive and is not the final entry point.

## Verification and scientific limits

53 software tests passed in actual Colab on December 7. Three preselected live
cases (Hamilton, Toronto, Mississauga) all retrieved valid 200 × 200 Sentinel-2
rasters and executed the real model. All three returned scene-spanning boxes.
Those are **localization failures**, not three successfully detected factories.

There is no reviewed Canadian-factory label dataset, factory-specific fine-tuning,
independent precision/recall/AP or calibrated probability. NPRI points are not
image labels or a complete factory census. “Major” has not been established as a
quantitative size class. A higher score threshold does not prove correctness.

The inventory is a fixed 2024 snapshot, retrieved October 19, 2026. Historical NPRI
annual data exist at the publisher but are not imported here. No time slider,
historical change analysis or live monitoring is claimed.

## Run in Colab

1. Open Final_Delivery.ipynb and run sections top to bottom.
2. The public ZIP download is pinned to an immutable class-repository commit and
   SHA-256 checked. Alternatively upload the matching backend ZIP in Files.
3. Install the final, Earth Engine and vision requirements. A CPU runtime works;
   the initial pretrained-weight download is approximately 689 MB.
4. Run the pipeline/tests. Complete Google consent and verify your GEE project.
5. Run the three fixed image cases and launch the website using its new-tab link.
6. Keep Colab connected and download case evidence before the runtime expires.

Google credentials, model weights and authenticated temporary image URLs are not
committed. Never paste credentials into the UI or notebook source.

## Run locally

Python 3.12 or 3.13 is recommended. From this project directory:

~~~bash
python -m pip install -r requirements-final.txt -r requirements-earthengine.txt -r requirements-vision.txt
python -m factory_mapper.pipeline --no-map
python -m unittest discover -s tests -v
streamlit run final_app.py --server.address 127.0.0.1 --server.port 8501
~~~

Inventory/replay can be used without GEE authentication. For live imagery,
authenticate with Earth Engine's supported Python flow and initialize an authorized
Cloud project. The final notebook demonstrates that flow.

## Reproduce the case studies

~~~bash
python tools/run_final_cases.py
~~~

This checks five inventory tasks and re-runs the actual model at thresholds 0.25
and 0.50 on the saved November 23 image. It is new model execution on saved pixels,
not a new GEE acquisition or detection-accuracy experiment.

In an authenticated environment, tools/run_live_cases.py requests new imagery
for fixed pilot indices 0, 10, 20. All outputs, including failures and zero results,
are retained. See results/final_cases/ and results/final_live_cases/.

## Repository and handoff

The class submission is under students/aarya_joshi/. Final app source remains
self-contained in code/canada-factory-mapper/ so relative paths stay valid.
Uploading the submission does not claim a merge into a separate shared dashboard.

Data attribution: Environment and Climate Change Canada, NPRI, under the
[Open Government Licence – Canada](https://open.canada.ca/en/open-government-licence-canada).
Imagery: Copernicus Sentinel-2, accessed through GEE; follow the linked dataset terms.
Basemap: OpenStreetMap contributors. Model: IDEA-Research Grounding DINO Tiny;
pretrained weights are downloaded at runtime.

Prepared with AI assistance. The author should review the implementation and
understand the results before presenting. Git history records actual preparation
and upload dates; no earlier weekly pushes are implied.
