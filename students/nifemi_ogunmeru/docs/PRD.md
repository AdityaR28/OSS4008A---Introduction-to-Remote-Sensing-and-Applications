# PRD – Project 8: Where Are the Airports in Canada?

**Course:** OSS4008A – Introduction to Remote Sensing and Applications (Carleton University)
**Owner:** Nifemi Ogunmeru (individual project, no group work)
**Instructor:** M. Hamed Mozaffari | **Research Assistant (progress reviews):** Aditya Rawal
**Version:** 1.9 (final) | **Date:** 2026-12-05
**Status:** Final. Describes the delivered product (Dec 7 delivery); §6.5 gives the final status of every requirement. Earlier rows of the decision log are kept as history.

---

## 1. Summary

Build an interactive, web-ready map of Canadian airports and related aviation facilities on Google Earth Engine (GEE), with an AI component working on satellite imagery, packaged as a module that plugs into the class-wide shared dashboard (one comprehensive tool made of all students' projects).

The project is graded by the instructor's discretion (up to 15% of the final grade) on quality, functionality, presentation, consistent progress and reporting, challenges and solutions, and how clean and understandable the work is for an end user.

## 2. Background and context

- The instructor's brief assigns each student one topic. Mine is **#8: "Where are infrastructures in Canada (interactive Map of Industries) – Airports and airplanes."**
- Every topic follows the same four phases (Backend → GEE map notebook → UI integration → assessment/case studies).
- All projects are merged at the end into one web-based dashboard (map on the right, AI chat/analysis panel on the left, one button per project along the bottom). For this year the map **reloads fully** when a project button is pressed; a shared background map (like windy.com) is a future goal.
- Time window is shorter than it sounds. The course runs about four months, but my **final delivery date is Dec 7, 2026**, which is roughly 7 weeks after the first review on Oct 19.

### 2.1 Decisions made so far
| Date | Decision | Reason |
|---|---|---|
| 2026-10-15 | Scope the project to **airport locations** across Canada and **skip full airplane detection** | Sentinel-2 (10 m) is too coarse to detect individual aircraft; sub-metre imagery is not free at national scale; focus on doing the airport part well |
| 2026-10-15 | Use **OurAirports** open data as the primary airport source | Single clean CSV, public domain per its own statement, includes type, codes, coordinates |
| 2026-10-15 | Clean junk rows (entries labelled "(Duplicate)" and "large airports" without an IATA code) | Found 2 junk rows that would have shown a fake major airport |
| 2026-10-15 | **Propose** a tiered plan (core map, AI component, stretch) **[TO CONFIRM]** | The brief expects an AI model in the pipeline; a plain CSV plot risks being read as incomplete |
| 2026-10-18 | Rebuilt notebook 01 step by step and verified it in Colab (fresh runtime, no errors) | Earlier version had never been run in Colab |
| 2026-10-18 | Show airport type by **colour only**; drop the point-size setting | geemap ignores point size for FeatureCollection layers; keeping layers as FeatureCollections keeps click info (inspector) working. Large airports drawn last so they stay on top |
| 2026-10-18 | Print junk rows before removing them | A future data refresh must not silently drop a real airport |
| 2026-10-19 | **Progress 1 review:** RA approved the project. RA asked to look further into **airplane detection** (part of the project scope) and try other models. Decision #1 (skip airplane detection) is **reopened**: aircraft detection moves from "stretch" to "investigate now" | RA feedback at Oct 19 review |
| 2026-10-27 | Moved the project into the course repository (`students/nifemi_ogunmeru/`, with `code/`, `data/`, `results/`); weekly progress log kept in the folder README | TA email of Oct 27 |
| 2026-10-27 | Datasets must be **primarily Canadian**; non-Canadian data only when no Canadian data exists. Own datasets allowed (annotation with LabelMe) | TA email of Oct 27 |
| 2026-11-04 | Imagery for airplanes switched from Sentinel-2 (10 m) to **Ontario open aerial imagery (~20 cm, Land Information Ontario)**; Sentinel-2 kept only as a comparison layer | Planes clearly visible at YOW in the aerial imagery, blobs in Sentinel-2; open and Canadian |
| 2026-11-07 | Aircraft detection scoped as a **case study on Ontario airports** (Quebec as a possible test region); map stays national | No free, current, sub-metre imagery covers all of Canada (BC orthophotos are paid) |
| 2026-11-07 | Map packaged as one function, `build_airport_map()` | Shared-UI framework not announced yet; a single entry function fits any framework |
| 2026-11-09 | **Progress 2 review:** RA accepts an Ontario focus for plane detection if no better combination of open regional datasets exists; the UI must follow the course document's "Draft for the project UI schema" (behind schedule on the UI milestone) | RA feedback at the Nov 9 review |
| 2026-11-09 | Imagery plan: **deploy detection on Ontario aerial imagery; train on Ontario plus a few US NAIP airports** (0.6 m, public domain, in Earth Engine); Quebec, Calgary and Edmonton listed as future improvements | No open national sub-metre source; the course document allows US data when Canada has none |
| 2026-11-09 | UI built with **Streamlit** on Colab (`code/02_streamlit_ui.ipynb`), served through a Cloudflare quick tunnel; map with folium + streamlit-folium | Course document suggests Flask/Streamlit; streamlit-folium returns drawn boxes to Python. Colab's built-in port link did not work with Streamlit |
| 2026-11-09 | Dashboard speed: 5 GeoJSON layers on a canvas instead of 2,477 markers; map built once (cached) and drawn from a fresh copy each run; one page run per action | First version was very slow; reusing the same cached map object broke the map after a page refresh |
| 2026-11-18 | Labelling with the **free open-source LabelMe** (pip, Python 3.12) instead of the paid labelme.io app | Same tool the course document names; the paid app only bundles the installation. Python 3.14 lacked the `onnxruntime` dependency |
| 2026-11-18 | Training chips: 1024 × 1024 px at zoom 19 (~0.21 m per pixel) over **OpenStreetMap apron outlines** at 7 Ontario airports (YYZ, YOW, YTZ, YHM, YKF, YXU, YOO), max 40 chips per airport | Planes park on aprons; avoids labelling hundreds of empty chips; mix of airliners, turboprops and small aircraft |
| 2026-11-21 | Label rule: one box per plane, tight to the aircraft without its shadow; partial planes at chip edges and static display aircraft are labelled; chips without planes are kept as negatives (each airport fully checked) | The model learns appearance only; consistent rules give clean training data |
| 2026-11-21 | **US NAIP not used** for training: Ontario labels alone gave 173 planes | Time before Progress 3; Ontario data was sufficient and is Canadian |
| 2026-11-21 | Model: **Faster R-CNN ResNet-50 FPN v2** (COCO-pretrained, torchvision), fine-tuned for one class, 20 epochs, rotations and mirrors as augmentation, 80/20 split by chip | Standard, well-documented detector with an open licence (BSD), runs on a free Colab T4 GPU. Test: precision 0.88, recall 0.97, F1 0.92, AP50 0.99 |
| 2026-11-21 | Dashboard detection: drawn box (Ontario only, up to ~36 chips ≈ 1 km) → same chip grid as training → model → planes split across chips merged → red boxes on the map; default confidence 0.7 with an Apply button | Keeps detection fast and consistent with training; the Apply button stops rapid changes from freezing the map |
| 2026-11-21 | `reset` and the project button reset the whole dashboard (view, drawn boxes, detections, confidence, chat) | Feedback from testing: reset only moved the map |
| 2026-11-23 | **Progress 3 review:** AI demo accepted; RA asked to tune the model so it does not detect objects that are not aircraft (shadow of a display aircraft at Kingston) | RA feedback |
| 2026-11-30 | Unseen-airport test set: 120 chips at Kingston (YGK), Windsor (YQG), Peterborough (YPQ), labelled by hand (42 planes); never used for training | A fair measure of false alarms on new airports |
| 2026-11-30 | **Detector version 2** (notebook 05): all 231 plane-free chips in training + hard-negative mining (15 chips that fooled version 1, shown 3×); same test chips as version 1 | Unseen airports at confidence 0.7: false alarms 18 → 7, recall 1.00 → 0.98, F1 0.82 → 0.91. Dashboard switched to version 2 |
| 2026-11-30 | Brightness-based **shadow check rejected** | Some real planes are darker than their surroundings; a cut-off keeping 99% of real planes (−59) removed no false alarms on the unseen airports and one real plane on the held-out chips |
| 2026-11-30 | Model work frozen for the final delivery; residential rooftops as extra negatives recorded as a future improvement | One week left for case studies, user manual, poster and maintenance map |
| 2026-12-01 | Final-delivery requirements (RA, Dec 1): one folder with Colab code, README, final report (summary + user manual + case studies, with screenshots), maintenance map, printed poster; UI must open in a new tab and have filters (reference: Windy.com) and a time slider if the project has a history | Drives the last week's work |
| 2026-12-01 | Dashboard extras: English/French switch for the whole page and assistant; **Detect planes in view** button (runs the AI on the visible area) | Chosen by me as the novel ideas for the top grade (the brief lists multi-language as a novel idea) |
| 2026-12-01 | **Filters** above the map: airport type, province/territory (flies there), scheduled passenger service only (295 facilities) | RA requirement; counts in the panel follow the filters |
| 2026-12-01 | **Time slider tried and dropped**: a Sentinel-2 summer picture per year (2019–2026) was built, but its imagery did not display in the dashboard | The airport list and the Ontario imagery are each one current snapshot, so the project has no history for a slider; the requirement applies only to projects with a history |
| 2026-12-01 | No separate slide deck for Dec 7 | Decided by me |
| 2026-12-05 | Poster is **digital only**: uploaded to `docs/poster.pdf` with the other documents (no printed copy) | RA answer by email, Dec 5 |
| 2026-12-05 | All deliverables uploaded to the course repository: code, README, final report (`docs/Final_Report.pdf`, 22 pages), maintenance map, poster, licences | Final delivery complete before Dec 7 |

## 3. Goals and non-goals

### Goals
1. Show every active airport, heliport and seaplane base in Canada on an interactive GEE map, classified by type, with useful information on click.
2. Include a real, honestly scoped **AI component** that uses satellite imagery (see §7).
3. Deliver a module that follows a common standard so it can merge into the shared dashboard without rework.
4. Keep a clean, well-documented, regularly updated GitHub folder, since progress is evaluated through it.
5. Produce all required deliverables on time (see §10).

### Non-goals (this year)
- Canada-wide detection of individual aircraft.
- Real-time flight tracking or live aircraft data.
- A custom shared background map across all projects (future work).
- Any non-Python implementation.

## 4. Users and stakeholders

| Stakeholder | Needs |
|---|---|
| Instructor (Mozaffari) | A functional, clean, mergeable tool; evidence of learning; discretionary grading |
| RA (Aditya Rawal) | Regular GitHub updates; clear progress at each 9-minute review; achievable plan |
| End user (non-expert, e.g. industry or planner) | Simple map, clear legend, easy information, minimal clicks, understandable report |
| Future students | Documented, modular code that can be maintained and extended |
| Me | A project I can explain in detail and put on a résumé (data pipeline, back-end, front-end, GitHub workflow) |

## 5. Scope tiers

| Tier | Content | Status |
|---|---|---|
| **Core (must)** | Cleaned airport dataset → GEE FeatureCollection → interactive map with type layers, click info, legend, summary statistics, filters | **Delivered:** notebook 01 (GEE map) and the dashboard (notebook 02) |
| **Aircraft detection (should, RA request 2026-10-19)** | Detect aircraft at selected Canadian airports. Test (1) a pretrained aerial "plane" detector on open high-resolution orthoimagery and (2) the same on Sentinel-2 at 10 m, to measure what resolution is actually needed | **Delivered:** Faster R-CNN detector on open 20 cm Ontario imagery (version 2: 41 of 42 planes, 7 false alarms at 3 unseen airports); Sentinel-2 at 10 m shown to be too coarse |

## 6. Functional requirements

Priority: **M** = must, **S** = should, **C** = could.

### 6.1 Map and data
| ID | Requirement | Pri | Acceptance criteria |
|---|---|---|---|
| FR-1 | Display all active Canadian airports as interactive points, styled and toggled by type | M | Five type layers; large and medium on by default; layer control works |
| FR-2 | Click a point to see name, ident, IATA/ICAO, type, municipality, province, elevation, scheduled service | M | Inspector or popup shows all listed fields |
| FR-3 | Legend explaining colours | M | Legend visible and accurate |
| FR-4 | Filter by type, province, and scheduled service | S | Map updates within a few seconds |
| FR-5 | Search by name or code, then zoom to the result | S | Typing a valid code (e.g. YOW) centres the map |
| FR-6 | Draw a box or pick a location and list/count airports inside | S | Count matches a pandas check on the CSV |
| FR-7 | Summary panel with counts by type and province | S | Numbers match the cleaned CSV |
| FR-8 | Satellite basemap option (e.g. Sentinel-2 mosaic) | S | Toggle on/off without errors |
| FR-9 | Runway geometry from OpenStreetMap `aeroway` data for major airports | C | Runway lines render for selected airports; ODbL attribution included |

### 6.2 AI component (delivered, see §7)
| ID | Requirement | Pri | Acceptance criteria |
|---|---|---|---|
| FR-10 | Documented dataset of imagery chips and labels (with licences and sources) | M (if AI is confirmed) | Folder with images and labels plus a data card |
| FR-11 | Train or fine-tune a small PyTorch model in Colab, with metrics reported | M (if AI is confirmed) | Reproducible notebook; metrics on a held-out set |
| FR-12 | Run inference on a user-selected area and overlay results on the map | S | Selecting an airport area shows model output within an acceptable time |
| FR-13 | Compare AI output to the CSV and flag discrepancies | S | List of mismatches with a short explanation |

### 6.3 Integration (shared dashboard)
| ID | Requirement | Pri | Acceptance criteria |
|---|---|---|---|
| FR-14 | Expose the map through one entry function with a documented interface (inputs, outputs) | M | Another notebook can import and call it (the shared interface was never specified; see §6.5) |
| FR-15 | Keep UI-independent logic (data, model, map layers) separate from UI code | M | Modules importable without running UI |
| FR-16 | Follow the shared UI layout: map on right, AI/analysis panel on left, project button at bottom | S | Matches the instructor's sketch |

### 6.4 Documentation and process
| ID | Requirement | Pri |
|---|---|---|
| FR-17 | README with data sources, cleaning steps, how to run, status log | M |
| FR-18 | User manual for a non-expert | M |
| FR-19 | Case-study testing results | M |
| FR-20 | Maintenance and future-improvement plan, as a map or diagram | M |
| FR-21 | Poster (digital, confirmed by the RA on Dec 5) | M |
| FR-22 | GitHub folder updated at least weekly, with papers, datasets and files organised | M |

### 6.5 Final status of the requirements (Dec 5)
| ID | Status | Where / note |
|---|---|---|
| FR-1 | Done | Five type layers in notebook 01 and in the dashboard; layer menu and type filter |
| FR-2 | Done | Popup: name, type, IATA/ICAO codes, municipality and province, elevation, scheduled service (English or French) |
| FR-3 | Done | Legend in notebook 01; colour key in the user manual; layer names in the dashboard menu |
| FR-4 | Done | Filter bar above the dashboard map: type, province/territory, scheduled passenger service only |
| FR-5 | Done | Type an IATA or ICAO code in the assistant (e.g. `YOW`) and the map flies there |
| FR-6 | Done | Draw a box: count, bar chart by type and table of main airports; counts follow the filters |
| FR-7 | Done | Panel counts by type for Canada, a province or a box; the assistant answers counts by province or type |
| FR-8 | Partly | Ontario aerial imagery (~20 cm) layer in the dashboard; Sentinel-2 comparison in notebook 01. A Sentinel-2 year slider was built but dropped (imagery did not display) |
| FR-9 | Not done | Recorded as future work |
| FR-10 | Done | `data/plane_labels/`, `data/plane_labels_unseen/`, chip indexes; sources and licences in `LICENSE_AND_DATA.md`; images re-created by notebook 03 |
| FR-11 | Done | Notebooks 04 and 05; metrics in `results/` and the final report |
| FR-12 | Done | Draw a box or press *Detect planes in view* on an Ontario airport: red boxes with confidence |
| FR-13 | Not done | Plane detection does not change the airport list; recorded as future work |
| FR-14 | Partly | The dashboard is one Streamlit app laid out on the course UI draft, ready to merge; there is no separate importable function because the shared interface was never specified |
| FR-15 | Partly | Data cleaning, training and evaluation live in their own notebooks; the detection and map functions sit inside the app file |
| FR-16 | Done | Assistant left, map right, project buttons at the bottom |
| FR-17 | Done | `README.md` |
| FR-18 | Done | User manual, part 2 of `docs/Final_Report.pdf` |
| FR-19 | Done | Case studies, part 3 of `docs/Final_Report.pdf` |
| FR-20 | Done | `results/maintenance_map.png` |
| FR-21 | Done | `docs/poster.pdf` (36 × 48 in, digital) |
| FR-22 | Done | Weekly progress log in the README; folder organised into `code/`, `data/`, `docs/`, `results/` |

Added beyond the original requirements: English/French switch for the whole dashboard and assistant; *Detect planes in view*; full dashboard reset; confidence setting.

## 7. AI component design

**Update 2026-10-19:** at the Progress 1 review the RA asked to pursue **aircraft detection** with higher-resolution imagery, since airplanes are part of the project scope. Aircraft detection (old option C) is now the main AI direction; options A and B below are fallbacks if it proves infeasible.

**Why resolution matters:** a Boeing 737 (~40 m) is about 4 pixels in Sentinel-2 (10 m), about 13 pixels at 3 m, and 50+ pixels below 1 m. Detectors need roughly 10+ pixels across an object.

| Candidate imagery / data | Resolution | Canadian? | Licence | Notes |
|---|---|---|---|---|
| Ontario open orthophotos (Geospatial Ontario) | 16–50 cm | Yes | Open Government Licence – Ontario | Aerial, not satellite; settled Ontario incl. Eastern Ontario |
| Planet SkySat public sample (GEE) | 0.8 m | Coverage to check | CC BY 4.0 | 2014–2016 only |
| PlanetScope (Planet Education & Research, Basic) | ~3 m | Yes | Non-commercial research | 3,000 km²/month, 30-day delay |
| RarePlanes (labelled aircraft) | Very high (WorldView-3) | No | CC BY-SA 4.0 | Training data only if no Canadian labelled set exists |
| Own labelled set (LabelMe on Ontario orthophotos) | 16–50 cm | Yes | Own | Encouraged by the TA (Oct 27 email) |

**Earlier options (now fallbacks):**

| Option | Idea | Pros | Cons / risks |
|---|---|---|---|
| **A. Airport-type check** | Classify Sentinel-2 chips around each airport (paved runway / gravel or grass strip / water / not visible) and compare with the CSV's type | Cheap labels, clear story ("verify the database with imagery") | Heliports and tiny strips are only a few pixels at 10 m |
| **B. Runway/airport-surface segmentation** | Train a small segmentation model on Sentinel-2 chips, using OpenStreetMap runway polygons as free (weak) labels | Avoids manual annotation; directly visual on the map | OSM labels contain errors; narrow runways are 3–6 pixels wide at 10 m |
| **C. Aircraft detection at a few big airports (stretch)** | Fine-tune a pretrained detector on an existing annotated aircraft dataset, run on high-resolution imagery | Matches the brief's original idea | Needs high-resolution imagery and licensing; heavy compute; time risk |

**Implemented (Nov 16–22):** own labelled dataset on Ontario aerial imagery (272 chips, 173 planes, LabelMe) → Faster R-CNN fine-tuned in PyTorch on Colab (notebook 04) → connected to the dashboard's draw-a-box tool (notebook 02).

| Test (20 held-out chips, 31 planes) | Precision | Recall | F1 | AP50 |
|---|---|---|---|---|
| IoU ≥ 0.5, confidence ≥ 0.5 | 0.88 | 0.97 | 0.92 | 0.99 |

Unseen-airport check: Kingston (YGK), not in the training data: 6 planes detected (average confidence 0.93). Limitations: small test set from the same airports as training; Oshawa (YOO) dominates the labels; Ontario only.

Dataset licences, availability and terms for any external dataset (including annotated aerial/satellite aircraft datasets) must be **verified before use** and documented in the README.

## 8. Non-functional requirements

- **Language/stack:** Python only. GEE Python API, geemap, pandas, PyTorch (AI), Streamlit for the dashboard (accepted at the Nov 9 review), opened through a Cloudflare quick tunnel.
- **Colab:** every notebook runs **top to bottom without errors on a fresh runtime**.
- **Code quality:** all code commented; sources cited in comments; meaningful names; no secrets in code (project ID is a placeholder).
- **Data:** open data only, **primarily from Canada** (non-Canadian data only when nothing Canadian exists, with the reason documented); licences recorded; data files versioned with a download date; files under 50 MB, large imagery linked or downloaded by code instead of committed.
- **Modularity:** map, data, and AI code in separable modules so the project merges cleanly.
- **Usability:** clear legend, minimal clicks, readable by a non-expert.
- **Performance:** map must stay responsive; avoid heavy server-side computation at national zoom levels (the brief warns about lag at high altitude). Use aggregation or simplification when zoomed out.
- **Reproducibility:** saved notebooks keep outputs visible (Colab: uncheck "Omit code cell output when saving this notebook").
- **Novelty (bonus ideas from the brief):** multi-language interface (EN/FR is natural for Canada) or multi-platform capability.

## 9. Data requirements

### 9.1 Primary dataset: OurAirports
- Source: https://ourairports.com/data/ (CSV also mirrored on GitHub). Re-check licence terms before the final report.
- Cleaning rules (implemented in `code/01_airports_loader_and_map.ipynb`): keep `iso_country == 'CA'`; keep active types (large, medium, small airports, heliports, seaplane bases); drop "(Duplicate)" rows and large airports with no IATA code; bounding-box check on coordinates.
- Result on the 2026-10-18 download: **2,477** facilities.

| Type | Count |
|---|---|
| Large airport | 15 |
| Medium airport | 233 |
| Small airport | 1,254 |
| Heliport | 525 |
| Seaplane base | 450 |

295 facilities have scheduled passenger service. Counts by province: ON 734, BC 404, AB 347, QC 303, SK 187, MB 153, NT 79, NS 72, NL 53, NU 50, YT 48, NB 42, PE 5.

### 9.2 Candidate secondary datasets
| Dataset | Use | Notes |
|---|---|---|
| Sentinel-2 surface reflectance in GEE (`COPERNICUS/S2_SR_HARMONIZED`, 10 m, free) | Basemap, AI input chips | Confirm the exact asset ID in the GEE catalog before use; cloud property is `CLOUDY_PIXEL_PERCENTAGE` |
| OpenStreetMap `aeroway` features (runways, aprons, terminals) | Runway geometry, weak labels | ODbL licence: attribution required; fetched outside GEE (Overpass API or an extract) |
| Government of Canada open data (airports/aerodromes) | Cross-check of the CSV | Check format and licence |
| Landsat 8/9 Collection 2 Level 2 (`LANDSAT/LC08/C02/T1_L2`) | Optional context imagery | Apply scale factors (×0.0000275, −0.2) |

### 9.3 Known data-quality issues
- OurAirports is crowdsourced; some rows are stale, duplicated or mislabelled (two junk "large airport" rows already found).
- Many small airstrips and heliports have no codes or elevation.
- Facility type is user-contributed and may be wrong; this is a reason for the AI cross-check.

## 10. Deliverables (from the instructor's brief)

A single folder containing:
1. Web-based application: back-end and front-end code, all runnable on Google Colab.
2. User manual.
3. Code uploaded to the course GitHub folder, with a detailed README.
4. Case-study results of testing the tool on the data.
5. Maintenance and future-improvement plan, drawn as a map (AI may help).
6. Poster of the work (digital; confirmed by the RA on Dec 5).
7. Licence disclaimer (instructor decides).

If merged into the shared tool, everything must follow the same standard and remain functional.

### Evaluation criteria (project track)
Functionality; usefulness and user-friendliness; bugs and errors; presentation; modularity (can merge with other projects); following the terms with regular progress and an active GitHub repository; novel ideas (e.g. multi-language, multi-platform); value of the data pipeline.

### Mandatory rules
Python only; Colab must run top to bottom; all code commented; deployable with minimal bugs using un-licensed data and code (never clarified; everything used is openly licensed and listed in `LICENSE_AND_DATA.md`); if AI is used I must understand how it works in detail and keep it as simple as possible; no ownership claim unless the instructor specifies.

## 11. Current state (as of 2026-12-05)

| Item | Status |
|---|---|
| Project folder | Course repository: `students/nifemi_ogunmeru/` (`README.md`, `LICENSE_AND_DATA.md`, `code/`, `data/`, `docs/`, `results/`) |
| Notebooks 01–05 | Run top to bottom in Colab; every code cell commented |
| `data/` | Cleaned airports (2,477), chip indexes, 52 LabelMe files (215 planes) |
| Dashboard (notebook 02) | Course UI layout; filters; English/French; popups; area summary; rule-based assistant; AI plane detection by box or *Detect planes in view*; confidence setting; full reset; opens in a new tab through a Cloudflare link |
| AI component | Detector version 2 in the dashboard (unseen airports: 41 of 42 planes, 7 false alarms, F1 0.91) |
| Final report | `docs/Final_Report.pdf` (22 pages, uploaded Dec 5): summary, user manual and case studies with screenshots |
| Maintenance map | `results/maintenance_map.png` |
| Poster | `docs/poster.pdf`, 36 × 48 in portrait, digital (uploaded Dec 5) |
| Licences | `LICENSE_AND_DATA.md`; the project's own licence is set by the instructor |

## 12. Timeline

Review checkpoints are Mondays 1:30–3:30 PM (online, 9 minutes each).

| Window | Focus | Milestone |
|---|---|---|
| Oct 15–19 | Verify notebook in Colab, set up GitHub folder, prepare talking points | **Progress 1 (Oct 19):** topic, objectives, datasets, tools, next steps |
| Oct 20–26 | Map polish (legend, filters, stats); AI feasibility spike; lock AI option | |
| Oct 27–Nov 2 | AI data preparation and baseline model; define integration interface | |
| Nov 3–9 | Wrap the map into the shared-UI interface; test | **Progress 2 (Nov 9):** uniform UI connection |
| Nov 10–16 | Train and evaluate the AI model | |
| Nov 17–23 | Integrate AI into the map; testing plan | **Progress 3 (Nov 23):** AI and testing |
| Nov 24–Dec 7 | Case studies, user manual, poster, maintenance map, final cleanup | **Delivery (Dec 7)** |

Other courses will compete for the same weeks, so keep buffer in the last two weeks.

## 13. Risks and mitigations

| Risk | Likelihood | Mitigation |
|---|---|---|
| AI not feasible at 10 m resolution | Medium | Feasibility spike first; fall back to Option A; be explicit about trade-offs in the report |
| Scope mismatch with the brief | Medium | Confirm tiers with the RA on Oct 19 |
| Short real timeline (about 7 weeks) | High | Core first, AI scoped small, stretch only if ahead |
| UI integration unknown | Medium | Ask for the framework and interface early; keep logic separate from UI |
| GEE quota, auth or lag | Medium | Pre-filter data; aggregate at low zoom; cache results |
| Data quality | Medium | Documented cleaning rules; cross-check with a second source |
| Colab session loss or non-reproducible notebooks | Medium | Commit to GitHub often; run top to bottom before each commit |
| Licence ambiguity | Low–Medium | Record licences; ask the instructor about the "un-licensed" wording |
| Competing coursework | High | Weekly plan; protect two buffer weeks |

## 14. Success metrics

- Notebook(s) run top to bottom on a fresh Colab runtime with no errors.
- Map counts match the CSV exactly (2,477 facilities unless the data is refreshed).
- All FR marked **M** are done by Dec 7; **S** items done as time allows.
- AI model has a reproducible training notebook and reported metrics on a held-out set. Numeric targets set after the spike and agreed with the RA.
- GitHub folder updated at least weekly, with a clear README and status log.
- I can explain every part of the code and the AI method in plain language during reviews.

## 15. Open questions for the RA / instructor

1. ~~Is the tiered scope (map plus an AI component on airport imagery, no full aircraft detection) acceptable?~~ **Answered Oct 19:** overall project approved, but airplane detection should be explored with higher-resolution imagery.
2. ~~Which UI framework and integration interface should my module follow?~~ **Answered Nov 9:** follow the course UI draft; Streamlit accepted.
3. What does "un-licensed data and code" mean exactly (open/permissive licences, or no licence at all)?
4. Required structure or naming for the GitHub folder?
5. What evidence of the AI model is expected (metrics, examples, size of dataset)?
6. ~~Poster size and format?~~ **Answered Dec 5:** no printed copy; upload the poster to GitHub with the other documents.
7. Should airports near the border (US side) be included for context?

## 16. Appendix A – Oct 19 meeting outline (9 minutes)

| Time | Content |
|---|---|
| 1 min | Topic: Project 8, interactive airport map of Canada on GEE |
| 2 min | Objectives: airport map; AI component; plug into the shared dashboard |
| 2 min | Datasets: OurAirports, Sentinel-2 in GEE, OSM `aeroway`, optional government data |
| 1.5 min | Tools and methods: Python, GEE API, geemap, pandas, Colab, PyTorch, Flask/Streamlit, GitHub |
| 1.5 min | Next steps and timeline (Nov 9, Nov 23, Dec 7) |
| 1 min | Questions from §15 (especially 1 and 2) |

## 17. Appendix B – Project folder structure (course repository)

Repository: https://github.com/AdityaR28/OSS4008A---Introduction-to-Remote-Sensing-and-Applications

```
students/nifemi_ogunmeru/
├── README.md            project description, deliverables and weekly progress log
├── LICENSE_AND_DATA.md  licences of every dataset and library
├── docs/
│   ├── PRD.md           this document
│   ├── Final_Report.pdf summary + user manual + case studies
│   └── poster.pdf       poster (digital)
├── code/            Colab notebooks (.ipynb)
├── data/            small datasets and CSVs
└── results/         figures, map screenshots, outputs
```
