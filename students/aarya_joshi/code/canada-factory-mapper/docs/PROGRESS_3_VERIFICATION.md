# Progress 3 verification — November 23, 2026

## Actual Colab / GEE / PyTorch run

- Chrome notebook upload succeeded after the user enabled the extension file-upload permission.
- Colab's embedded ZIP widget did not open reliably under browser automation. The documented
  Files-pane upload worked; rerunning section 1 found the ZIP and prepared 2,333 candidates / 30 pilot sites.
- The user completed Google consent. `ee.Initialize(project='first-project-508720')`
  and a live read request succeeded. No Google tokens, credentials or temporary GEE URLs were copied.
- Retrieved a real north-up EPSG:4326 RGB raster for NPRI pilot 109 (Hamilton):
  collection COPERNICUS/S2_SR_HARMONIZED, June 1–September 1, 2024, 9 scenes,
  200×200 pixels, native 10 m, valid pixel fraction 1.0.
- Downloaded and loaded pinned Grounding DINO Tiny safe-tensor weights. Actual
  PyTorch CPU inference produced one proposal. The server reported GEE initialized,
  ready=true and weights_loaded=true. No inventory rectangle was substituted.
- The live map UI selected pilot 109, submitted an asynchronous image-inference job,
  displayed the actual GEE raster / orange polygon / preview, and exported GeoJSON.

## Quality finding: not a successful factory-localization result

The first proposal covered almost the entire image (score about 0.439). Exploratory
single-phrase prompts also returned scene-spanning boxes. This is a localization
failure case, not a verified factory. The software flags proposals occupying more
than 60% of the raster and shows an explicit warning. No calibrated probability,
factory accuracy, or independent validation metric is claimed.

A separate local sanity test on the upstream documentation's two-cat image returned
individual cat boxes. This checks that the real model/processor executes; it says
nothing about Canadian-factory performance. This is evidence of domain limitations,
not grounds for relabelling a scene-level box as a building.

## Automated / notebook checks

- Python data/API/annotation/ZIP/intent/georeferencing/vision-job tests pass locally.
  Final release: **44 tests passed locally and 44 passed in actual Colab**.
  Vision tests use labelled TEST_FIXTURE image/model objects to validate plumbing,
  not to claim accuracy. They test session tokens, invalid/unbounded requests,
  image/GeoJSON routes, failure states and credential-error sanitization.
- Node Worker API tests and real-API chatbot integration tests pass. Vision commands
  are distinct from inventory filtering; proposal counts are not inventory counts.
- Both external-ZIP notebooks execute in fresh local Jupyter kernels with live GEE
  disabled. The live Progress 3 code was also executed in the actual authenticated
  Colab runtime, including dependencies, image retrieval, model inference and UI.
- The fixed backend ZIP contains no embedded notebook payload, Google credentials,
  downloaded model weights, or session-only authenticated URLs.
- Actual source/annotated PNGs and flagged GeoJSON are retained in results/vision_demo.
  The private hosted UI can replay that case through a button explicitly labelled
  “not live”; it never pretends replay is a new GEE/model request.

## Remaining course requirements

- No reviewed factory-label dataset or Canadian-factory fine-tuning.
- No held-out detection precision/recall/AP or verified factory boundaries.
- Shared class-dashboard merge awaits repository access.
- Hosted private Sites is an inventory/UI snapshot, not a live Python/GEE runtime.
  Use Colab for the real image-inference demonstration.

This is an end-to-end functional vision integration, not certification that the
PDF's factory-specific training and scientific evaluation work is finished.
