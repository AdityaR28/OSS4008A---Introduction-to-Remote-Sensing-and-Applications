# Hospital Infrastructure in Canada

Hamza Arab · OSS 4008 — Remote Sensing and Applications · Carleton University · December 2026

This project combines official Canadian healthcare and building data with aerial-image segmentation to help explore hospitals, locate their buildings and compare AI predictions with mapped footprints. It provides a Canada-wide reference map and an AI scanner that accepts locations across Canada when suitable imagery is available. The same saved Ontario-trained model is used in every region.

**[Launch in Google Colab](https://colab.research.google.com/drive/1A_SHlBrPeNzs8y3fRR5RWF7eRiQOCH19)** · [Illustrated user guide (PDF)](https://drive.google.com/file/d/1ZcNVsCi3KxmogXM7YpsP8NwiKZ80cBkV/view) · [Project poster](https://drive.google.com/file/d/1WalT116f1Qhj6S0o8X-P-8J33W8jviqi/view)

## Application at a glance

![Numbered Kitchener application screenshot: 1 interactive map, 2 map assistant, 3 filters and map layers, 4 accessibility and display](screenshots/guide_01_numbered_interface.jpg)

*Figure 1 — Actual Kitchener demonstration after a completed reference-guided AI scan. Numbered regions match the user guide. Screenshots show the interface at the time of capture; the current separate-tab default height is 800 px.*

| Number | Interface area | What it does |
| --- | --- | --- |
| **1** | Interactive map | Search, pan, zoom, draw a study circle, inspect known facilities and run image analysis. |
| **2** | Map assistant | Ask location-based questions, navigate to a hospital and read the AI scan report. |
| **3** | Filters and map layers | Change the facility category, radius and visibility of references, predictions and uncertain results. |
| **4** | Accessibility and display | Adjust the dashboard height, map width and zoom threshold for reference outlines. |

**Explore the project:** [Getting started](#1-getting-started) · [Visual user guide](#2-user-guide) · [Architecture](#3-project-details-and-architecture) · [Results](#4-results) · [Data and reproducibility](#5-data-and-reproducibility)

## 1. Getting started

**Requirements:** Google account with Colab and Drive access, an internet connection, the prepared project folder and the saved model workspace (for AI scans). A GPU is optional for normal use and recommended for inference; training is not required to run the app.

[Open the main Colab notebook](https://colab.research.google.com/drive/1A_SHlBrPeNzs8y3fRR5RWF7eRiQOCH19). If you are using your own copy, follow the setup instructions below first.

1. Open `00_Launch_Hospital_Map.ipynb`. The code is hidden by default; the form contains two folder paths and two checkboxes.
2. Select your viewing preferences and press the single **Run** button. Allow Google Drive access if prompted.
3. The output shows **Open Hospital Map in a new tab** first, with the interactive map underneath if `INLINE_VIEW` is checked. Keep Colab connected while using either view.

![Actual launcher with Run button, display checkboxes and new-tab link highlighted](screenshots/launcher_controls.jpg)

*Launcher screenshot — Folder values are masked for privacy. The yellow boxes identify the Run button, viewing checkboxes and new-tab link.*

| Viewing option | INLINE_VIEW | AUTO_OPEN_TAB | What happens |
| --- | --- | --- | --- |
| Both views (default) | Checked | Checked | Shows the inline map and attempts to open the separate tab. |
| Within Colab only | Checked | Unchecked | Shows the inline map; the manual new-tab link is still available. |
| Separate tab only | Unchecked | Checked | Shows the link and attempts to open a tab automatically. |
| Open manually | Unchecked | Unchecked | Shows the link only; click it to open the app. |

If automatic opening is blocked, click **Open Hospital Map in a new tab**. Both views share the same Python backend, data and model, but maintain their own map selection and chat history. The separate tab starts at **800 px**; the inline map starts at **1100 px**. Smaller screens may need more room to keep controls readable. Adjust the height in Accessibility & display.

### Set up a copy in your own Google Drive

1. Open the [project folder](https://drive.google.com/drive/folders/1iCC4k4HgIxnz2RnyIY_qt7hxHSLoEVJB). Download/copy the prepared project into your own Google Drive. Preserve the original directory names and file contents; a shared-folder shortcut alone may not expose all the files in Colab. You need read access to the prepared data and the saved model; the original model workspace is a separate folder and must be provided by the project owner. The public repository alone does not contain the model or all prepared GeoPackages.
2. In Colab, set `PROJECT_FOLDER` to the folder containing `01_Notebooks` and `03_Data`, and `MODEL_FOLDER` to the folder containing `official_mask_training`. For example, if you copied them into the root of My Drive:

   ```python
   PROJECT_FOLDER = "/content/drive/MyDrive/Hospital_Project"
   MODEL_FOLDER = "/content/drive/MyDrive/OSS4008_Hospital_AI_Pilot"
   ```

   These are example paths; use the actual names and locations in your Drive. Do not change the model checksum, notebook checksum or file identifiers to work around a missing file. If a verified file is missing, obtain the matching version from the project owner.
3. The prepared data folder must contain the original `odhf_facilities.csv`, `odhf_facilities.source.json`, and `hospital_subsets_v2/` with its `inventory.json`, `official_trace_cache.json` and active GeoPackages listed in the inventory. Keep the filenames and checksums intact. The model folder must contain the following saved run:

   ```text
   OSS4008_Hospital_AI_Pilot/
     official_mask_training/
       a7fa3201b9d4f658/
         preparation.json
         dataset/split_manifest.csv
         run_0539c48a24c3/
           training_report.json
           mask_model_torchscript.pt
   ```

   Copy the full run folder if available so the training history, previews and evaluation are also retained. The app verifies the original exported model and split before running inference. Without the model, the reference map can still run, but AI analysis will be unavailable.
4. Open the launcher from the copied project and run it. The map requires an internet connection for basemaps and location search, and image analysis uses available approved regional imagery or authorized local RGB GeoTIFFs. If the notebook reports a version mismatch, refresh Colab and obtain the matching launcher and supporting map notebook. If you are using files from GitHub, put `code/notebooks/` into `01_Notebooks/`, `code/app/` into `02_App/`, and `data/` into `03_Data/` in the Drive project; obtain the rest of the prepared data and model separately.

## 2. User guide

The [illustrated PDF guide](https://drive.google.com/file/d/1ZcNVsCi3KxmogXM7YpsP8NwiKZ80cBkV/view) is also accessible from the **User guide** button in the application header. The README covers the main workflow below.

### Step 1 — Search and select an area (interface 1)

Enter a Canadian location and click **Search**. Select an area radius or draw a custom circle. Known facilities appear automatically; the image model does not run until requested. Use **Clear selection** to return to the location-based study area, **Reset view** to return to overview zoom, and the layer selector to switch basemaps.

![Drawn study circle around a location in Kitchener](screenshots/guide_02_study_circle.jpg)

*Figure 2 — A manually drawn 1.7 km study circle. The footer reports zero mapped locations in this selection; this does not prove that no hospital exists there.*

### Step 2 — Find hospitals with the assistant (interface 2)

Ask a location-based question, review the resolved location and use **Navigate** to move the map to a result. Distances are straight-line distances, not driving directions. For a specific facility, open its popup and choose **Ask about this facility**; verify current medical services directly with the provider.

![Enlarged assistant conversation with two hospital results and Navigate buttons](screenshots/guide_03_assistant_navigation.jpg)

*Figure 3 — A request for hospitals within 5 km of Victoria Street, Kitchener resolved to Victoria Park and returned two reference records. Always check the resolved search location.*

### Step 3 — Inspect the geographic reference outline (interface 1)

Zoom in to see candidate building footprints selected from official building data. Gold outlines replace red pins when a suitable footprint is available; dashed gold denotes lower confidence. They are not AI predictions or independently verified roof labels.

![Gold geographic candidate at St. Mary's General Hospital with facility popup](screenshots/guide_04_reference_outline.jpg)

*Figure 4 — St. Mary's General Hospital with the geographic reference candidate visible. The AI layer is not displaying predictions in this screenshot.*

### Step 4 — Run AI and compare the boundaries (interfaces 1 and 2)

Select a city or draw a circle and click **Run AI**. The saved model analyzes available approved aerial imagery around the mapped hospital sites. Zoom in or click Navigate to compare the gold reference and green matching prediction. Changing the study area clears stale results.

![Close-up of green AI prediction and gold reference footprint at St. Mary's General Hospital](screenshots/guide_05_ai_outline.jpg)

*Figure 5 — The green AI prediction overlaps the gold reference. Differences in roof boundaries remain visible. This is a reference-guided experiment, not independent verification of hospital identity.*

### Step 5 — Interpret the scan results (interface 2)

The assistant reports matched outlines, unmatched predictions (possible errors), missed eligible references and unscored predictions. Expand **Technical details** for coverage and comparison thresholds. To select imagery independently of hospital records, draw a 20–500 m circle and choose **Image-only test** where approved imagery exists.

![Enlarged Kitchener AI report showing two matches and two of two images processed](screenshots/guide_06_scan_report.jpg)

*Figure 6 — Two requested site images processed, two eligible outlines matched, zero unmatched, missed or uncertain predictions. The displayed 100% precision, recall and F1 are reference-agreement scores for these two outlines only, not general model accuracy.*

### Step 6 — Customize filters and display (interfaces 3 and 4)

![Enlarged filter and accessibility controls](screenshots/guide_07_filter_controls.jpg)

*Figure 7 — Controls captured before the colour-dot update. The current release defaults to 800 px in a separate tab, 1100 px inline, 70% map width and trace zoom 16.*

| Control | Purpose |
| --- | --- |
| Facility type | Select which healthcare facilities are shown. Hospitals are the default. |
| Area radius | Choose the study radius (5–100 km); a drawn circle overrides it. |
| Known facilities | Shows red reference pins at overview zoom and gold candidate building outlines when zoomed in. |
| AI predicted boundaries | Shows model results after Run AI; no scan is performed by default. |
| Show unmatched / uncertain predictions | Reveals orange and grey predictions normally hidden in a guided scan. These are possible errors, not verified false positives. |
| Reset filters | Restores hospital filter, 25 km radius and default layer visibility; clears custom selection. |
| Height / Map width | Resize the dashboard and map/assistant split. Default width is 70%. |
| Trace zoom / Reset size | Choose when reference outlines replace pins (default zoom 16); reset size to the defaults for the current viewing mode. |

### Map colours

| Colour | Meaning |
| --- | --- |
| 🔴 Red | Known facility location at overview zoom, or a location without an outline. |
| 🟡 Gold | Candidate building footprint selected from official geographic data; dashed gold indicates lower confidence. |
| 🟢 Green | AI outline matching a reference footprint at IoU ≥ 0.50. |
| 🟣 Purple (dashed) | Eligible reference outline not matched by the AI. |
| 🟠 Orange | Unmatched AI prediction; possible incorrect detection. |
| ⚪ Grey | Unscored prediction due to uncertain reference or imagery coverage. |

Each checkbox controls more than one colour because it represents a group of related map features. Hover over its label to see the explanation. Red and gold are both **Known facilities**; orange is not a known facility.

## 3. Project details and architecture

The interface uses Leaflet for the map and HTML/CSS/JavaScript for interaction, with a Python backend hosted by Google Colab. The separate-tab view uses a session-local HTTP server and Colab's proxy; the inline view uses Colab callbacks. Both run the same saved model and geographic queries.

[System architecture (editable Word)](https://drive.google.com/open?id=1SB0AV057xyp4hAJNw13-Exe0HjHn8iXY) · [Final report](https://docs.google.com/document/d/1GpGBvhzh0Va78ouVoS5B0iTYELAVvKt8/edit) · [Maintenance map](https://docs.google.com/document/d/1KcWOOv31F8R7-T1ntrXAwGG94HI4eu9D/edit) · [Poster](https://drive.google.com/file/d/1WalT116f1Qhj6S0o8X-P-8J33W8jviqi/view)

```mermaid
flowchart TD
    A[Official facility locations, building polygons and roads] --> B[Spatial filtering and footprint ranking]
    B --> C[National candidate footprint cache]
    B --> D[Ontario RGB images and automatic masks]
    D --> E[Train U-Net segmentation model]
    C --> F[Map and assistant]
    E --> G[Saved model inference on approved imagery]
    G --> F
```

### Geographic preparation

I used hospital coordinates from Statistics Canada's Open Database of Healthcare Facilities (ODHF), building polygons from the Open Database of Buildings (ODB), and road centrelines from the National Road Network (NRN). The preparation notebook extracts features within 500 m of hospital reference locations. The ranking code uses footprint size, distance and road context to select likely hospital buildings. It leaves uncertain or missing cases unresolved rather than drawing a made-up boundary.

The final prepared national dataset covers 676 coordinate sites. Of these, 555 have nearby building data and all 676 have road data. The matching workflow selected 481 candidate sites (395 standard, 86 lower-confidence), left 44 ambiguous, 30 without a plausible match and 121 without nearby footprint data. This is data availability and candidate selection, not detection accuracy.

### AI training

The model uses U-Net with a ResNet18 encoder. I acquired clean 1024 × 1024 RGB aerial images centred on available Ontario footprints, then converted the geographic polygons into aligned pixel masks. The model receives resized 512 × 512 RGB images and learns to predict hospital pixels. The reference polygons act as automatic training labels, not independently verified ground truth. Uncertain pixels are ignored. Road and geometry measurements are stored for analysis but are not direct model inputs; hospital coordinates are not supplied to the neural network.

Of 133 eligible targets, 113 produced usable images and 20 were excluded, mainly because the imagery was transparent. The site-grouped split was 72 training, 21 validation and 20 test images. Training ran for 50 epochs with BCE + Dice loss and AdamW; the best validation checkpoint was epoch 40. An earlier YOLO bounding-box pilot was explored, but the final map uses the U-Net model because it predicts more detailed outlines.

### Canada-wide model inference and imagery coverage

The same saved model is used without retraining. The scanner accepts Canadian locations, tries the original Ontario imagery service or the [GeoNB high-resolution imagery service](https://geonb.snb.ca/image/rest/services/Imagery/HighResolution_Imagery/ImageServer) (see the [New Brunswick open imagery licence and catalogue](https://www.gnb.ca/en/campaign/geonb/data-catalogue/orthoimagery.html)), and compares predictions with the national footprint cache. The New Brunswick connection has been configured and locally tested with simulated imagery; live provider access and model performance outside Ontario remain unverified. Images that are unavailable or unusable are reported as incomplete coverage, not missed hospitals. The 20–500 m image-only test limit is unchanged.

To enable another location, place a licensed, georeferenced 8-bit natural-colour RGB GeoTIFF (approximately 1 m ground resolution or finer) in `03_Data/analysis_imagery/`. Beside `city.tif`, save `city.tif.json` containing the actual source and licence URLs, attribution and `"analysis_allowed": true` only after confirming permission for image analysis and caching. For instance, the metadata keys are `source_url`, `license_url`, `attribution`, and `analysis_allowed`. The raster must cover each requested chip completely. No source-code changes are required. The app will use a matching raster when its configured service is unavailable; it never analyzes Esri display basemap tiles. Do not publish imagery unless its licence permits redistribution.

The original training and reported case studies are from Ontario. No Canada-wide accuracy is claimed.

## 4. Results

### Held-out image segmentation test

| Metric | Result |
| --- | ---: |
| Pixel precision | 72.9% |
| Pixel recall | 85.5% |
| Intersection over Union (IoU) | 64.9% |
| Dice score | 78.7% |

These scores measure agreement with automatic footprint masks on 20 held-out images. They do not establish independent hospital-identification accuracy. IoU measures the overlap divided by the union of the predicted and reference regions.

### Ottawa case study — live hospital-site scan

| Result | Value |
| --- | ---: |
| Requested site images processed | 9/9 |
| Predicted regions | 10 |
| Matched eligible reference footprints | 6 |
| Unmatched predictions | 2 |
| Missed eligible reference footprints | 0 |
| Unscored predictions | 2 |
| Reference-agreement precision | 75.0% |
| Reference-agreement recall | 100.0% |
| Reference-agreement F1 | 85.7% |

All six eligible outlines were matched at IoU ≥ 0.50. Four training sites and two validation sites overlapped this scan. The 100% image coverage refers to the requested hospital-site imagery, not the whole city. A separate image-only test in an area without mapped hospitals generated several likely commercial-building confusions; these were not independently verified. Therefore the app reports unmatched, missed and uncertain cases separately instead of claiming confirmed false positives or false negatives.

![Ottawa reference-guided scan and original technical report](screenshots/ottawa_city_scan.jpg)

*Ottawa demonstration — Earlier interface and technical report, retained as evidence of the live scan.*

#### Visual boundary comparison

![Example of overlapping geographic and AI building boundaries](screenshots/hospital_boundary_01.jpg)

![Detailed comparison of irregular roof wings and courtyard openings](screenshots/hospital_boundary_02.jpg)

*Earlier qualitative examples — Gold is the geographic candidate; green is the matching image-model prediction. Differences along roof wings and courtyards illustrate the limits of agreement with automatic geographic labels. These are not additional independently scored test cases.*

### Kitchener case study

A 5 km search around Victoria Park returned St. Mary’s General Hospital and Grand River Hospital – Kitchener-Waterloo. The AI processed 2/2 requested site images and matched 2/2 eligible outlines with zero unmatched, missed or uncertain predictions. Precision, recall and F1 were each 100% against these two reference outlines. This is a small reference-guided demonstration, not independent detection accuracy.

![Full Kitchener application after the reference-guided scan](screenshots/kitchener_overview.jpg)

*Full Kitchener application — Unannotated view of the map, scan report and controls.*

## 5. Data and reproducibility

The [data source workbook](https://drive.google.com/open?id=12XJT2dfE9csSZoHLAsoQUsHuH6kdJ6kI) in `03_Data/Data_Sources.xlsx` lists the datasets, download links and purpose. Primary sources:

- [Statistics Canada — Open Database of Healthcare Facilities](https://www.statcan.gc.ca/en/lode/databases/odhf)
- [Statistics Canada — Open Database of Buildings v3](https://www150.statcan.gc.ca/n1/pub/34-26-0001/342600012018001-eng.htm)
- [Statistics Canada — National Road Network downloads](https://geo.statcan.gc.ca/nrn_rrn/)
- [Ontario imagery catalogue](https://data.ontario.ca/dataset/open-ontario-imagery) and [imagery service](https://ws.geoservices.lrc.gov.on.ca/arcgis5/rest/services/AerialImagery/GEO_Imagery_Data_Service_2023to2027/ImageServer)

If you need to rebuild the geographic data rather than use the prepared copy, place the official ODB ZIPs and ODHF CSV in `03_Data/`, set your project path in `01_Prepare_Geospatial_Data.ipynb`, and run it. It downloads missing road ZIPs to temporary storage and reuses valid existing extracts. Then run `02_Match_Hospital_Footprints.ipynb` to review the candidate ranking. The main application uses the version-matched footprint cache. A rebuild from a fresh account has not been fully tested; the prepared data is the recommended route. Do not regenerate unchanged provinces unnecessarily.

To reproduce training, open `03_AI_Training.ipynb`, choose a T4 GPU, set the two folders, check the applicable source rights, and run the cell. The default is 50 epochs and all standard Ontario targets. A new training run may have different results. The current map deliberately loads the original verified model; switching to a new checkpoint requires updating the reviewed model configuration and checksums, not bypassing validation.

## 6. Project folders and files

```text
Project/
  README.md                         Start here
  01_Notebooks/
    00_Launch_Hospital_Map.ipynb     Run the app
    01_Prepare_Geospatial_Data.ipynb Prepare geographic data (optional)
    02_Match_Hospital_Footprints.ipynb Match building polygons (optional)
    03_AI_Training.ipynb             Train the model (optional)
    04_Hospital_Map.ipynb            Map implementation (loaded by 00)
    05_Publish_to_GitHub.ipynb       Publish to GitHub (author only)
  02_App/                           Python source and focused tests
  03_Data/                          Prepared data and source workbook
  04_Results/official_matching_v2/  Geographic matching results
  00_Documentation/                 User guide, final report, maintenance map, poster and architecture
  screenshots/                      Application screenshots
```

The saved model workspace is separate from `Project`. This is intentional: the launcher does not download imagery or train a model when opening the map. The publishing notebook includes the current source, documentation, selected small data, current geographic matching results and screenshots; bulk imagery, raw archives and model weights are not automatically published. The project owner must provide authorized access to the remaining data/model files. The publishing notebook is for the author, not required to use the app. Its student folder and repository configuration must not be used to modify another student's work.

`02_App/` includes `app.py` (interface), `hospital_chat.py` (assistant), `hospital_mask_inference.py` (saved model inference), `hospital_footprint.py` and `official_hospital_match.py` (geographic outlines), `prepare_odhf.py` (facility preparation), dependency list and focused tests. `03_Data/` contains the source workbook, ODHF CSV and geographic subset/cache files. `04_Results/official_matching_v2/` stores footprint matching outputs, and `screenshots/` holds the images used here. On GitHub, notebooks and app code are under `code/`, documentation under `docs/`, and selected data under `data/`.

## 7. Limitations

The map searches known hospital records nationwide. The saved Ontario-trained model can now run outside Ontario using supported imagery. Automated imagery sources are configured for Ontario and New Brunswick; other locations require authorized local imagery. Coverage is not nationwide, and performance outside Ontario has not been validated. Hospital identity cannot be inferred reliably from roof shape alone. Geographic source coverage is uneven, and the automatically selected labels may contain wrong buildings or incomplete campuses. Independent validation on verified hospital and nonhospital buildings, additional automatic provincial imagery sources, and more diverse negative training examples would improve the research. The map is a course research prototype, not a clinical or emergency navigation service.

Keep source attribution visible. Esri basemaps are used for visualization; Ontario aerial images used for training and regional imagery used for inference are subject to collection-specific rights. The screenshots retain available map attribution and are supplied as course demonstration evidence; check provider terms before public redistribution. No raw imagery should be published without the applicable rights. The model and data files should only be shared where permitted. U-Net reference: [Ronneberger et al. (2015)](https://arxiv.org/abs/1505.04597).

## Development log

| Period | Work completed |
| --- | --- |
| September–October 2026 | Project design, Google Earth Engine exploration and Halifax imagery/reference pilot. |
| Early November 2026 | Canadian facility map, search, radius filters and initial navigation assistant. |
| Late November 2026 | Experiments with building tracing, weak labels and YOLO; identified limitations of the initial method. |
| Early December 2026 | Official building and road data prepared, national footprint selection integrated, U-Net trained and evaluated against automatic masks. |
| December 6, 2026 | Live Ontario inference and Ottawa city-scale scan demonstrated; results and system architecture documented; launcher and handover documentation simplified; notebooks renumbered and architecture made editable. |
| December 7, 2026 | Added experimental cross-province inference, GeoNB imagery routing and support for authorized local aerial images; Ontario training results unchanged. |
| December 7, 2026 | Updated the handover poster and 800 px standalone layout; expanded the README with seven original figures from the user guide, numbered interface explanations and enlarged scan results. |

Full development history: [Master Progress](https://docs.google.com/document/d/19Paw2MMlCWBhAub5WZxuL5i6IXSeOX4IxL02t_ogUKA/edit). 

