# Archived Progress 1 guide

For the current November 9 checkpoint, use **RA_MEETING_GUIDE.md** and
**notebooks/Progress_2.ipynb**. The original Progress 1 notes follow.

**Monday, October 19, 2026 | 1:30-3:30 p.m. lab window | individual Teams review**

The course brief labels today's tentative milestone **"Orchestration of backends
on GitHub."** This package gives you a working first backend and a clear next-stage
plan. It is not a guarantee of a particular grade; the brief leaves evaluation to
the instructor and expects you to understand any AI-assisted code.

## Five-minute demonstration

1. Open the GitHub repository and show the README and `factory_mapper/` folder.
2. Open `results/summary.json`. Explain how many records were retained and excluded.
3. Open the downloaded `results/factory_candidates_map.html` in a browser. Zoom into
   Toronto and Hamilton, click a facility, and toggle the pilot layer.
4. Show `results/pilot_candidates.csv` and `results/tile_requests.json`. These connect
   the reference-data stage to the next satellite-image stage.
5. Show the notebook or run `python -m factory_mapper.pipeline`. Explain the next
   steps using `docs/PLAN.md` and identify the current limitations.

The notebook can run from the bundled source snapshot even if the live facility
service is unavailable. Map assets need internet. The data files can still be shown
if the map does not load.

## A short explanation to practise

> My project is an interactive map of major factories in Canada. I have organized
> the Python backend and built a repeatable reference-data pipeline. It retrieves
> official NPRI facility records, filters named manufacturing sectors, checks the
> coordinates and duplicates, and exports a map, GeoJSON, and a pilot site list.
> I chose Toronto and Hamilton as an initial study area because it makes manual
> image review manageable. The pilot list prepares the next step: obtaining
> satellite tiles and drawing factory labels. The current points come from an
> inventory. I have not yet trained a satellite detector or measured its accuracy.

Read this first and explain it in your own words. You should be able to locate the
code for each claim. AI helped prepare this implementation; do not claim you wrote
or independently tested parts you have not reviewed.

## Questions you should be able to answer

**Why use NPRI?** It supplies documented facility names, industrial classifications,
and locations. It helps find places to inspect, but it does not supply image boxes.

**How do you identify a factory?** The first filter uses named manufacturing sectors
in NPRI. Its NAICS field has unresolved anomalies, which the backend flags and
preserves rather than correcting by guesswork. Human review must establish which visible structures belong to the
factory. A future image model learns those reviewed examples.

**Why Sentinel-2?** It is accessible through Earth Engine and its RGB bands are 10 m.
Large industrial sites may be visible, but individual structures may be too small.
The next step tests this before committing to that resolution.

**What is working versus planned?** Facility ingestion, cleaning, exports, pilot
selection, and the reference map work. Live Earth Engine access, images, labels,
model training, accuracy evaluation, and the final UI remain pending.

**What is the project ID?** `first-project-508720` selects your Google Cloud project.
It does not sign you in. The optional notebook calls `ee.Authenticate()` and then
`ee.Initialize(project=...)` when you enable that section.

## Decisions to discuss with the RA

- What should qualify as a "major" factory: site area, industrial type, or another criterion?
- Is a 10 m large-site pilot acceptable, or should higher-resolution open imagery be used?
- Should NAICS 324 remain excluded because another project covers the oil industry?
- Which repository and interface contract should be used for integration with the course tool?

## Repository access

Your repository is private. You can screen-share it immediately. Your RA/instructor
will need collaborator access to browse it independently. This package does not
invite anyone or submit your work to the course on your behalf.
