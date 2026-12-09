# December 9 reproducible evidence

- [Detector manifest](detection/manifest.json) and [index CSV](experiment-index.csv) list all settings, sites, times and output folders. Each successful run has a CSV and GeoJSON.
- [Baseline reruns](baseline-rerun/) were produced before changing the detector.
- [OSM reference manifest](osm-reference/reference_manifest.json), [agreement metrics](osm-reference/agreement.json), and per-site overlay PDFs document independent-source box agreement. Credit © OpenStreetMap contributors.
- [Sentinel-2 results](sentinel/manifest.json) provide actual scene IDs, valid coverage and NDVI/WUI sensitivity. Site folders contain GeoTIFFs, candidate and vegetation GeoJSON, per-candidate CSVs, and plots. Contains modified Copernicus Sentinel data (2025).
- [Verification](verification/) contains command logs. [Dashboard evidence](dashboard/) shows national, archived and live outline views.

The [scientific report](../../docs/SCIENTIFIC_REPORT.md) explains interpretation and limitations. Ontario aerial chips were inspected in the workspace and are not redistributed. Raw imagery for training and a reviewed reference dataset were unavailable.

[WorldCover comparison](sentinel/worldcover-agreement.json) contains joint 10 m cell cross-tabs for the four NDVI thresholds.
