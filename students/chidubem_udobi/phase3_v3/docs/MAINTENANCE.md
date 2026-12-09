# Progress and maintenance roadmap

- [x] Preserve existing notebooks, app and results. Isolate Version 3 under the student folder and on its own branch.
- [x] Read course requirements and inspect the approved Figma desktop frame.
- [x] Connect Canada navigation, Ontario building inference, case replay, downloads and result analytics.
- [x] Implement Sentinel-2 NDVI and proximity, including missing-data logic.
- [x] Implement a local, result-aware rule-based assistant.
- [x] Run two live Ontario imagery case studies and inspect same-source overlays.
- [x] Prepare Colab launch, manual, repeatable case runner, LabelMe workflow and academic materials.
- [ ] Authenticate Earth Engine and validate live NDVI and WUI in the authorized project.
- [ ] Run the complete Colab launcher in an authenticated Colab browser.
- [ ] Confirm rights for training imagery and obtain independently checked Canadian labels.
- [ ] Train and compare with the pretrained checkpoint on geographically separate held-out sites.
- [ ] Integrate approved module paths and style tokens with the shared class dashboard.

## Maintenance milestones

| Milestone | Actions | Evidence |
| --- | --- | --- |
| Before demonstration | Test branch launch in Colab, authorize Earth Engine, rerun one Ottawa case and export both formats | Notebook output and dated run JSON |
| Before local accuracy claims | Resolve license, label by site, independently review, audit negatives, freeze splits and compare checkpoints | Manifest, review sign-off and held-out TP/FP/FN report |
| Before shared deployment | Confirm license and provider quotas, use per-user job ownership, bounded queue, durable storage and documented module/API paths | Integration check with the class shell |
| Each semester | Recheck ArcGIS coverage, basemap and geocoder terms, Earth Engine access, dependency changes and examples | Versioned release notes and smoke-test log |

Use the five module IDs already exposed in the template and keep map state within the project panel. In a shared site, mount this project under a dedicated route and generate fetch and asset URLs relative to that route. Keep resource-intensive inference off the shared UI thread. Add region-level imagery adapters only when high-resolution imagery and its permissions are confirmed.
