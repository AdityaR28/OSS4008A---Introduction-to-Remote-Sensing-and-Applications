# Hospital Infrastructure in Canada

Hamza Arab · OSS 4008 — Remote Sensing and Applications · Carleton University · December 2026

I built this application to explore hospital infrastructure across Canada and test whether high-resolution overhead imagery can help identify hospital buildings. The app combines official geographic data with a trained image segmentation model. It runs directly in Google Colab and does not require a separate web server.

## What the app looks like

![Ottawa city selection with hospital locations, navigation and AI results](screenshots/ottawa_city_scan.jpg)

*Live Ottawa demonstration: the circle selects recorded hospitals, and the assistant reports the results of the Ontario hospital-site image analysis. The screenshot shows an earlier, more technical version of the report; the current interface presents a shorter summary with expandable details.*

![Hospital candidate with overlapping geographic and AI boundaries](screenshots/hospital_boundary_01.jpg)

*Gold is the mapped building footprint selected by the GIS workflow; green is a matching image-model prediction. The outlines do not need to be identical to count as a match.*

![Detailed comparison showing irregular wings and courtyard openings](screenshots/hospital_boundary_02.jpg)

*The model follows much of the roof, but also extends outside the mapped boundary and misses some details. These examples are visual demonstrations, not a separate accuracy test.*

## Run the app

[Open 00_Launch_Hospital_Map.ipynb in Google Colab](https://colab.research.google.com/drive/1A_SHlBrPeNzs8y3fRR5RWF7eRiQOCH19). The original project paths are filled in. Press Run in the single cell and allow Google Drive access when prompted. The map appears beneath the cell. No training or geographic data processing is required when the prepared files and saved model are present. A GPU is optional for the map and recommended for image inference; training requires a GPU.

The launcher has two editable folder fields. If you are using a copy of the project, change these to your own Drive paths before running it. The implementation is hidden by default using Colab's form view; use **Show code** if you want to inspect it. The previous version displayed the full loader code:

![Previous launcher code before the form-view cleanup](screenshots/launcher_previous.jpg)

## Set up a copy in your own Google Drive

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
4. Open the launcher from the copied project and run it. The map requires an internet connection for basemaps and location search, and the image model uses the Ontario imagery service. If the notebook reports a version mismatch, refresh Colab and obtain the matching launcher and supporting map notebook. If you are using files from GitHub, put `code/notebooks/` into `01_Notebooks/`, `code/app/` into `02_App/`, and `data/` into `03_Data/` in the Drive project; obtain the rest of the prepared data and model separately.

## Using the map

| Action | What it does |
| --- | --- |
| Search | Enter a Canadian city or town. The map displays known facilities nearby. |
| Draw circle | Draw around a city or region to select hospitals and see a list in the assistant. |
| Navigate | Click a red pin or a Navigate button to zoom into a hospital. At zoom 16 or closer, the mapped outline replaces the pin where available. |
| Run AI | Analyze available imagery around all selected Ontario hospital locations and compare the predicted outlines with the saved footprints. This is not an exhaustive city-wide image search. |
| Image-only test | Draw a 20–500 m radius circle in Ontario to test the model without using known hospital locations to choose images. |
| Filters | Change facility type, study radius and visible layers. Enable unmatched/uncertain predictions to inspect possible errors. |
| Accessibility & display | Change map height, width and outline zoom. Defaults: 1100 px, 70% map width and zoom level 16. |
| Map assistant | Ask about recorded facilities, navigate to them, or request the latest scan results. Facility service information depends on available sources and should be verified with the provider. Optional language-model access is not required for the map or scan statistics. |

### Map colours

| Colour | Meaning |
| --- | --- |
| Red | Hospital reference location (or grouped locations at overview zoom). |
| Gold | Candidate building footprint from official geographic data; dashed gold means lower confidence. |
| Green | AI prediction matched to a reference footprint at IoU ≥ 0.50. |
| Orange | Unmatched AI prediction; possible error, not a confirmed false positive. |
| Purple dashed | Eligible reference footprint not matched by the AI; possible missed detection. |
| Grey | Prediction not scored because the reference or image coverage is uncertain. |

## How it works

The [editable system architecture document](https://drive.google.com/open?id=1SB0AV057xyp4hAJNw13-Exe0HjHn8iXY) explains the geographic data pipeline, training, evaluation and city scan. The Word document is in `00_Documentation/` (`docs/` on GitHub). A PDF preview is optional.

### Geographic preparation

I used hospital coordinates from Statistics Canada's Open Database of Healthcare Facilities (ODHF), building polygons from the Open Database of Buildings (ODB), and road centrelines from the National Road Network (NRN). The preparation notebook extracts features within 500 m of hospital reference locations. The ranking code uses footprint size, distance and road context to select likely hospital buildings. It leaves uncertain or missing cases unresolved rather than drawing a made-up boundary.

The final prepared national dataset covers 676 coordinate sites. Of these, 555 have nearby building data and all 676 have road data. The matching workflow selected 481 candidate sites (395 standard, 86 lower-confidence), left 44 ambiguous, 30 without a plausible match and 121 without nearby footprint data. This is data availability and candidate selection, not detection accuracy.

### AI training

The model uses U-Net with a ResNet18 encoder. I acquired clean 1024 × 1024 RGB aerial images centred on available Ontario footprints, then converted the geographic polygons into aligned pixel masks. The model receives resized 512 × 512 RGB images and learns to predict hospital pixels. The reference polygons act as automatic training labels, not independently verified ground truth. Uncertain pixels are ignored. Road and geometry measurements are stored for analysis but are not direct model inputs; hospital coordinates are not supplied to the neural network.

Of 133 eligible targets, 113 produced usable images and 20 were excluded, mainly because the imagery was transparent. The site-grouped split was 72 training, 21 validation and 20 test images. Training ran for 50 epochs with BCE + Dice loss and AdamW; the best validation checkpoint was epoch 40. An earlier YOLO bounding-box pilot was explored, but the final map uses the U-Net model because it predicts more detailed outlines.

## Results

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

## Data and reproducibility

The [data source workbook](https://drive.google.com/open?id=12XJT2dfE9csSZoHLAsoQUsHuH6kdJ6kI) in `03_Data/Data_Sources.xlsx` lists the datasets, download links and purpose. Primary sources:

- [Statistics Canada — Open Database of Healthcare Facilities](https://www.statcan.gc.ca/en/lode/databases/odhf)
- [Statistics Canada — Open Database of Buildings v3](https://www150.statcan.gc.ca/n1/pub/34-26-0001/342600012018001-eng.htm)
- [Statistics Canada — National Road Network downloads](https://geo.statcan.gc.ca/nrn_rrn/)
- [Ontario imagery catalogue](https://data.ontario.ca/dataset/open-ontario-imagery) and [imagery service](https://ws.geoservices.lrc.gov.on.ca/arcgis5/rest/services/AerialImagery/GEO_Imagery_Data_Service_2023to2027/ImageServer)

If you need to rebuild the geographic data rather than use the prepared copy, place the official ODB ZIPs and ODHF CSV in `03_Data/`, set your project path in `01_Prepare_Geospatial_Data.ipynb`, and run it. It downloads missing road ZIPs to temporary storage and reuses valid existing extracts. Then run `02_Match_Hospital_Footprints.ipynb` to review the candidate ranking. The main application uses the version-matched footprint cache. A rebuild from a fresh account has not been fully tested; the prepared data is the recommended route. Do not regenerate unchanged provinces unnecessarily.

To reproduce training, open `03_AI_Training.ipynb`, choose a T4 GPU, set the two folders, check the applicable source rights, and run the cell. The default is 50 epochs and all standard Ontario targets. A new training run may have different results. The current map deliberately loads the original verified model; switching to a new checkpoint requires updating the reviewed model configuration and checksums, not bypassing validation.

## Project files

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
  00_Documentation/                 Editable architecture document (PDF optional)
  screenshots/                      Application screenshots
```

The saved model workspace is separate from `Project`. This is intentional: the launcher does not download imagery or train a model when opening the map. The publishing notebook includes the current source, documentation, selected small data, current geographic matching results and screenshots; bulk imagery, raw archives and model weights are not automatically published. The project owner must provide authorized access to the remaining data/model files. The publishing notebook is for the author, not required to use the app. Its student folder and repository configuration must not be used to modify another student's work.

## Limitations and future improvements

The map searches known hospital records nationwide, but the image model is currently limited to Ontario. Hospital identity cannot be inferred reliably from roof shape alone. Geographic source coverage is uneven, and the automatically selected labels may contain wrong buildings or incomplete campuses. Independent validation on verified hospital and nonhospital buildings, additional provinces with suitable imagery, and more diverse negative training examples would improve the research. The map is a course research prototype, not a clinical or emergency navigation service.

Keep source attribution visible. Esri basemaps are used for visualization; Ontario aerial images used for training are subject to collection-specific rights. The screenshots retain available map attribution and are supplied as course demonstration evidence; check provider terms before public redistribution. No raw imagery should be published without the applicable rights. The model and data files should only be shared where permitted. U-Net reference: [Ronneberger et al. (2015)](https://arxiv.org/abs/1505.04597).

## Development log

| Period | Work completed |
| --- | --- |
| September–October 2026 | Project design, Google Earth Engine exploration and Halifax imagery/reference pilot. |
| Early November 2026 | Canadian facility map, search, radius filters and initial navigation assistant. |
| Late November 2026 | Experiments with building tracing, weak labels and YOLO; identified limitations of the initial method. |
| Early December 2026 | Official building and road data prepared, national footprint selection integrated, U-Net trained and evaluated against automatic masks. |
| December 6, 2026 | Live Ontario inference and Ottawa city-scale scan demonstrated; results and system architecture documented; launcher and handover documentation simplified; notebooks renumbered and architecture made editable. |

Full development history: [Master Progress](https://docs.google.com/document/d/19Paw2MMlCWBhAub5WZxuL5i6IXSeOX4IxL02t_ogUKA/edit). The final release still requires a live check of the updated launcher and successful GitHub publication.
