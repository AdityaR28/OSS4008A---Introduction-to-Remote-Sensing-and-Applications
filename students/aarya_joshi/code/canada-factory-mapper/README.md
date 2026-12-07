# Canada Factory Mapper

**Aarya Joshi | OSS4008A | Project 2: Where are industries in Canada? Major factories**

**November 23 update:** the Colab backend now retrieves real GEE Sentinel-2 imagery,
runs a pinned pretrained PyTorch Grounding DINO model, and overlays geographic
proposal boxes with image previews and GeoJSON export. Live GEE retrieval and
model execution were verified in Colab. This is zero-shot inference, not a
fine-tuned/validated Canadian-factory detector. Scene-spanning boxes are flagged
as low-quality proposals. See the current section in RA_MEETING_GUIDE.md.

Updated after Progress 2 RA feedback: map filter buttons, box selection, and a
right-hand trained-intent AI chatbot. A Python reference-data backend connected to a
standalone dashboard with a versioned JSON API. The shared course dashboard
already exists, but its repository access and integration agreement are pending.

## Start here

See [docs/PROGRESS_MEETINGS.md](docs/PROGRESS_MEETINGS.md) for the three meeting
checkpoints, their notebooks, verification evidence and original commits.
Progress 3 was presented on November 23; Progress 4 work is deferred until Aarya
asks to begin. This records meeting status, not completion of all course requirements.

Read [RA_MEETING_GUIDE.md](RA_MEETING_GUIDE.md) for today's demonstration, the files
to show, and the concepts to explain. Open [notebooks/Progress_2.ipynb](notebooks/Progress_2.ipynb)
for the corrected ZIP-upload notebook. [Progress_3.ipynb](notebooks/Progress_3.ipynb)
is the main live GEE/PyTorch notebook for November 23. Progress 1 is retained as earlier evidence.
See [docs/REQUIREMENTS.md](docs/REQUIREMENTS.md) for PDF requirements versus actual status.
See [docs/INTEGRATION.md](docs/INTEGRATION.md) for the API handoff to the RA.
The [private demonstration dashboard](https://aarya-canada-factory-mapper.urbanserval2.chatgpt.site)
can be screen-shared. Its **View recorded GEE test (not live)** button replays the
actual saved November 23 case, including its known localization failure warning.
Only Colab runs new GEE/PyTorch inference. The old saved screenshot in docs is historical;
the current live screenshot is `docs/progress3-live-preview.png`.
The saved map is [results/factory_candidates_map.html](results/factory_candidates_map.html).
Download the HTML to view it; GitHub displays its source rather than running it.

## What works now

- Download an auditable snapshot of the official ECCC NPRI facility layer.
- Keep reporting-year 2024 candidates using the source's named manufacturing sectors.
- Validate coordinates, remove duplicate NPRI facility IDs, and record exclusions.
- Export CSV, GeoJSON, province/sector counts, and a clustered interactive map.
- Select 30 pilot candidates across sectors in Greater Toronto and Hamilton.
- Prepare satellite tile requests with proposed geographic training/validation/test groups.
- Check the structure and bounds of future LabelMe rectangle annotations.
- Serve a real Python API for combined search/province/sector/pilot/bounds filters,
  facility details, GeoJSON, CSV export, and explicit project status.
- Explore the same API data in a responsive map/table dashboard.
- Provide a bounded, opt-in Colab imagery verification step and satellite layer route.
- Run the real pretrained vision model on a pilot image or a drawn box (max 5 km per side).
- Display unreviewed geographic proposals separately from inventory points; export real model output.
- Route “analyze selected area” from the chatbot to the vision pipeline in Colab.
- Optionally analyze a zoomed-in view after map movement; off by default.

The private hosted demo serves the same dashboard and Python-prepared snapshot
through a hosting adapter. It does not run Python or authenticate Earth Engine.
The Python/Colab version is the primary backend and can enable imagery after sign-in.

These are **inventory reference locations**, not satellite detections or verified
factory boundaries. NPRI is a reporting inventory, so it is not a complete list of
factories. It does not establish that a site meets a size definition of "major."
That definition needs agreement with the instructor. The service returned implausible
NAICS values for manufacturing sites, so this first version preserves the raw values,
marks them unverified, and uses an explicit list of sector names. "Other Manufacturing"
may include ambiguous sites and must be manually reviewed. Petroleum/coal manufacturing
is provisionally excluded to keep the pilot focused on other factories.
This scope choice is configurable and is not a course requirement.

## Run locally

Python 3.10 or later:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m factory_mapper.pipeline
python -m unittest discover -s tests -v
python -m factory_mapper.server
```

Open the printed dashboard URL (`http://127.0.0.1:8765/`). The reference-data API
and dashboard use the Python standard library; Folium is needed only to regenerate
the older standalone HTML map. The new dashboard gets data from `/api/facilities`.

The included source snapshot supports rerunning the data pipeline without a
network request. Map JavaScript, styles, and OpenStreetMap tiles need internet.
For a standard-library-only run, use `python -m factory_mapper.pipeline --no-map`.
To update the official snapshot, use `python -m factory_mapper.pipeline --refresh`.
Refreshing can change results; the manifest records retrieval time and SHA-256 hashes.

On some managed Macs Python cannot use the local certificate store. The downloader
then tries system `curl` with certificate verification enabled. It never disables TLS.

## Run in Google Colab

1. Upload `notebooks/Progress_3.ipynb` into Colab for the live AI demonstration.
2. Download `colab/canada-factory-mapper-backend.zip` from GitHub (click **Raw / Download raw**),
   then run section 1 and select it in the upload picker. If the picker fails,
   use Colab's left Files pane → Upload, then rerun section 1. Renamed `(1)` ZIPs work.
   Do not upload individual Python files. The backend is no longer embedded in the notebook.
3. Run sections in order: dependencies, tests, Google sign-in, image retrieval,
   pretrained model inference, server, and the map's Colab new-tab link.
4. In the map: clear filters → Pilot sites → Table view → inspect a pilot → Analyze selected area.
   Alternatively draw a small box, or ask the chatbot “analyze selected area”.
5. Orange boxes are unreviewed model proposals. A scene-spanning box is flagged;
   do not present it as a confirmed factory. The first 689 MB weight download can take minutes.
6. Keep the runtime connected. Section 9 saves real images/provenance/GeoJSON in the session.
   The old Progress 2 notebooks remain inventory-first demos with optional imagery.

An Earth Engine project ID identifies a Google Cloud project. Authentication and
registered Earth Engine access are separate requirements. Live project access and
one real image were verified on November 23; each new runtime still needs sign-in.
No Drive export is started by Run all.

## Backend layout

```text
config.json                     Study area, year, exclusions, imagery settings
factory_mapper/
  pipeline.py                   Download -> validate -> filter -> select -> export
  earth_engine.py               Optional imagery composite, map layer, Drive export
  annotations.py                LabelMe structure and rectangle checks
  service.py                    Filtered data service and API response contracts
  server.py                     Python HTTP routes and optional imagery connection
dashboard/                      Map/table UI and private-hosting API adapter source
data/raw/                       Original API snapshot with provenance
data/images/                    Future image tiles (empty at Progress 1)
data/annotations/               Future reviewed labels (empty at Progress 1)
notebooks/Progress_2.ipynb       Current API/dashboard demo and optional imagery check
results/                        Generated map, data, image requests, and summary
docs/                           Architecture, annotation plan, milestones, sources
tests/                          Data integrity and annotation validation checks
```

## Map assistant (separate from the satellite detector)

The Python-trained TF-IDF classifier recognizes eight map-command intents from 67
examples. Browser inference routes supported questions to the actual facility API:
filter, count, summarize sectors, explain a selected record, reset, help, GEE, status.
It is not a general-purpose LLM, sends no messages to an external AI provider, and
requires no AI API key. It can trigger the separate real pretrained vision pipeline;
the custom Canadian-factory detector is not fine-tuned or accuracy-validated.

Rebuild: `python -m factory_mapper.intent_model`, then
`python tools/build_progress2_notebook.py` and `python tools/package_backend.py`.
Run `python -m unittest discover -s tests -v`.
To check the browser engine against the actual hosted adapter without a browser:
`python tools/build_dashboard_site.py --site-dir /tmp/factory-map-test-site`, then
`node tests/assistant.test.mjs /tmp/factory-map-test-site/worker/index.js` (Node 22+).

## Next stages

Get satellite imagery and inspect whether factories are distinguishable at 10 m.
Manually verify reference points against images, label factories, and add difficult
negative examples such as warehouses, malls, and parking areas. After that, fine-tune
a PyTorch detector, evaluate it on geographically separated sites, and connect
predictions to the shared course UI. See [docs/PLAN.md](docs/PLAN.md).

The pretrained detector and authenticated Earth Engine retrieval were exercised
in Colab on November 23. No Canadian-factory fine-tuning or detection accuracy
result is claimed. See [docs/PROGRESS_3_VERIFICATION.md](docs/PROGRESS_3_VERIFICATION.md)
for current evidence; [docs/VERIFICATION.md](docs/VERIFICATION.md) records Progress 1.

## Sources and licence status

Facility data: Environment and Climate Change Canada, National Pollutant Release
Inventory, reproduced under the [Open Government Licence - Canada](https://open.canada.ca/en/open-government-licence-canada).
This is an adapted educational product, not an official Government of Canada product.
Imagery, when acquired, is governed by Copernicus terms. Code licensing awaits the
instructor's decision as specified in the course brief. See [docs/SOURCES.md](docs/SOURCES.md).

The backend and documentation were prepared with AI assistance. Aarya should
review the code and understand the workflow before presenting it. Development history
records the actual preparation date; it does not imply earlier weekly progress.
