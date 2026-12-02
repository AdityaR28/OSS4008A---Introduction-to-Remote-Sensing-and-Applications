# Licence and attribution notice

The course brief reserves the project's final licensing decision to the instructor. This notice records third-party provenance and does not choose a new licence for the course project. Confirm the project-wide licence with the instructor before redistributing the complete work outside the course.

- **Vessel training source:** Earle and Seto, SEN2MS Vessel Bounding Boxes, https://doi.org/10.5281/zenodo.15571607, distributed under CC BY 4.0. Retain the dataset's author, DOI and licence attribution. The fine-tuned model is derived from this training workflow and pretrained PyTorch components.
- **Satellite imagery:** Copernicus Sentinel-2, accessed through Google Earth Engine. Retain collection IDs, acquisition times and the provider's applicable terms. Dataset catalogue: https://developers.google.com/earth-engine/datasets/catalog/COPERNICUS_S2_HARMONIZED.
- **Canadian facility inventory:** Contains information licensed under the Open Government Licence - Canada. Statistics Canada ODI v2 source, download and retrieval metadata are preserved in `data/canada_ports_source.json`; supplemental Yukon dock attribution is in `data/canada_facility_supplements.csv`. Published references are separate from detector outputs.
- **Basemap:** OpenStreetMap contributors; the map retains the source's attribution and copyright link. Basemap tiles are external context and are not included in the model checkpoint.
- **Software:** Python packages retain their upstream licences. Dependency names are declared in `requirements.txt`; the assessment records the tested package versions. This notice does not override their licence terms.
- **AI service:** Chat uses the host's OpenRouter account and free-model routing, subject to provider terms and quotas. The app discloses transmission of questions and result summaries. API keys and Earth Engine credentials are not part of the distributed project.

Predictions and visual pilot annotations are experimental research outputs. They are not an authoritative vessel inventory, navigation aid, or independently validated national assessment. The report identifies the source and scope of each measurement.
