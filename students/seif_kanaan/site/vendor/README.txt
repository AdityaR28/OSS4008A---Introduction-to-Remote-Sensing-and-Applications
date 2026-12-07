Local browser libraries for optional Sentinel-2 COG rendering

georaster 1.6.0 (Apache-2.0)
Upstream: https://github.com/GeoTIFF/georaster
Downloaded from: https://cdn.jsdelivr.net/npm/georaster@1.6.0/dist/georaster.browser.bundle.min.js
Licence: georaster-LICENSE.txt

georaster-layer-for-leaflet 4.1.2 (Apache-2.0)
Upstream: https://github.com/GeoTIFF/georaster-layer-for-leaflet
Downloaded from: https://cdn.jsdelivr.net/npm/georaster-layer-for-leaflet@4.1.2/dist/georaster-layer-for-leaflet.min.js
Full bundle includes projection support for Sentinel-2 UTM scenes.
Licence: georaster-layer-for-leaflet-LICENSE.txt
Additional bundled notices: georaster-layer-for-leaflet.min.js.LICENSE.txt

Dependencies are served from this website; highres.js lazily loads them only
when a visitor selects high-resolution imagery. Sentinel COG pixel blocks
are requested directly from the public AWS source with HTTP Range requests.
No API keys, backend or account are required for these public source assets.
