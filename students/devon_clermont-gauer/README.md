# Project 11: Water Bodies of Canada (Lakes, Rivers, Ponds)

[![Open in Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/AdityaR28/OSS4008A---Introduction-to-Remote-Sensing-and-Applications/blob/main/students/devon_clermont-gauer/code/Dashboard.ipynb)

An interactive map that identifies lakes, rivers and ponds across Canada from Sentinel-2 satellite imagery. A segmentation model (U-Net) classifies each pixel as water or not water; detected water bodies are then sorted into lakes, rivers and ponds by size and shape.

## Current status

| Part | Status |
|---|---|
| Dashboard UI (chat panel, map, place labels, legend, grouped toolbar) | Built (Colab notebook and local web app) |
| Integration-ready module (`water_layers.py`) | Shared-UI entry point and reference filter controls |
| Training dataset (14 regions, 665 tiles) | Exported and tiled |
| Test-set corrections in labelme (40 tiles) | Done |
| NDWI baseline | IoU 0.609 pooled, 0.468 averaged across regions |
| U-Net training and evaluation | IoU 0.891 pooled, 0.840 averaged across regions |
| AI detection in the dashboard (`water_ai.py`) | Scan view, drawn box and Auto AI; overlapping tiles, parallel downloads, up to 20,000 km² |
| Lake / river / pond classification (`water_classify.py`) | Width-based rules with HydroLAKES lake hint; filters, legend, counts in chat |
| Chat search (`water_search.py`) | Places, provinces, parks and neighbourhoods; water types; area parts (north/south/east/west, downtown) |
| Map graphics | Smooth, semi-transparent water shapes with outlines |
| Local web app (`app.py`, Streamlit) | Built; runs on your own computer with the same modules as the notebook |

## Folder structure

```
students/devon_clermont-gauer/
├── code/
│   ├── Dashboard.ipynb                  # Colab version: interactive dashboard with AI water detection
│   ├── app.py                           # web app version: run locally with `streamlit run app.py`
│   ├── requirements.txt                 # web app: Python packages
│   ├── .streamlit/config.toml           # web app: settings (hides the Deploy button, no usage statistics)
│   ├── .gitignore                       # web app: keeps the downloaded model and environment out of GitHub
│   ├── water_ai.py                      # shared: AI water detection, runs the U-Net on an area
│   ├── water_classify.py                # shared: sorts detected water into lakes, rivers and ponds
│   ├── water_search.py                  # shared: chat search, reads the message and finds the place (Nominatim)
│   ├── water_layers.py                  # shared: reference map layers and shared-UI controls
│   ├── band_stats.json                  # shared: band rescaling values used by the model
│   ├── water_dataset_export.ipynb       # builds the training dataset
│   ├── test_prep_and_baseline.ipynb     # band stats, labelme test-set prep, NDWI baseline
│   └── unet_training.ipynb              # trains and evaluates the U-Net
├── data/          # dataset description (full dataset on Google Drive, see below)
├── docs/
│   ├── case_studies.pdf
│   ├── project_plan.pdf
│   └── user_manual.pdf
└── results/
    ├── performance/
    │   ├── performance_tests.md
    │   ├── before_after_graphics_ottawa.png
    │   ├── before_after_major_river_trois_rivieres.png
    │   └── before_after_lake_vs_river_wickstrom.png
    ├── dashboard/
    │   ├── dashboard_preview_V1.png
    │   ├── dashboard_preview_V2.png
    │   └── dashboard_preview_V3.png
    ├── baseline/
    │   ├── ndwi_vs_dynamic_world.png
    │   └── ndwi_vs_corrected_masks.png
    ├── training/
    │   ├── training_curves.png
    │   ├── example_predictions.png
    │   └── unet_vs_baselines.png
    ├── classification/
    │   └── classification_tests.md
    └── webapp/
        ├── case_studies.pdf
        ├── webapp_overview.png
        ├── webapp_box_scan.png
        ├── webapp_auto_ai_multiple_scans.png
        ├── webapp_river_reference_layer.png
        ├── webapp_rivers_alberta.png
        ├── webapp_water_manitoba.png
        ├── webapp_rivers_ottawa.png
        ├── webapp_toronto.png
        ├── webapp_lakes_sudbury.png
        ├── webapp_ponds_saskatoon.png
        ├── webapp_lakes_jasper.png
        ├── webapp_rivers_calgary.png
        ├── webapp_yellowknife.png
        ├── webapp_iqaluit.png
        ├── webapp_rivers_downtown_montreal.png
        ├── webapp_rivers_fredericton.png
        ├── webapp_halifax.png
        └── webapp_gander.png
```

## How to run

The project runs in two ways that share the same code (`water_ai.py`, `water_classify.py`, `water_search.py`, `water_layers.py`): a Colab notebook that needs no installation, and a web app that runs on your own computer.

### Colab notebook

**Dashboard:** click the **Open in Colab** badge above, replace `YOUR-PROJECT-ID` in Cell 1 with your Google Earth Engine Cloud project ID (see *Before you start* under Local web app if you don't have one), then **Runtime → Run all**. Cell 1 asks you to sign in to Google once per session. For faster scans, choose **Runtime → Change runtime type → T4 GPU** first. The notebook downloads `water_layers.py`, `water_ai.py`, `water_classify.py`, `water_search.py` and `band_stats.json` from this repo, and the trained model from Google Drive.

- **Reference:** Base map, All water (reference) and Rivers (reference) show reference layers for country-scale viewing (JRC and HydroSHEDS, not AI output). AI results are drawn on top of any reference layer; switch to Base map to see only AI output, since the reference rivers and AI rivers use similar colours.
- **AI:** **Scan view** runs the U-Net on the visible area; **Auto AI** scans automatically when a pan or zoom ends on a close-up view (up to ~1,600 km²) and rescans when zooming in gives finer detail; **AI: drawn box** scans a rectangle; **Clear** removes results. Areas up to 400 km² run at 10 m; larger areas (up to 20,000 km²) run coarser (up to 60 m).
- **Filter:** close-up scans (up to ~1,600 km², 10–20 m) sort water into lakes (blue), rivers (cyan) and ponds (magenta); **Only lakes / Only rivers / Only ponds** redraw the last scan without rescanning. A legend on the map shows the colours.
- **Chat:** type a place and optional water type in the Assistant box, e.g. `lakes in Algonquin Park`, `rivers in downtown Ottawa`, `ponds north Kingston`. The map zooms to the place and runs the AI scan; large places are zoomed in around their centre so the water can be classified. Searching a province or territory (e.g. `rivers in alberta`, `water in manitoba`) shows the Rivers or All water reference layer for that province only, with its outline, since provinces are too large for AI detection. Type `help` for examples or `clear` to remove results.

### Local web app

Runs the same AI in your browser from your own computer (it is not hosted online). It uses an NVIDIA GPU if one is available, otherwise the CPU (slower; tiles are not overlapped, so faint seams are possible).

**Before you start**
- A Google Earth Engine Cloud project (the same one used for the Colab notebook). To create one, sign in at [code.earthengine.google.com/register](https://code.earthengine.google.com/register) and register a noncommercial project; its project ID is shown in the [Google Cloud console](https://console.cloud.google.com/) project picker (ID column).
- Python 3.10 to 3.12 and Git. Windows users: install Ubuntu through WSL (`wsl --install` in PowerShell, then restart) and run every command below in the Ubuntu terminal.
- About 3 GB of free disk space (Python packages and the ~100 MB model).

**First-time setup** (Ubuntu / WSL / macOS terminal)
1. Install the Python tools (Ubuntu / WSL only):
   ```
   sudo apt update && sudo apt install -y python3-venv python3-pip git
   ```
2. Download the project and open the code folder (in WSL, keep it in your Linux home folder; running from a Windows or OneDrive folder is slow):
   ```
   cd ~
   git clone --depth 1 https://github.com/AdityaR28/OSS4008A---Introduction-to-Remote-Sensing-and-Applications.git
   cd OSS4008A---Introduction-to-Remote-Sensing-and-Applications/students/devon_clermont-gauer/code
   ```
3. Create and activate a Python environment:
   ```
   python3 -m venv .venv
   source .venv/bin/activate
   ```
4. NVIDIA GPU only: install PyTorch for your CUDA version using the command from [pytorch.org](https://pytorch.org/get-started/locally/). Skip this step to run on the CPU.
5. Install the packages (takes a few minutes):
   ```
   pip install -r requirements.txt
   ```
6. Sign in to Earth Engine (once per computer). It prints a link: open it, sign in with the Google account that owns your project, and paste the code it gives you back into the terminal:
   ```
   earthengine authenticate --auth_mode=notebook
   ```

**Run the app** (every time)
1. Open a terminal in the code folder and activate the environment:
   ```
   cd ~/OSS4008A---Introduction-to-Remote-Sensing-and-Applications/students/devon_clermont-gauer/code
   source .venv/bin/activate
   ```
2. Set your project ID (replace `your-project-id`) and start the app:
   ```
   export EE_PROJECT=your-project-id
   streamlit run app.py
   ```
3. Open `http://localhost:8501` in your browser. The first start downloads the model to `models/` (about a minute).
4. To stop the app, press Ctrl+C in the terminal.

To avoid setting the project ID each time, add it to your terminal settings once: `echo 'export EE_PROJECT=your-project-id' >> ~/.bashrc`.

**If something goes wrong**
- *Start-up failed / project not found:* `EE_PROJECT` is not set or does not match your project ID exactly (check with `echo $EE_PROJECT`), or you signed in with a different Google account; run the sign-in step again with the right account.
- *`earthengine` or `streamlit`: command not found:* the environment is not active; run `source .venv/bin/activate`.
- *`gio: ... Operation not supported`* (WSL): harmless; open `http://localhost:8501` in your Windows browser yourself.
- *The page says the AI runs on CPU although you have an NVIDIA GPU:* reinstall PyTorch from pytorch.org (step 4). In WSL the GPU also needs a current NVIDIA Windows driver (`nvidia-smi` should list it).

The chat, Reference, AI and Filter controls work as in the notebook. Differences in the web app:
- Results stay on the map (up to 20); a new scan replaces results it mostly covers, and filters apply to all results.
- Moving the map or sending a new message stops a running scan; a progress bar shows download and AI progress.
- A drawn box is coloured by size: green (classified into lakes, rivers and ponds), orange (all water only, over ~1,600 km²) or red (over the 20,000 km² limit), with its area in km².
- Chat search scans exactly the area shown on screen.

### Other notebooks

Open them in Colab from the `code/` folder:
- **water_dataset_export:** Cell 4 starts 14 Earth Engine exports to your Google Drive. If the exports already exist, run Cells 1–3, skip Cells 4–5, then run Cells 6–9.
- **test_prep_and_baseline:** run Cells 1, 2 and 5. Don't re-run Cell 3 after corrections have started: it overwrites the corrected labelme files. Cell 4 converts corrected labelme files into masks.
- **unet_training:** set **Runtime → Change runtime type → T4 GPU**, then run all cells.

## User manual

The user manual, with an annotated screenshot of the screen, is in [docs/user_manual.pdf](docs/user_manual.pdf). It covers the screen layout, the four ways to find water (chat search, Scan view, drawn box and Auto AI), how to read a result, filters, reference layers, and tips and troubleshooting. Both versions (Colab notebook and web app) have the same controls.

## Method

**Water detection rule:** water absorbs near-infrared (Sentinel-2 B8) and shortwave-infrared (B11) light, so it appears dark in those bands while land appears bright. The Normalized Difference Water Index, NDWI = (B3 − B8) / (B3 + B8), is positive over water (McFeeters, 1996). The U-Net learns this spectral pattern plus shape and context, which helps it reject look-alikes such as shadows, wet soil and asphalt.

**Prediction:** the U-Net runs on overlapping 256 × 256 tiles that are blended together (weighted towards each tile's centre), removing seams at tile edges. Gaps fully surrounded by detected water are filled if they are spectrally water (NDWI > 0); islands (NDWI < 0) remain land.

**Classification (10–20 m resolution only):** water is split into wide and narrow (< 300 m) parts by local width.
- **River:** a narrow part ≥ 500 m long and thin (length ≥ 8× width when connected, ≥ 15× when standalone or a dead end) that leaves the scanned area or links two water bodies; broken river pieces within 150 m are rejoined. Also river widenings (joined to river channels, widest ≤ 1 km) and major rivers (long, evenly wide, crossing the view with 2+ tributaries, e.g. the St. Lawrence).
- **Lake:** other water ≥ 2 ha, including dead-end bays. AI-detected water inside a mapped lake (HydroLAKES, ≥ 10 ha) is labelled lake; HydroLAKES only labels water the AI found and never adds or removes water.
- **Pond:** other separate water < 2 ha (Biggs et al., 2005).

Depth is the traditional lake/pond distinction, but it can't be measured from satellite imagery, so surface area is used instead.

**Search:** chat messages are read by keyword matching (place, water type, area part). The place is found with OpenStreetMap Nominatim (Canada only). The map zooms to the place, closer if needed until the screen covers no more than ~1,600 km², and the area on screen is scanned so it can be classified.

## Dataset

Sentinel-2 image tiles paired with water masks, 256×256 pixels at 10 m (2.56 km per side). Summer composites (June–September 2024) to avoid ice. Whole regions are assigned to one split so the model is always tested on places it never trained on.

**Labelling rule:** water = visible open surface water (lakes, rivers, ponds, ocean). Vegetated wetlands and reed-filled potholes are not labelled as water. Ocean is labelled as water and is excluded later when classifying lakes.

| Split | Regions | Tiles |
|---|---|---|
| Train | algonquin, fraser_delta, lake_louise, mackenzie_delta, peace_athabasca, prairie_potholes, quebec_city, toronto | 396 |
| Validation | north_manitoba, ottawa | 112 |
| Test | iqaluit, kejimkujik, minnedosa, winnipeg | 157 |

**Full dataset (~372 MB):** [Google Drive folder](https://drive.google.com/drive/folders/1QlQR3KWzcUz68h5cVU4suzOqYILWnGtP?usp=sharing)
Each tile is a GeoTIFF: `images/` hold Sentinel-2 bands B2, B3, B4, B8, B11 (blue, green, red, NIR, SWIR); `masks/` hold water masks (1 = water, 0 = not water). The dataset isn't committed to GitHub.

**Trained model:** `unet_resnet34_best.pth` (~100 MB) is shared on [Google Drive](https://drive.google.com/file/d/1ZvIHmtM5tdOvZHpJC5JdmKNEVgkQbkL4/view?usp=sharing) because it exceeds the course's 50 MB file limit. The notebook and the web app download it automatically.

## Data sources

| Dataset | Use | Licence |
|---|---|---|
| Sentinel-2 SR Harmonized (Copernicus/ESA) | Satellite imagery | Copernicus open data; attribution required |
| Dynamic World V1 (Google / WRI) | Training labels (water masks) | CC BY 4.0 |
| JRC Global Surface Water v1.4 | "All water" reference layer (country-scale view, not AI) | Free use with attribution |
| HydroSHEDS Free Flowing Rivers (WWF) | "Rivers" reference layer (approximate river courses, not AI) | Free use with attribution |
| LSIB Simple 2017 (US Department of State) | Canada boundary | Public domain |
| National Hydro Network (NRCan) | Planned: validating results against official Canadian data | Open Government Licence – Canada |
| HydroLAKES v1.0 (Messager et al., 2016) | Labels AI-detected water inside mapped lakes as lake (not used for detection) | CC BY 4.0 |
| OpenStreetMap Nominatim | Place search in the chat | © OpenStreetMap contributors, ODbL; [usage policy](https://operations.osmfoundation.org/policies/nominatim/) |
| Esri World Imagery and World Boundaries and Places | Base map and place labels | Esri terms of use; attribution shown on the map |
| FAO GAUL 2015, level 1 (simplified 500 m) | Province and territory outlines for province searches (notebook and web app) | FAO GAUL terms; non-commercial use with attribution |


Global datasets are used for imagery and labels because no Canadian source offers free 10 m coverage nationwide; Canada's National Hydro Network is planned for validation.

## Known limitations

**Detection**
- Water features narrower than ~10 m are below the image resolution; rivers only 2–3 pixels wide (20–30 m), and dark vegetated or tundra channels, are often missed.
- Water under tree canopy, very shallow or turbid water may be missed.
- Gaps can remain in large water bodies where the summer composite shows cloud shadow, sun glint or algae.
- Persistent cloud reduces usable imagery in some northern and coastal regions (e.g. part of Gander Lake, NL, is missed).
- Training labels come from Dynamic World and contain some errors; the model scores below Dynamic World on the test set (IoU 0.891 vs 0.929), partly because the corrected test masks were drafted from Dynamic World.
- Urban rivers are the weakest case (Winnipeg test region, IoU 0.783).
- The test set is small (40 hand-corrected tiles from 4 regions).

**Scale**
- Areas larger than 400 km² run at a coarser resolution (up to 60 m); water narrower than about three pixels may be missed, and coarse-resolution accuracy has not been evaluated.
- AI detection is limited to 20,000 km²; reference layers cover country-scale viewing.
- Colab notebook: Auto AI scans when a pan or zoom ends; Colab can't run timers, so there's no delay before scanning, and a running scan can't be cancelled by moving the map (the web app can stop it).
- Scans are much slower without a GPU (Colab free-tier limit, or a computer without an NVIDIA GPU): about 1–2 minutes instead of seconds.

**Classification**
- Classification is a rule-based approximation, checked visually on case studies; it has not been measured quantitatively, since the test masks mark only water / not water.
- Only applied at 10–20 m resolution (areas up to ~1,600 km²).
- Water bodies cut off by the scan edge are judged only on the visible part (partly offset by the lake hint for mapped lakes).
- In lake-chain landscapes, small unmapped lakes (< 10 ha), straits between islands and wetland networks can be confused with rivers.
- River reaches inside a mapped reservoir (e.g. the lower Péribonka at Lac Saint-Jean) are labelled lake.
- Very wide rivers are labelled river only when tributaries are in view (e.g. the St. Lawrence at Montreal is labelled lake); sea water crossing the view can be labelled river (e.g. Halifax Harbour, Frobisher Bay); the Great Lakes are labelled lake.
- River widenings mapped as lakes (e.g. Lac Deschênes on the Ottawa River) are labelled lake.
- Narrow rivers the AI doesn't detect can't be classified.

**Search**
- Keyword matching, not a language model: it understands places, water types (lakes/rivers/ponds), halves (north/south/east/west) and downtown/centre. It can't search by landscape type (e.g. marshes, tundra).
- Large places (cities, parks) are scanned only around their centre, up to ~1,600 km²; pan and use Scan view (or Auto AI) to see more.
- Provinces are far larger than the 20,000 km² AI limit, so province searches are not scanned by the AI: both versions show the reference layer for that province (not AI output).

**Reference layers**
- The HydroSHEDS river layer (derived from ~500 m elevation data) can be offset from the actual channel at close zoom.

**Web app**
- Runs locally only; it is not hosted online, and each user needs their own Earth Engine project.
- Results are kept only while the browser tab is open.

## Progress log

| Date | Update |
|---|---|
| 2026-10-19 | **Progress 1:** project plan presented (objectives, datasets, tools, water and classification rules). |
| 2026-11-07 | Built the dashboard: chat placeholder, map of Canada, layer buttons (all, permanent, seasonal water, rivers), loading messages; map layers moved into `water_layers.py`. |
| 2026-11-07 | Built the dataset pipeline: 12 regions exported from Earth Engine, tiled into 576 image/mask pairs, split by region. |
| 2026-11-08 | Added dataset summary and preview images; shared the full dataset via Google Drive; set up the GitHub folder and README. |
| 2026-11-09 | **Progress 2:** dashboard UI review. |
| 2026-11-14 | Added two test regions, Minnedosa (prairie potholes, MB) and Winnipeg (urban rivers, MB): test set now 4 regions / 157 tiles; dataset now 14 regions / 665 tiles. Updated the export notebook (regions, previews for new tiles). |
| 2026-11-14 | Set the labelling rule: open surface water only (lakes, rivers, ponds, ocean); vegetated wetlands are not labelled as water. |
| 2026-11-14 | Made `water_layers.py` integration-ready: `show_water()` entry point, `build_water_controls()` filter buttons that work on a shared map, and `PROJECT_INFO`. |
| 2026-11-14 | Created `water_test_prep_and_baseline.ipynb`: band statistics from training tiles; NDWI baseline vs Dynamic World on the test set (IoU 0.546 overall; best Iqaluit 0.708, worst Minnedosa 0.203). |
| 2026-11-15 | Built the labelme correction pipeline (draft polygons → labelme → corrected masks) and verified the 40 tiles to be used. |
| 2026-11-16 | Corrected 40 test tiles in labelme (open water only). NDWI baseline vs corrected masks: IoU 0.609 pooled, 0.468 region average. |
| 2026-11-16 | Trained the U-Net (ResNet-34 encoder, 50 epochs; best validation IoU 0.964 vs Dynamic World labels). Test IoU vs corrected masks: 0.891 pooled, 0.840 region average, far above NDWI; largest gain on prairie ponds (Minnedosa 0.168 → 0.760). Below Dynamic World (0.929 / 0.905), which is expected since the model learns from Dynamic World labels and the corrected masks were drafted from them. Weakest region: Winnipeg (urban rivers, 0.783). |
| 2026-11-16 | Wrote `water_ai.py`: runs the trained U-Net on Sentinel-2 imagery for a drawn box, replacing the Dynamic World placeholder so detection in the tool is done by AI. |
| 2026-11-16 | AI detection now scales resolution with box size: full 10 m detail up to 200 km², coarser (up to 50 m) for boxes up to 5,000 km². A ~5,000 km² box takes about 18 seconds. |
| 2026-11-17 | Simplified the dashboard to the base map, two reference layers (all water, rivers) and AI box detection; removed permanent/seasonal water layers; reference layers labelled as non-AI. |
| 2026-11-17 | Raised AI detection limits after the parallel-download speed-up: boxes up to 20,000 km² (previously 5,000 km²). Full 10 m detail now applies up to 400 km² (previously 200 km²); larger areas run at a coarser resolution, up to 60 m (previously 50 m), reported in the chat. A large scan takes about 5 seconds on a T4 GPU. |
| 2026-11-23 | **Progress 3:** feedback: run as a web app outside Colab, add place labels, lake/river/pond classification and search. |
| 2026-11-23 | Dashboard: added Scan view (AI on the visible map area), grouped toolbar, and placeholder Only lakes / rivers / ponds buttons. Auto AI not yet working; Scan view covers it. |
| 2026-11-25 | AI prediction uses overlapping, blended tiles and NDWI gap filling; island-filled lakes no longer classed as rivers; ponds in magenta; Auto AI scans on pan/zoom end. |
| 2026-11-30 | Classification rebuilt around local water width (rivers, widenings, major rivers, bays, broken rivers) and HydroLAKES lake hint. |
| 2026-12-01 | Added chat search (places, water types, area parts) using OpenStreetMap Nominatim; water now drawn as smooth, semi-transparent shapes with outlines. |
| 2026-12-06 | Built the local web app (`app.py`, Streamlit) on the same modules as the notebook: results kept on the map, scans stopped by moving the map, progress bar, size-coloured drawn boxes, and search scans that match the screen. `water_ai.py` now runs without overlapping tiles on computers without a GPU. |
| 2026-12-08 | Web app and notebook: searching a province or territory shows the Rivers or All water reference layer for that province only, with its outline (requested at the final review). |
| 2026-12-08 | Added the user manual (docs/user_manual.pdf) and case studies of 12 places across Canada (results/webapp/case_studies.pdf). |

## Results

The case studies in [results/webapp/case_studies.pdf](results/webapp/case_studies.pdf) test the web app on 12 places across Canada (Canadian Shield, prairie, mountains, subarctic, Arctic, Atlantic coast and major river cities), nine of which were never used in training, validation or testing. Detection worked in every landscape; the weak cases are a cloud gap in the imagery (Gander), sea water labelled river (Halifax, Iqaluit) and the St. Lawrence labelled lake (Montreal). All screenshots are in [results/webapp](results/webapp). The Alberta and Manitoba screenshots show province searches, which display the reference layers (not AI output) for that province.

## Maintenance and future improvements

Possible improvements:
- Cloud masking (e.g. per-pixel cloud probability) so foggy or cloudy areas such as Gander are not left with gaps; this needs retraining on the new composites.
- A sea mask (coastline dataset) before classification, so harbours and bays are not labelled river.
- A trained classifier for lakes, rivers and ponds instead of shape rules, using labelled examples from the National Hydro Network.
- Validation against NRCan's National Hydro Network to measure classification accuracy.
- Flow direction from elevation data to separate rivers from narrow lakes.
- Hosting the web app so it runs without a local install.

## Licence and disclaimer

The code in this folder was written for OSS4008A coursework. Each dataset and map service keeps its own licence and terms, listed under Data sources; attribution is shown in the app. Results are produced by an AI model and rule-based classification and may contain errors (see Known limitations): they are for learning and exploration, not for navigation, safety or official decisions.

## References

- McFeeters, S. K. (1996). The use of the Normalized Difference Water Index (NDWI) in the delineation of open water features. *International Journal of Remote Sensing*, 17(7), 1425–1432.
- Biggs, J., et al. (2005). 15 years of pond assessment in Britain. *Aquatic Conservation: Marine and Freshwater Ecosystems*, 15(6), 693–714.
- Messager, M. L., Lehner, B., Grill, G., Nedeva, I., & Schmitt, O. (2016). Estimating the volume and age of water stored in global lakes using a geo-statistical approach. *Nature Communications*, 7, 13603.
