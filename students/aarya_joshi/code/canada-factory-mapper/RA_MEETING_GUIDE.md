# RA meeting guide — November 23, Progress 3

## Current demonstration: real imagery + pretrained vision AI

Use **Progress_3.ipynb in Colab**, not the hosted snapshot/replay, for the
live AI demonstration. Upload the current backend ZIP via the left Files pane,
then run the notebook top-to-bottom. The ZIP loader, Google sign-in, actual GEE
image retrieval, PyTorch inference, UI image analysis, and GeoJSON download were
exercised in Colab on November 23.

1. Show inventory filters: Canada 2,333; Ontario 1,107; pilot 30.
2. Clear other filters → Pilot sites → Table view → inspect NPRI 109 (Hamilton).
3. Click **Analyze selected area**. Show GEE RGB overlay, orange model proposals,
   score threshold, image preview, provenance, and Download proposal GeoJSON.
4. Show the chatbot's inventory summary; ask **analyze selected area** to trigger
   the separate vision pipeline. Draw a small box as an alternative (max 5 km per side).
5. Explain the first test's limitation: its box covered nearly the whole scene,
   so the software flags it as low quality rather than claiming a correct factory boundary.

Backup if the runtime expires: the private hosted UI can replay the saved real GEE
test case with the button explicitly marked “not live”. The source PNG, annotated
PNG and GeoJSON also exist under results/vision_demo. This is evidence, not a fresh
inference run and not a successful factory-boundary example.

Say: “The end-to-end software is connected to real GEE imagery and a pretrained
PyTorch vision model. It produces unreviewed zero-shot proposals. I have not yet
fine-tuned a Canadian-factory model or measured independent detection accuracy.”

This is real vision integration, but **not completion of the PDF's reviewed-label,
factory-specific training and evaluation work**. The shared class-dashboard merge
also remains pending. Do not call proposals confirmed factories, scores probabilities,
or the chatbot the satellite detector. No Google credentials are committed.

## Archived November 9 notes (historical state)

The following notes describe the prior checkpoint; today's live status is above.

**Aarya Joshi | OSS4008A | Project 2: interactive map of major factories in Canada**

## Where the project currently is

You have a working **reference-data backend connected to a standalone dashboard**.
The Python service lets users search, filter, inspect, and export the inventory.
This now includes map filter buttons, box selection, and a right-side trained-intent
chatbot. Progress 2 demonstrates UI/backend communication; Progress 3 adds AI/testing
preparation for November 23. It does not claim a completed satellite detector.

You do **not** yet have the project merged into the shared class dashboard. You said
the class dashboard exists, but you do not have access yet. That is the next
coordination step with the RA. You also do not have a trained factory detector.

You reported successful Earth Engine sign-in in Colab. Satellite retrieval still
needs the optional verification cell in `Progress_2.ipynb`. Only say imagery works
after it returns a real preview. No Google credentials are present in this package.

| Component | Current evidence | How to describe it |
| --- | --- | --- |
| Facility preparation | 7,715 source records screened into 2,333 candidates | Working reference-data pipeline |
| Pilot selection | 30 Toronto-Hamilton candidates | Places to inspect and acquire imagery |
| Python API | Filtering, details, GeoJSON, CSV and status routes | Working data service for the UI |
| Standalone dashboard | Map/table, search, filters, details and export | Working prototype, separate from class UI |
| Map actions | Region, Sector, Pilot, box, layer visibility, clear | Controls inside the map, per feedback |
| Chatbot | Trained TF-IDF intent model + real API counts | Small explainable language AI, not an LLM or image detector |
| Class dashboard merge | No repository access yet | Awaiting access and interface agreement |
| Earth Engine | Sign-in reported; bounded verification cell provided | Imagery retrieval unverified until run |
| Labels and AI | No reviewed boxes or trained weights | Planned for the AI/testing stage |

## What to have open

1. **The dashboard** - use your private hosted demo for the easiest screen share,
   or launch the Python dashboard from Colab. Show functionality before code.
2. **`notebooks/Progress_3.ipynb`** for the next meeting, or corrected
   **`notebooks/Progress_2.ipynb`** for the UI demo. Both require the external
   **`canada-factory-mapper-backend.zip`** in section 1. It runs the
   pipeline, tests the HTTP API, starts the dashboard, and optionally verifies GEE.
3. **`docs/INTEGRATION.md`** - show the API routes and discuss how the RA wants this
   connected to the class dashboard. This is the handoff document.
4. **`factory_mapper/server.py` and `factory_mapper/service.py`** - show the server
   and filtering logic if the RA asks about implementation.
5. **`results/summary.json` and `results/tile_requests.json`** - show traceable
   dataset counts, the original acquisition date, and the image acquisition plan.

Keep this guide as your own notes. You do not need to present every source file.
GitHub is private, so screen-share it; independent access requires an invitation
you or the RA arrange. No collaborators have been invited automatically.

## Five-minute demonstration

**0:00-0:45 - State the goal and the current stage.**

> My project is to map major factories in Canada using remote sensing. I have a
> reference-data pipeline and a standalone dashboard connected to its API. Right
> now the map shows official inventory candidates. The next steps are satellite
> verification, human labels, and AI detection. I still need access to connect
> this component into the existing class dashboard.

**0:45-2:15 - Show the working interface.**

- Start with all 2,333 candidates. Select Ontario: the count should be **1,107**.
- Choose Toronto-Hamilton pilot with other filters reset: **30 sites**.
- Use the Region and Sector buttons inside the map; clear, then select a box.
- Ask the chatbot “Show factories in Ontario”; expect **1,107**. Clear, ask
  “How many pilot sites are there?”; expect **30**. Ask for a sector summary.
- Switch to Table view and inspect a facility. Explain the company, sector,
  reference year, coordinates, and explicit candidate label.
- Use Export selection to download the same filtered records shown by the UI.

**2:15-3:15 - Show the backend connection.**

In the notebook, show a request such as `/api/facilities?province=ON`. It returns
GeoJSON from Python. The dashboard uses the same route; its counts are not typed
into the page. Show the tests and one invalid-query response if asked.

**3:15-4:15 - Explain the imagery and data-quality work.**

Show one tile request: facility ID, coordinates, date range, collection, resolution,
and proposed split. If the optional GEE preview succeeded, show the PNG and
`earth_engine_verification.json`. Otherwise explicitly say it remains unverified.

Explain the source classification issue: many returned NAICS values were implausible,
so raw values are preserved and flagged. Named sectors screen candidates; they do
not establish confirmed labels. "Other Manufacturing" can contain ambiguous sites.

**4:15-5:00 - Get the integration decision.**

Ask for class repository access, the expected API/data format, where your project
button belongs, and whether the component should be embedded or called through an
API. Confirm the definition of a "major factory" before annotating images.

## What you should understand

**Backend:** Python code that loads, checks, filters, and supplies data. The existing
pipeline prepares artifacts; the new server answers requests from the interface.

**Frontend/UI:** the page the user interacts with: map, table, search, filters,
facility profile, and export button. It is written in HTML, CSS and JavaScript;
the primary backend and geospatial work remain Python.

**API:** the connection between them. A browser asks for `/api/facilities?pilot=1`;
the backend returns a JSON object containing the matching sites and count.

**GeoJSON:** a common geographic JSON format. This dataset uses points whose
coordinate order is **longitude, latitude**. A point is not a building footprint.

**NPRI:** Canada's pollutant-reporting inventory. It helps locate industrial
sites, but does not cover every factory or prove that a building is operational.

**Candidate versus detection:** a candidate comes from the inventory and needs
image review. A detection would be a model's predicted factory box or polygon.
No detections are claimed in this prototype.

**GEE and project ID:** Google Earth Engine supplies satellite data and geospatial
processing. `first-project-508720` identifies the Cloud project; authentication
and working image retrieval are separate checks.

**Sentinel-2 resolution:** RGB pixels represent approximately 10 m on the ground.
A 100 m building spans roughly 10 pixels, so distinguishing factories from
warehouses may be difficult. The pilot tests whether that is enough detail.

**Annotation:** human-reviewed boxes around the agreed target in actual images.
An inventory point cannot be converted into a guessed positive box.

**Training and evaluation:** a future PyTorch detector learns reviewed examples.
Hold out different sites/geographic areas to check generalization. No accuracy
number is meaningful before that evaluation.

**Chatbot AI:** a separate small TF-IDF nearest-centroid model learns command
categories from 67 examples. The browser extracts supported locations/sectors and
queries the API. Replies are constrained templates using actual counts. Similarity
is not confidence or detection accuracy. It is not a general-purpose LLM.
The PDF's image detector still requires reviewed satellite images and training.

**Snapshot:** the prepared data were retrieved on October 19, 2026 and describe
reporting year 2024. The hosted demo serves that snapshot through an API; it is
not a continuously updating national satellite feed.

## Questions for the RA

1. Can I get access to the shared dashboard repository and its setup instructions?
2. Should I hand over the Python service, a GeoJSON layer, or an embedded project page?
3. What defines a "major" factory, and are we labelling individual buildings or complexes?
4. Is 10 m imagery adequate for a large-site pilot, or should I obtain finer open imagery?
5. Are these standalone UI/API results sufficient evidence for this checkpoint
   while shared-dashboard access is pending?
6. Is the focused map-command assistant sufficient, or is a general-purpose LLM
   specifically expected? What tasks should the AI section support beyond filtering
   and data summaries? The PDF does not specify an LLM provider.

The course brief calls November 9 "Uniform and comprehensive UI connection."
Do not claim the class integration is finished. Your evidence demonstrates the
standalone connection and makes the remaining integration work concrete.

## Preparation before the call

Read the guide, practise the demo, and run the notebook yourself. The implementation
was prepared with AI assistance; be honest about that and learn the functions you
show. Do not claim you independently authored or verified work you have not reviewed.
Keep the November 23 AI/testing milestone and December 7 delivery in view.
