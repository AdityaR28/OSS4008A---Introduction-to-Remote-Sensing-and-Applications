# Dashboard verification

- Automated suite passed for geotransforms and tiling, IoU suppression, NDVI/WUI nodata, archives, exports, chatbot API, Earth Engine error categories and the experimental non-overlapping grid.
- Desktop and mobile Chromium browser smoke tests passed. The script exercises Canada and Yukon navigation, location and coordinate search, selection, archive loading, opacity, GeoJSON, analytics, assistant and reset.
- A separate Chromium live Kanata check selected mask outlines, ran the baseline detector and downloaded GeoJSON. The resulting file contained model-mask geometry. The live screenshot is stored under dashboard evidence.
- All 139 alternative-run mask features were also checked for valid geometry across the six saved case-study exports.
