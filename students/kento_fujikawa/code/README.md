# History of floods in Canada

**Kento Fujikawa** · OSS4008A Introduction to Remote Sensing and Applications · project 24 · delivery December 7, 2026

An interactive dashboard for exploring more than 330 years of reported floods in Canada, asking questions about them,
and mapping new flooding from Sentinel-1 radar satellites. It follows the course's shared layout (assistant and tools on
the left, map on the right, project bar at the bottom) so it can be merged into the main tool.

## What is in this folder

| Path | Purpose |
|---|---|
| `project.ipynb` | **Source of truth.** Runs top to bottom in Google Colab: checks, case studies, documents, export, dashboard. |
| `code/floods.py` | Backend, generated from the notebook (13 sections). Do not edit by hand. |
| `code/app.py` | Streamlit dashboard. |
| `data/historical_flood_event_en.gpkg` | Natural Resources Canada Historical Flood Events (event and location layers, EPSG:3978). |
| `tests/test_floods.py` | Unit tests: `python -m unittest discover -s tests` |
| `outputs/` | `Floods_Report.pdf`, `Floods_Poster.pdf` (A1), `maintenance_map.png`, `evidence.json`, and `case_studies/` once run. |
| `docs/USER_MANUAL.md` | How to use the dashboard. |
| `requirements.txt` | Python dependencies (no PyTorch or geopandas needed). |

## Quick start

**Colab (recommended).** Open `project.ipynb` in Google Colab and choose *Runtime → Run all*. Upload
`historical_flood_event_en_gpkg.zip` when the first cell asks (only needed if `data/` is empty).

**On your computer.**
```
pip install -r requirements.txt
python code/floods.py assess        # 27 checks
python code/floods.py delivery      # checks + report, poster, maintenance map
streamlit run code/app.py           # the dashboard
```

**Online (Streamlit Community Cloud).** New app → this repository → main file `students/kento_fujikawa/code/app.py`.
Settings → Secrets (all optional; without them the dashboard still works, using local answers and no satellite tab):
```
OPENROUTER_API_KEY = "..."            # lets a free model rewrite the assistant's answers
EE_PROJECT = "your-google-cloud-project"
EE_SERVICE_ACCOUNT_JSON = '''{ ...complete service-account JSON... }'''
```

## How it works

1. **Data.** The GeoPackage is read directly with SQLite. Point geometries are decoded and the EPSG:3978 coordinates are converted to
   latitude/longitude by a small, tested implementation of the Lambert conformal conic projection.
2. **Counting rule.** The unit is the *event*. An event touching two provinces counts once in each. The location layer is used for
   maps and case studies only. Dates keep their precision (year, month, day).
3. **Dashboard.** Time slider (total range, by decade, by 5 years, by year), filters (province, cause, impact, word in summary),
   three map layers (event points coloured by cause, density grid, heat map), an event tab, downloads, and a Draw rectangle for
   satellite areas.
4. **Assistant.** Local rules read each question, compute every number from the data and propose dashboard commands. A strict
   validator accepts only defined, typed commands. If an OpenRouter key is set, a free model only rewrites the answer from
   already-computed facts; it never sees raw records and can never run code.
5. **Satellite flood mapping (optional).** For an event with a day-level date after 2015, Sentinel-1 VV backscatter is averaged
   over a 45-day baseline and the event window (one orbit direction). A pixel is flagged when it darkened by ≥ 3 dB, is now below
   −16 dB, was not water before, is not normally water (JRC occurrence ≤ 25 %), and is on slopes under 5°. Small patches are removed.

## Case studies

Four events are configured (day-level dates, 2018–2022): Ottawa River freshet (Gatineau/Ottawa 2019), Saint John River freshet
(Maugerville NB 2018), British Columbia atmospheric river (Abbotsford 2021) and Red River flood (Selkirk MB 2022).
Run the notebook's *Step 5* (needs your Google login) then *Step 6* to add the results to the report and poster.
Results are screening estimates and have **not** been validated against surveyed flood extents.

## Validation status

`outputs/evidence.json` records 27 automated checks (row counts, unique IDs, projection round-trip, agreement with real city
coordinates, the counting rule, filters, slider periods, assistant validator and answers, area validator, exports).
Independent validation of the satellite method against surveyed flood extents has not been done.

## Limitations

- Counts show what was **reported**. Reporting improved over time, so a rising count is not evidence of more floods.
- Deaths and evacuations are unknown for most events; reported numbers are minimums.
- Locality points come from place-name databases; they show where a community is, not how far water spread.
- Radar misses floods under dense vegetation or in built-up areas and may confuse wet snow or wind-roughened water with floods.
- Sentinel-1 revisits Canada every 6–12 days; short floods can fall between passes.

## Maintenance

See `outputs/maintenance_map.png`. In short: refresh the GeoPackage yearly and re-run the checks; edit the notebook, then run its
export cell; re-run the case studies yearly; keep the shared project bar in step with the main course tool.

## Licence and sources

Flood records: Natural Resources Canada, Historical Flood Events (Government of Canada open data; confirm the licence on the
dataset page). Sentinel-1 imagery: Copernicus programme via Google Earth Engine. Surface water: JRC Global Surface Water.
Terrain: SRTM. The licence for this project's code and documents will be decided by the course instructor.
