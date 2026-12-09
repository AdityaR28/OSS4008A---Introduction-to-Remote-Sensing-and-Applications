# Where Are Homes in Canada?
## An interactive explorer for building candidates and wildland–urban interface proximity

**Draft final report · Oje Udobi · Carleton University · OSS4008A**

Instructor M. Hamed Mozaffari · Teaching assistant Aditya Rawal · December 2026

### Abstract

This project developed a Python web dashboard for Canadian geographic exploration, pretrained building detection on available Ontario orthophotography and experimental building-to-vegetation proximity analysis. The workflow combines a tiled YOLOv8s building model with a cloud-screened Sentinel-2 median NDVI grid. Two real Kanata imagery runs produced 55 and 47 retained candidate boxes after suppression. Qualitative inspection identified aligned rooftop candidates alongside misses, apparent pool false positives and residual overlapping boxes. Canadian ground truth is needed to quantify performance. Live Earth Engine output requires an authorized account and was not validated in this environment.

### Introduction

Building inventories and patterns of vegetation near structures provide useful context for land-use research and for studying areas where development and vegetated land meet. Satellite and aerial imagery support this task at different spatial scales. Fine-resolution imagery can delineate candidate buildings. Public multispectral imagery provides a coarser measure of vegetation conditions. This dashboard integrates those sources while preserving the difference between visible structures, residential land use and wildfire risk.

### Methods

The Leaflet map starts at a Canada-wide extent and supports geographic selection. Detection requests overlapping RGB image chips from the Ontario ImageServer in Web Mercator. The YOLOv8s segmentation checkpoint is used to output rectangular boxes from each tile. Pixel coordinates are mapped back into the metric chip extent and transformed to WGS84. Confidence-ranked overlap suppression uses a box IoU of 0.45. The source provider's valid-pixel alpha channel filters inactive coverage at prediction centres.

The vegetation workflow uses Sentinel-2 surface reflectance. NDVI is calculated as (B8 − B4) / (B8 + B4). Scene classification retains vegetation, bare surface and water and screens other classes. The application takes a temporal median of valid samples and uses an approximately 10 m ground-spacing grid. Within the selected rectangle it reports valid coverage and the share of valid cells above threshold. An expanded grid lets the WUI screen consider vegetation immediately outside the rectangle. WGS84 geodesic distances compare building-box centres with thresholded pixel centres. A building with missing coverage within its search radius can remain unknown.

### Results

| Kanata site | Selection | Raw | Retained | Tiles / incomplete | Time |
| --- | ---: | ---: | ---: | ---: | ---: |
| Core | 0.0574 km² | 86 | 55 | 9 / 0 | 22.48 s |
| West | 0.0669 km² | 68 | 47 | 9 / 5 | 9.04 s |

Map overlay checks on source imagery revealed visible matches to roof patterns, missed roofs, candidate detections on blue pools and duplicate-like boxes. The incomplete west chips reduce the scope of coverage. The reported counts describe output volume and do not establish model accuracy. Earlier project material documented 34 and 60 candidates from two historical Ottawa/Kanata app runs. Current and historical results use different processing conditions.

### Discussion

A pretrained building model offers a starting point for mapping and is sensitive to image scale, layout, materials and acquisition conditions. A roof-shaped feature can yield false positives. A single roof may be separated into several boxes near chip boundaries. Building use needs additional evidence such as verified land-use records. NDVI can also identify lawns, gardens and crops, and varies with season and cloud screening. The proximity signal is therefore an interface heuristic whose interpretation depends on local geography, data dates, selection and coverage. No wildfire likelihood or hazard rating follows from this test.

### Conclusion and future work

Version 3 brings mapping, georeferenced building inference, exports, analysis and a local assistant into one workspace. The next scientific milestone is site-separated LabelMe annotation and independent review of a permitted Canadian imagery dataset. Fine-tuning and comparison against that held-out set can quantify precision, recall and F1 at a documented operating point. Earth Engine authorization and successful live checks are needed before reporting measured vegetation or WUI results.

### Source notes

- Carleton University OSS4008A project instructions. [Projects and Presentations](https://docs.google.com/document/d/1IVVyzwKOhpF1AlO-mX35OWha54A5SAujHXrb0wuMCfE/edit)
- Ontario GEO Imagery Data Service 2023–2027. [ArcGIS ImageServer](https://ws.geoservices.lrc.gov.on.ca/arcgis5/rest/services/AerialImagery/GEO_Imagery_Data_Service_2023to2027/ImageServer)
- Keremberke YOLOv8s building segmentation. [Model card](https://huggingface.co/keremberke/yolov8s-building-segmentation)
- Google Earth Engine Sentinel-2 L2A harmonized dataset. [Catalog metadata](https://developers.google.com/earth-engine/datasets/catalog/COPERNICUS_S2_SR_HARMONIZED)
- Tucker, C. J. (1979). Red and photographic infrared linear combinations for monitoring vegetation. *Remote Sensing of Environment*, 8(2), 127–150. [DOI](https://doi.org/10.1016/0034-4257(79)90013-0)
