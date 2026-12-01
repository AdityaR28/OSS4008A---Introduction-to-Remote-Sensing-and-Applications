# Licences and data sources – Project 8

This folder is coursework for OSS4008A (Carleton University). The licence of the project code itself is set by the course; nothing here grants rights beyond the licences listed below. The data and software used belong to their owners and keep their own licences.

## Data

| Data | Used for | Owner / source | Licence | Attribution shown |
|---|---|---|---|---|
| OurAirports `airports.csv` (downloaded 2026-10-18) | Airport locations, types, codes, province | OurAirports, https://ourairports.com/data/ | Public domain (per OurAirports) | Credited in README and dashboard comments |
| Ontario Imagery Web Map Service | Aerial imagery (~20 cm), image chips, plane detection | Land Information Ontario (LIO), Government of Ontario | Open Government Licence – Ontario, https://www.ontario.ca/page/open-government-licence-ontario | "Contains information licensed under the Open Government Licence – Ontario" on every map |
| Sentinel-2 Surface Reflectance (`COPERNICUS/S2_SR_HARMONIZED`) via Google Earth Engine | 10 m comparison in notebook 01 (why planes need aerial imagery) | European Union / ESA, Copernicus programme | Free, full and open Copernicus data licence | Credited in notebook 01 and the README |
| OpenStreetMap | Street basemap; apron outlines used to place image chips (notebook 03) | OpenStreetMap contributors | ODbL 1.0, https://www.openstreetmap.org/copyright | "© OpenStreetMap contributors" on the basemap |

## Own work

| Item | Where |
|---|---|
| Hand-drawn plane labels (215 planes: 173 training-airport, 42 unseen-airport) | `data/plane_labels/`, `data/plane_labels_unseen/` |
| Image chip indexes | `data/chips_index.csv`, `data/chips_index_unseen.csv` |
| Cleaned airport table | `data/canada_airports_clean.csv` (derived from OurAirports, public domain) |
| Trained models `plane_detector.pt`, `plane_detector_v2.pt` | Google Drive (too large for GitHub); recreated by notebooks 04 and 05 |
| Code, figures, report | `code/`, `results/`, `docs/` |

The image chips themselves are not stored in this repository (size limit); they are re-created from the Ontario imagery by notebook 03.

## Software

| Software | Used for | Licence |
|---|---|---|
| PyTorch and torchvision (Faster R-CNN ResNet-50 FPN v2, COCO-pretrained weights) | Plane detector | BSD-3-Clause |
| Google Earth Engine Python API, geemap | Map and Sentinel-2 comparison in notebook 01 | Apache 2.0; MIT |
| Streamlit | Dashboard | Apache 2.0 |
| folium, streamlit-folium | Interactive map in the dashboard | MIT; MIT |
| pandas, NumPy, Pillow, requests, Matplotlib | Data handling and figures | BSD-3-Clause; BSD-3-Clause; MIT-CMU (HPND); Apache 2.0; Matplotlib licence (BSD-style) |
| LabelMe (free open-source version) | Drawing the plane boxes | GPL-3.0 (used as a tool only; not included here) |
| cloudflared | Temporary public link to the dashboard | Apache 2.0 |

## Disclaimer

The map and plane counts are for teaching and research. Airport data can be out of date, the aerial photos show the day they were taken (not live traffic), and the plane detector makes mistakes (see the README and the final report). Do not use this tool for navigation or operational decisions.
