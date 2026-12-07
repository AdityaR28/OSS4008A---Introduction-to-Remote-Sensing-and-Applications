# Progress 2 verification - November 9, 2026

The Python reference-data service and HTTP server are connected to a new standalone
dashboard. This is not yet the shared class UI integration.

## Automated checks completed

- All **22 Python tests** passed, including actual HTTP requests to a temporary
  server: counts, search and province combinations, pilot IDs, bbox orientation,
  pagination, CSV parity, missing records, malformed queries, asset routes, and
  an explicit 503 response when imagery access is unavailable.
- The JavaScript hosting adapter passed its API contract checks for the same
  counts, filters, exports, pagination, error handling, and project-state boundaries.
- Browser JavaScript passed Node syntax checking.
- The private hosted artifact built successfully and validated as an ES module
  exporting a fetch handler.

The underlying prepared source snapshot is unchanged: 7,715 source records,
2,333 manufacturing-sector candidates, 30 pilot sites, and 1,107 Ontario candidates.
The data describe reporting year 2024 and were retrieved on October 19, 2026.

## Verification boundaries

The published dashboard was also checked in the Codex in-app browser. Ontario
selection returned 1,107 candidates; the pilot filter returned 30; table inspection
opened the correct Hamilton facility profile; an impossible search showed a real
empty state; and Reset restored the full dataset. The responsive panel retains an
accessible pilot checkbox when the sidebar study-area controls are hidden.
The basemap was corrected after the first provider displayed an API-key notice;
the final OpenStreetMap tiles were visually verified as loaded. A screenshot is
included in `docs/dashboard-preview.jpg` for an offline visual reference.

The current Progress 2 notebook executed all 8 code cells in a fresh local Jupyter
kernel without cell errors, with live imagery disabled. The run included its
Python server startup, HTTP filter examples, and all 22 Python tests.

The Colab login was reported by Aarya. Live project authorization, scene retrieval,
and image quality have not been verified by this build. No Earth Engine credential
file was present in the local environment. The optional notebook cell checks a
bounded preview and writes evidence only if a real request succeeds. It is disabled
in the default demonstration. No factory boxes, model weights, or performance
metrics are included.

The browser connection to the existing Chrome Colab tab returned a connection
error, so that live notebook was not inspected or edited. The new notebook is
provided separately. Colab's port-proxy UI path needs a run in the user's Colab
session; local kernel execution does not establish that path works in Colab.

The shared class dashboard has been created but Aarya does not yet have access.
No changes were made to it, and no integration there is claimed.

See `DEPLOYMENT.json` for the verified hosted publication state and
`NOTEBOOK_VERIFICATION.json` for the fresh-kernel execution result when present.
