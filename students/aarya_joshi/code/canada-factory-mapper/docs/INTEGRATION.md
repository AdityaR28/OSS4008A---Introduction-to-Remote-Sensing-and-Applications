# Factory-map integration handoff - API v1

Primary implementation: Python (`factory_mapper/service.py`, `server.py`).
Start with `python -m factory_mapper.server --port 8765` from the project root.
The dashboard is served at `http://127.0.0.1:8765/`. The standard library is enough
for the reference-data API and dashboard. No public tunnel is required.

The standalone dashboard is complete as a prototype. The existing class UI is
not connected because Aarya does not yet have its repository or interface access.
This document gives the RA a concrete contract to connect.

## Routes

| GET route | Response |
| --- | --- |
| `/api/health` | `ok` and API version |
| `/api/status` | Snapshot mode, runtime, unfinished imagery/model/shared-UI state |
| `/api/summary` | Source summary, sector/province options, pilot extent and attribution |
| `/api/assistant` | Python-trained intent model, city names, privacy/scope notice |
| `/api/facilities` | Filtered GeoJSON FeatureCollection with total, limit, offset |
| `/api/facilities/{facility_id}` | One reference feature, or HTTP 404 |
| `/api/facilities?format=csv` | Filtered downloadable CSV |
| `/api/tiles` | Planned requests for the 30 pilot images |
| `/api/imagery?facility_id=...` | Authenticated pilot imagery tile URL, or explicit HTTP 503 |

Only GET is supported. No route changes source data or accepts uploaded files.
The preceding statement describes the inventory API. The opt-in vision API below
also accepts bounded session-only inference jobs; it never edits the NPRI dataset.
The Colab ZIP upload is session setup, not a dashboard API upload route.

## Map controls and chatbot

Map Region/Sector/Pilot buttons and box selection use the facility filters below.
The Factories button toggles marker visibility, not record counts. The right-side
chatbot uses `dashboard/assistant-engine.mjs` with the `/api/assistant` model.
It classifies supported commands locally, extracts allowed entities, and requests
`/api/facilities`; counts and sector summaries are calculated from actual records.
No LLM key or external AI provider is involved. It never edits data or runs code.
To integrate, include the module/model route, assistant CSS, and HTML panel alongside
the same filter state. Keep unknown-command fallback and candidate disclaimers.

## Facility filters

`q` searches company, facility, ID, city, province, and sector. `province` takes a
source code such as ON. `sector` takes an exact sector name from `/api/summary`.
`pilot=1` limits results to the pilot list. `bbox=west,south,east,north` filters
WGS84 coordinates. `limit` defaults to 5000 and accepts 1-5000; `offset` defaults
to zero. Filters combine with AND. `total` is the pre-pagination matched count.
Both `geojson` and `csv` exports reflect the same filters and pagination.
Invalid or repeated parameters return HTTP 400 with `code: INVALID_QUERY`.

Example: `/api/facilities?province=ON&q=Hamilton&limit=20&offset=0`.

```json
{
  "type": "FeatureCollection",
  "features": [],
  "total": 0,
  "returned": 0,
  "limit": 20,
  "offset": 0,
  "data_mode": "inventory_candidates",
  "ai_detections": false
}
```

The example above illustrates the schema only. Actual counts come from the data.
Feature geometry uses `[longitude, latitude]`; properties include facility ID,
company, city, sector, reporting year, original source NAICS, verification status,
and source URL. A candidate is never silently presented as a detector prediction.

## Integration choices for the RA

1. **Use the Python service in the shared backend.** Import `FactoryService` and
   wire its methods into the class's existing Flask/Streamlit/other routes.
2. **Call the service from the shared UI.** Put it behind the same-origin proxy and
   map the routes above. No broad CORS policy is enabled. If mounted under a prefix,
   strip that prefix in the proxy; the dashboard's relative asset/API paths support it.
3. **Consume the prepared GeoJSON.** The class tool can load
   `results/manufacturing_candidates.geojson` directly if it only needs a layer.
   Retain provenance, candidate labelling, and attribution.

No choice has been imposed on or applied to the shared class repository.

## Local/Colab imagery

After Google authentication, run the notebook's bounded preview check. Then restart
the Python server with `enable_earth_engine=True` or CLI flag `--enable-earth-engine`.
The optional imagery route accepts only a known pilot facility, so map navigation
does not launch an unbounded national request. It uses a configured summer composite,
not detection. Temporary tile URLs are not written to repository artifacts.

The demo server is intended for loopback/Colab use. Multi-user deployment needs the
class application's authentication, resource controls, and Earth Engine access model.
Its in-memory imagery cache is session-scoped; restart the session if a temporary
tile URL expires. Drive exports are not triggered by the dashboard.

## Private hosted demonstration

The private Sites deployment is a JavaScript hosting adapter built from the same
Python-prepared snapshot and dashboard assets. It exposes the documented filters,
details, CSV, and status routes. It does not run Python or authenticate Earth Engine;
its imagery route explicitly returns 503. The primary course backend remains Python.
This hosting adapter is not a substitute for the class UI merge.

The publication URL and source identifier are recorded in `docs/DEPLOYMENT.json`
after successful deployment. Screen-share the private demo; it is not public RA access.

## Colab vision API (November 23)

Start the Python server with `enable_earth_engine=True, enable_vision=True` after
Google authentication and installing requirements-vision.txt. Pass a preloaded
`GroundedFactoryDetector` as `detector=` to avoid duplicate weight loading.

| Route | Contract |
| --- | --- |
| GET `/api/vision/status` | Session readiness, exact pretrained model/revision, no Canadian accuracy claim |
| GET `/api/vision/session` | Short-lived in-memory anti-CSRF token for same-origin clients |
| POST `/api/vision/jobs` | JSON with exactly one `facility_id` (pilot only) or `bbox` (max 5 km per side), optional threshold 0.05–0.90; requires `X-Factory-Session` token; HTTP 202 job |
| GET `/api/vision/jobs/{id}` | queued/running/complete/failed plus stage; failed jobs never fabricate results |
| GET `/api/vision/jobs/{id}/source.png` | Actual GEE RGB raster |
| GET `/api/vision/jobs/{id}/annotated.png` | Same raster with real model proposals |
| GET `/api/vision/jobs/{id}/predictions.geojson` | WGS84 polygons, scores, pixel boxes, exact model revision, provenance and quality warnings |

One job runs at a time; retain at most five jobs in memory. Source GEE URLs and
credentials are never stored in JSON or access logs. No permissive CORS or public
tunnel. POST requests are limited to 4 KB, protected by a session token, and accept
no arbitrary file paths, URLs, prompts, or code. Hosted Sites serves the same UI
but reports vision unavailable rather than pretending to run Python/GEE.

The chatbot's exact “analyze selected area” command triggers this real pipeline.
Inventory counts and vision proposal counts are distinct. Automatic analysis on
map movement is off by default and limited to small zoomed-in views.
Grounding DINO is pretrained zero-shot inference, not Canadian-factory fine-tuning.
Scene-spanning boxes are explicitly flagged as potentially scene-level rather than
building-level localization; no precision, recall or AP is claimed without labels.
