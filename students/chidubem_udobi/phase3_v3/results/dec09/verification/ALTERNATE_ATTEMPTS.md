# Failed attempts and recovery

- The first public Sentinel-2 runs failed while GDAL fetched Cloud Optimized GeoTIFFs through the environment proxy. Native GDAL HTTPS reported a certificate-chain error. Several CA configuration attempts produced the same result.
- The first range-reader adapter failed GDAL opener registration. A later FilePath attempt could not reopen the custom object. The final version uses a rasterio opener with explicit Requests byte ranges and reads the intersecting source windows only. All four recorded Sentinel-2 sites completed after this change. Certificate verification remained enabled.
- The cloud session did not supply Earth Engine credentials for the live dashboard process. The public Sentinel-2 batch provides independent real-data evidence. It does not verify a fresh authenticated Colab launch. The user previously showed an archived Test 2 live dashboard result with 60/60 at 100 m and NDVI 0.45.
- No verified imagery labels or GPU were present for fine-tuning. OSM reference coverage was zero for the exact Muskoka rectangle, so no accuracy-like comparison was calculated there.
