# Sources and data provenance

Initial sources accessed October 19, 2026; temporal scope clarified November 23, 2026.

## Course requirements

User-supplied **Projects and Presentations.pdf**, OSS4008A, M. Hamed Mozaffari,
September 11, 2026. Page 15 assigns Project 2 (major factories) to Aarya Joshi.
Pages 12-14 describe imagery, annotation, training, GEE, UI, and assessment stages.
Page 20 lists the progress dates. The PDF is not redistributed in this repository.

## Facility reference data

- Publisher: Environment and Climate Change Canada (ECCC).
- Dataset: National Pollutant Release Inventory, reporting facility locations (2024).
- Catalogue: https://open.canada.ca/data/en/dataset/3b7dd693-52dc-4e55-828f-37c8172f009b
- Official source: https://maps-cartes.ec.gc.ca/arcgis/rest/services/STB_DGST/NPRI/MapServer/0
- Context: https://www.canada.ca/en/environment-climate-change/services/national-pollutant-release-inventory/tools-resources-data/exploredata.html
- Licence: https://open.canada.ca/en/open-government-licence-canada
- Attribution: Contains information licensed under the Open Government Licence - Canada.

The raw JSON snapshot includes the query, retrieval timestamp, source URL and
unmodified API attributes. The summary records its SHA-256. Derived outputs filter
and simplify the records. NPRI is not an exhaustive factory census and points may
not coincide with a particular factory building. Facility records do not themselves
verify current operation, size, or imagery labels.

### Time coverage in this application

The application loads a fixed **2024 reporting-year snapshot**, retrieved on
October 19, 2026. It does not load past reporting years, maintain a time series,
or provide a year selector or automatic live inventory updates. The summer-2024
Sentinel-2 composite is also a selected historical period, not a live camera feed.

This is a scope choice, not a limitation of NPRI as a source. ECCC publishes
historical annual NPRI data from 1993 onward, including facility-location bulk
files: https://open.canada.ca/data/dataset/40e01423-7728-429c-ac9d-2954385ccdfb
Historical imports and comparisons are not implemented. A facility's absence in
a reporting year should not by itself be interpreted as closure; NPRI is a
reporting inventory, not a complete factory census or verified opening/closure log.

The catalogue CSV link returned an HTML landing page during preparation. The
official ArcGIS layer was used instead. Numeric server-side filters also returned
no IDs during preparation, so the backend retrieves all IDs and filters locally.
It checks that every requested ID appears once before accepting a snapshot.
The NAICS field also returned implausible manufacturing codes (for example, 71515
for Canada Royal Milk). Selection therefore uses the source's named manufacturing
sectors, not that numeric field. Raw codes are preserved as `source_naics_raw` and
unresolved values are labelled `unverified`. Confirm the codes using another NPRI
product before relying on them. Sector categories, especially Other Manufacturing,
are candidate screening aids and still require manual review.

## Industrial classification

Statistics Canada, NAICS Canada 2022, manufacturing sectors 31-33:
https://www23.statcan.gc.ca/imdb/p3VD.pl?CLV=1&CPV=31-33&CST=27012022&CVD=1369826&Function=getVD&MLV=5&TVD=1369825

Manufacturing normally belongs to NAICS sectors 31-33. No guessed code corrections
or classification-version remapping are applied to this source.

## Satellite imagery and access

Earth Engine dataset catalogue:
https://developers.google.com/earth-engine/datasets/catalog/COPERNICUS_S2_SR_HARMONIZED

Authentication and project setup:
https://developers.google.com/earth-engine/guides/auth

Sentinel-2 RGB bands B4/B3/B2 have 10 m pixel size. The optional module uses surface
reflectance scaling, SCL masking, and a seasonal median. This is a proposed imagery
input in the original Progress 1 package. By Progress 3, authenticated image
retrieval was verified and an actual source PNG, annotated PNG and proposal
GeoJSON were retained under results/vision_demo. Pretrained model weights are
downloaded at runtime, not committed. See PROGRESS_3_VERIFICATION.md for the
known localization failure and the limits of that evidence.
Follow the Copernicus Sentinel terms linked from the catalogue when acquiring data.

## Planned detector

Official PyTorch fine-tuning tutorial:
https://docs.pytorch.org/tutorials/intermediate/torchvision_tutorial.html

## Map dependencies

The map renderer uses Folium/Leaflet with OpenStreetMap tiles. Attribution is shown
on the map. The generated HTML references externally hosted JavaScript and tile
assets; it is not an offline basemap. Dependency licences apply independently.
