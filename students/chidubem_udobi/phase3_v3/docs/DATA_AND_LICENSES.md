# Data sources and licensing

| Source | Role | Reuse and provenance |
| --- | --- | --- |
| [Ontario GEO Imagery Data Service 2023–2027](https://ws.geoservices.lrc.gov.on.ca/arcgis5/rest/services/AerialImagery/GEO_Imagery_Data_Service_2023to2027/ImageServer) | RGB imagery retrieved during inference | The REST metadata had blank copyright and license fields during testing. Public endpoint access by itself does not establish redistribution or training rights. Confirm terms for the contributing imagery program before publishing raw chips or an annotation dataset. The [Ontario Open Government Licence](https://www.ontario.ca/page/open-government-licence-ontario) applies only when the dataset is released under it. |
| [Sentinel-2 L2A harmonized catalog](https://developers.google.com/earth-engine/datasets/catalog/COPERNICUS_S2_SR_HARMONIZED) | Bands B8 and B4 and scene classification | Copernicus Sentinel data terms apply. Cite “Contains modified Copernicus Sentinel data [year]” when using derived products. Earth Engine execution also depends on [Google Earth Engine terms](https://earthengine.google.com/terms/). |
| [YOLOv8s building segmentation checkpoint](https://huggingface.co/keremberke/yolov8s-building-segmentation/tree/379e92998612ca3f9c5e64cc566c11bd79f6999d) | Pretrained candidate generation | Downloads pinned checkpoint `best.pt` by revision. Confirm model card and upstream training dataset terms before redistribution or broader deployment. Check [Ultralytics licensing](https://www.ultralytics.com/license) for AGPL-3.0 and enterprise conditions. |
| [Esri World Imagery](https://www.arcgis.com/home/item.html?id=10df2279f9684e4a9f6a7f08febac2a9) | Aerial context | Esri and provider terms and on-map attribution apply. The app uses remote tiles and does not ship a tile archive. |
| [OpenStreetMap](https://www.openstreetmap.org/copyright), [tile policy](https://operations.osmfoundation.org/policies/tiles/), [Nominatim policy](https://operations.osmfoundation.org/policies/nominatim/) | Street view and explicit-submit Canada search | OpenStreetMap contributors, ODbL data. Search is cached and limited to one outbound request per second in this single process. Use an approved provider or self-host before scaling. |
| [OpenTopoMap](https://opentopomap.org/about) | Terrain view | Map data © OpenStreetMap contributors and SRTM. Retain OpenTopoMap attribution and check current tile availability and terms. |
| [Leaflet](https://leafletjs.com/), [Leaflet.draw](https://github.com/Leaflet/Leaflet.draw), [Brython](https://brython.info/) | Vendored browser libraries | Leaflet 1.9.4 BSD-2-Clause, Leaflet.draw 1.0.4 MIT, Brython 3.13.2 BSD-3-Clause. Notices are in `static/vendor/`. |

The repository adds source code and prediction coordinates. No Ontario imagery chips, model weights or credentials are bundled. The instructor decides the course project's release license. Upstream terms continue to apply.

The Inter typeface is distributed under the SIL Open Font License reproduced in `static/vendor/INTER-LICENSE`.

December 9 batch vegetation data are publicly catalogued Copernicus Sentinel-2 L2A COGs from [Element 84 Earth Search](https://earth-search.aws.element84.com/v1). Maps and clipped derived rasters contain modified Copernicus Sentinel data (2025). The four study-window records list item URLs, acquisition timestamps and band assets. Building agreement figures and metrics use [OpenStreetMap](https://www.openstreetmap.org/copyright) (© OpenStreetMap contributors, ODbL). No raw aerial images are included in the December 9 results.

The batch comparison also uses ESA WorldCover 2021 v200, © ESA WorldCover project, CC BY 4.0. Only cross-tabs are shipped. [WorldCover data](https://esa-worldcover.org/en/data-access)
