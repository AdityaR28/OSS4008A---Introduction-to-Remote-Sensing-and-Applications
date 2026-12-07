# Data

The complete project keeps its relative paths intact under
[code/canada-factory-mapper](../code/canada-factory-mapper/).

- [Raw 2024 NPRI facility snapshot](../code/canada-factory-mapper/data/raw/npri_manufacturing_2024.json)
- [Source provenance and licence](../code/canada-factory-mapper/docs/SOURCES.md)
- [Imagery acquisition code](../code/canada-factory-mapper/factory_mapper/earth_engine.py)

The inventory is a fixed 2024 snapshot, retrieved October 19, 2026. NPRI historical
annual data exist but are not imported. Analysis uses summer-2024 Copernicus
Sentinel-2 imagery via Earth Engine; this is not live monitoring. Small actual
sample PNGs are linked from the results guide. No raw satellite scenes or model
weights are committed; the notebook retrieves imagery and pretrained weights.
Reviewed factory image labels and factory-specific training data do not exist yet.

