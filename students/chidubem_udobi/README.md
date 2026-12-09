# TERRA / AI — Where Are Homes in Canada?

**Oje Udobi | Carleton University | OSS4008A Remote Sensing | December 2026**

Interactive candidate building mapping, Sentinel-2 vegetation analysis and experimental building-to-vegetation proximity. Canada-wide navigation; live detection is limited to Ontario imagery coverage.

[Launch in Colab](https://colab.research.google.com/github/AdityaR28/OSS4008A---Introduction-to-Remote-Sensing-and-Applications/blob/chidubem-scientific-validation/students/chidubem_udobi/phase3_v3/Launch_Terra_AI_V3.ipynb) · [Scientific report](phase3_v3/docs/SCIENTIFIC_REPORT.pdf) · [Final scientific poster](phase3_v3/docs/TERRA_AI_Scientific_Poster_Dec09.pdf) · [Results](phase3_v3/results/dec09/README.md)

![National dashboard](phase3_v3/results/terra-ai-canada.png)

## Scientific evaluation — December 9

30 controlled detector runs, six Ontario sites, four Sentinel-2 studies and 15 automated tests reported passing.

| Site | Baseline | 20% overlap + seam safeguard |
|---|---:|---:|
| Kanata | 55 | 46 |
| Barrhaven | 52 | 34 |
| Toronto | 6 | 7 |
| North Gower | 14 | 12 |
| Muskoka | 2 | 2 |
| Industrial Ottawa | 44 | 38 |
| Total | 173 | 139 |

OSM proxy precision/recall/F1 at IoU 0.50 across five reference-covered sites: baseline 0.341/0.246/0.286; alternative 0.383/0.211/0.272. The baseline remains default because the alternative lowered recall and F1. These are map-agreement metrics, not verified accuracy.

![Archived Kanata dashboard](phase3_v3/results/terra-ai-kanata-archive.png)

Vegetation experiments tested four NDVI cutoffs (0.2–0.5) and five proximity radii (30–500 m). At NDVI ≥ 0.40, Kanata had 50 of 55 candidates near mapped vegetation at 30 m (five unknown), and 55 at 50 m. Valid NDVI coverage was 18.1% in Kanata and 95.6% in Toronto.

## Reproduce and review

| Resource | Link |
|---|---|
| Application setup | [Version 3 README](phase3_v3/README.md) |
| Scientific methodology | [Report](phase3_v3/docs/SCIENTIFIC_REPORT.md) |
| Experiment manifests and exports | [Evidence index](phase3_v3/results/dec09/README.md) |
| Batch reproduction | [Research guide](phase3_v3/research/README.md) |
| Operation and troubleshooting | [User manual](phase3_v3/docs/USER_MANUAL.md) |
| Training and annotation | [Training guide](phase3_v3/research/TRAINING.md) |
| Data attribution | [Licensing](phase3_v3/docs/DATA_AND_LICENSES.md) |
| Maintenance | [Roadmap](phase3_v3/docs/MAINTENANCE.md) |
| Presentation and video outline | [December 9 update](phase3_v3/docs/FINAL_PRESENTATION.md) |
| Earlier poster | [Milestone PDF](phase3_v3/docs/Poster_Terra_AI.pdf) |
| Earlier development | [Phase III](phase3/README.md), [progress report](Progress_2_and_3_Update.md) |

## Limitations and next steps

Candidate buildings are not verified residential properties. NDVI proximity is not wildfire risk or official WUI classification. No fine-tuned Canadian model or independently reviewed holdout accuracy is claimed. Fresh authenticated Colab execution remains to be verified. The launcher creates a temporary URL; live Earth Engine vegetation requires an authorized project. No video recording is attached yet.

## Original dataset research

| Source | Use | Caution |
|---|---|---|
| Sentinel-2 SR Harmonized (`COPERNICUS/S2_SR_HARMONIZED`) | Optical context and NDVI | 10 m pixels cannot reliably identify individual homes |
| Agriculture and Agri-Food Canada Annual Crop Inventory (`AAFC/ACI`) | Canadian forest and land-cover classes | 30 m classes; validate legend and year |
| NRCan Automatically Extracted Buildings | Candidate building polygons | Verify local coverage, vintage, errors, residential status |
| City of Ottawa aerial photography | Candidate AI training imagery | Verify download access, licence and acquisition year |

Sources:
- https://developers.google.com/earth-engine/datasets/catalog/COPERNICUS_S2_SR_HARMONIZED
- https://developers.google.com/earth-engine/datasets/catalog/AAFC_ACI
- https://open.canada.ca/data/en/dataset/7a5cda52-c7df-427f-9ced-26f19a8a64d6
- https://ottawa.ca/en/planning-development-and-construction/developing-property/geomatic-services/geospatial-analytics-technology-and-solutions/aerial-photography-base-mapping-and-lidar

Original research checklist (retained for development history):
- [ ] Confirm imagery dates and scene count
- [ ] Confirm AAFC year and forest class codes
- [ ] Confirm building polygon coverage
- [ ] Verify residential-vs-nonresidential limitation
- [ ] Verify orthophoto access and permitted uses

Do not commit large satellite scenes or credentials.
