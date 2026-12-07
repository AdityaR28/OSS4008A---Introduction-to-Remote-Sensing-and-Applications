# Progress 1 verification

Verified on October 19, 2026, using Python 3.12.

## Completed checks

The source snapshot contains **7,715 records** from the official ECCC NPRI 2024
facility layer. Downloading by explicit object IDs and comparing returned IDs
verified that the accepted snapshot was complete and had no repeated object IDs.

The backend produced **2,333 manufacturing-sector candidates** and **30 pilot sites**.
It excluded 5,297 records outside the selected manufacturing sectors and 85 records
in petroleum/coal manufacturing. All 2,333 retained candidates have unverified
NAICS values; the original values are preserved. Selection uses sector labels.

The run generated the candidate CSV, pilot CSV, point GeoJSON, tile-request manifest,
summary with source/configuration hashes, and HTML map. No invalid coordinates or
duplicate facility IDs were found among the retained candidates in this snapshot.

`python -m unittest discover -s tests -v` passed **10 tests**, including invalid
coordinates, deduplication, wrong years and sectors, incomplete source downloads,
unverified NAICS preservation, geographic split consistency, tile orientation,
and malformed annotation rectangles.

`notebooks/Progress_1.ipynb` executed all **8 code cells** in order using a fresh
Jupyter kernel with `RUN_EARTH_ENGINE = False`; the saved notebook contains outputs.
There were no code-cell errors. The host logged a process-inspection permission
warning while shutting down the kernel, after successful cell execution.

## Boundaries of verification

- The app denied access to the local browser preview, so the generated HTML map
  was not visually inspected. The map renderer ran successfully. Internet is
  needed for its JavaScript, styles, and map tiles.
- Live Earth Engine authentication, project registration, imagery, tile exports,
  and the optional satellite layer have not been verified.
- No image tiles or human annotations are included. No model is trained, and
  no detection accuracy or completed UI integration is claimed.
- The notebook was executed locally; its Colab upload/setup path is provided
  but has not been run in a live Colab session.
- Sector labels and inventory coordinates still need human image review.

The snapshot retrieval timestamp and hashes are in `results/summary.json`.
