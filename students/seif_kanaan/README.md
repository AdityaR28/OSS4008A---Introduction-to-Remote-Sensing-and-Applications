# Canada Explorer — Canadian Disasters Monitor

**Author:** Seif Kanaan  
**Course:** OSS4008A — Introduction to Remote Sensing and Applications  
**Live Web Application:** [https://remote-sensing-website.onrender.com/](https://www.google.com/search?q=https%3A%2F%2Fremote-sensing-website.onrender.com%2F)

Canada Explorer is a Python-powered remote-sensing web application for comparing dated satellite observations across Canada and investigating historical natural disasters. It pairs national daily/monthly NASA GIBS observations with on-demand high-resolution Copernicus Sentinel-2, USGS Landsat, and Copernicus Sentinel-1 SAR processing, four reproducible Google Earth Engine / Folium case studies, and a vision-enabled Gemini Explorer assistant.

---

## Key Features

### 1. National & Event-Scale Satellite Imagery (13 Layers)
All 13 layers are accessible in one click from the left **Map controls** sidebar (with hazard-specific **Recommended** badges) as well as the floating map layer menu:

| Category | Layer | Sensor / Source | Resolution & Cadence |
| :--- | :--- | :--- | :--- |
| **General View** | True Colour – Sharpest View | VIIRS NOAA-20 (NASA GIBS) | 500 m · Daily |
| **General View** | True Colour – Morning Pass | MODIS Terra (NASA GIBS) | 250 m · Daily |
| **General View** | True Colour – Afternoon Pass | MODIS Aqua (NASA GIBS) | 250 m · Daily |
| **Wildfire** | Fire & Flood Detection (False Colour 7-2-1) | MODIS Terra (NASA GIBS) | 250 m · Daily |
| **Wildfire** | Active Fire Hotspots (Thermal Anomalies) | VIIRS NOAA-20 (NASA FIRMS/GIBS) | 375 m · Daily |
| **Wildfire** | Burn Severity (NBR / dNBR) | Sentinel-2 / Landsat (STAC COG) | 20–30 m · Event scene |
| **Flood & Water** | Water Index (NDWI) | Sentinel-2 / Landsat (STAC COG) | 10–30 m · Event scene |
| **Flood & Water** | Cloud-Penetrating Radar (SAR VV/VH) | Sentinel-1 RTC (Planetary Computer) | 10 m grid · Event scene |
| **Flood & Water** | Snow & Ice Cover (NDSI) | MODIS Terra (NASA GIBS) | 500 m · Daily |
| **Radar Change** | VH Backscatter Difference (Comparison − Baseline) | Sentinel-1 RTC (Planetary Computer) | 10 m grid · ±7 dB scale |
| **Radar Change** | Pre-event VV Repeat Difference (Baseline Check) | Sentinel-1 RTC (Planetary Computer) | 10 m grid · ±7 dB scale |
| **Vegetation & Recovery** | Vegetation & Burn Recovery (Monthly NDVI) | MODIS Terra (NASA GIBS) | 1 km · Monthly |
| **High-Res Event View** | High-Res Optical True Colour | Sentinel-2 Level-2A (Earth Search) | 10 m · Event scene |

### 2. Historical Canadian Disaster Catalog & Four Flagship Case Studies
- **466+ geolocated Canadian records** from Public Safety Canada's *Canadian Disaster Database (2022 extract)* plus curated recent events (2023–2025), organized under **Wildfire**, **Flood**, **Earthquake**, and **Tornado** with instant place/year filtering.
- **Four interactive Google Earth Engine & Folium case studies** (28 saved satellite display layers compressed to WebP with preserved transparency and exact geospatial alignment, reducing map imagery size by 81.7%):
  1. **McDougall Creek Wildfire (2023)** — West Kelowna, BC (*Sentinel-2 RGB, NBR, dNBR*)
  2. **Lower Fraser Flood (2021)** — Sumas Prairie / Abbotsford, BC (*Sentinel-1B VV SAR backscatter & candidate inundation*)
  3. **Hubbard Glacier Earthquake (2025)** — Mount King George, YT (*Sentinel-1A VV/VH radar surface-change & pre-event repeat*)
  4. **Law Lake Tornado (2025)** — Northwestern Ontario (*Sentinel-2 dual-index canopy spectral change*)

### 3. Interactive Comparison & Analysis Workspace
- **Synchronized Comparison Modes:** **Swipe** (with live `Before` / `After` acquisition date badges anchored to the divider), **Side by side**, and **Single** view (toggleable between Period A and Period B).
- **Automatic Clear-Sky Screening:** `observation_quality.py` and `scene_rasters.py` evaluate local cloud coverage and quality masks (SCL / QA_PIXEL) to select clear observations on opposite sides of an event date.
- **Timeline Scrubber:** Dockable bottom progression slider with Play/Pause and date-step controls synced to Period A/B.
- **Overlay Opacity Slider (`0%–100%`):** Fade spectral indices or radar change layers over reference cartography and place labels.
- **Study Area Metrics & Click-to-Ask Inspector:** Automatically calculates study box dimensions (`km × km` and `km²`); clicking any point on the map displays coordinates and a 1-click **Ask AI about this spot** action.
- **Export & Sharing:** Download a labeled **Before/After Snapshot (PNG)**, copy a **Shareable Comparison Link**, or export a structured **JSON Comparison Record** with acquisition dates, bounds, and citations.
- **Bilingual Interface (`EN | FR`):** Full English/French UI translation persisted in `localStorage`, responsive `<1100px` drawer auto-collapse, and `prefers-reduced-motion` support.

### 4. Vision-Enabled Explorer Assistant
- Powered by **Gemini 4 Hydrogen** (`gemini-4-hydrogen`, with automatic fallback to `gemini-2.5-flash` and an offline Project Guide).
- Automatically captures the visible map viewport on every question to explain **physical terrain changes between Period A and Period B** (e.g., burn-scar expansion, floodplain inundation, radar surface roughening) grounded in the active spectral product and event record.

---

## Repository Structure

```text
seif_kanaan/
├── app.py                        # Python HTTP server, API routes (/api/scenes, /api/imagery-dates, /chat)
├── explorer_ui.py                # Python-rendered workspace, top hazard nav, event catalog & chat UI
├── explorer_browser.py           # Brython browser bridge for map capture & workspace sync
├── scene_rasters.py              # Windowed Sentinel-2, Landsat & Sentinel-1 (SAR/VH/VV diff) COG processor
├── scene_service.py              # Bounded background thread pool & scene job cache
├── observation_quality.py        # Automated clear-sky date selection & cloud screening
├── imagery_catalog.py            # Imagery product definitions, archive start dates & interpretation guides
├── event_comparison.py           # Natural-language comparison planner & date/location validation
├── disaster_search.py            # Catalog search, Wikidata & Gemini Search grounding for unlisted events
├── assistant_knowledge.py        # Grounded project documentation & hazard layer reference notes
├── view_assistant.py             # Vision-enabled map capture validation & terrain-change analysis
├── disaster_catalog.json         # Geolocated Canadian Disaster Database records
├── cloud_palette.json            # NASA GIBS cloud-screening palette lookup
├── Canada_Explorer_Colab.ipynb   # One-click Google Colab launcher for the web app
├── code/                         # Reproducible Google Earth Engine & Folium case-study notebook
├── data/                         # Source metadata and reference documentation
├── results/                      # Exported analytical outputs and summaries
└── site/                         # Frontend assets (Leaflet, app.js, app.css, WebP case-study maps, vendor/)
```

---

## Running the Application

### Option 1: Live Web Deployment (Render)
Open [https://remote-sensing-website.onrender.com/](https://www.google.com/search?q=https%3A%2F%2Fremote-sensing-website.onrender.com%2F) directly in your browser. *(Free-tier instances spin down after ~15 minutes of inactivity and take ~30–50 seconds to wake on the first visit.)*

### Option 2: Run in Google Colab
1. Open `Canada_Explorer_Colab.ipynb` in [Google Colab](https://www.google.com/search?q=https%3A%2F%2Fcolab.research.google.com%2F).
2. *(Optional)* Add your Gemini API key in Colab's **Secrets** panel as `GEMINI_API_KEY` and enable **Notebook access**. Without a key, the built-in Project Guide still handles map comparisons and documentation queries.
3. Run all cells (`Runtime > Run all`) to install dependencies (`Pillow`, `numpy`, `rasterio`) and launch the interactive preview.
4. To reproduce the four saved Earth Engine case-study maps, open `code/Canadian_Disasters_Monitor_Reproducible.ipynb` in Google Colab.

### Option 3: Run Locally (Python 3.10+)
```bash
python -m pip install Pillow numpy rasterio
# Optional: enable Gemini vision & search grounding
export GEMINI_API_KEY="your-api-key"
python app.py --host 127.0.0.1 --port 8000
```
Then open `http://127.0.0.1:8000/` in your browser.

---

## Data Sources & Attribution
- **NASA Earthdata GIBS & FIRMS:** MODIS Terra/Aqua, VIIRS NOAA-20 Corrected Reflectance, NDSI, NDVI, and 375 m Thermal Anomalies ([NASA GIBS API Docs](https://www.google.com/search?q=https%3A%2F%2Fnasa-gibs.github.io%2Fgibs-api-docs%2F)).
- **Copernicus Sentinel-2 L2A:** Via [Element 84 Earth Search STAC](https://www.google.com/search?q=https%3A%2F%2Fearth-search.aws.element84.com%2Fv1).
- **Copernicus Sentinel-1 RTC & USGS Landsat Collection 2 L2:** Via [Microsoft Planetary Computer](https://www.google.com/search?q=https%3A%2F%2Fplanetarycomputer.microsoft.com%2Fcatalog).
- **Historical Disaster Records:** Public Safety Canada — *Canadian Disaster Database (2022 English extract)*, licensed under the [Open Government Licence – Canada](https://www.google.com/search?q=https%3A%2F%2Fopen.canada.ca%2Fen%2Fopen-government-licence-canada).
- **Reference Cartography & Mapping:** [Natural Earth](https://www.google.com/search?q=https%3A%2F%2Fwww.naturalearthdata.com%2Fabout%2Fterms-of-use%2F) land/lake outlines and boundaries; reference labels by Esri, HERE, Garmin, and USGS; interactive maps built with Leaflet and Folium.

## Scientific & Interpretation Limitations
- **Educational & exploratory prototype:** Not an emergency warning system or independently validated damage assessment.
- **Optical visibility:** Clouds, smoke, haze, snow, and terrain shadows can obscure surface features; masked/transparent pixels represent unknown data, not unchanged ground.
- **Radar backscatter:** Smooth open water, wet bare soil, radar shadow, and viewing geometry differences can produce similar dark returns in C-band Sentinel-1 SAR imagery.
- **Bounded event processing:** On-demand high-resolution event scenes (`Sentinel-2`, `NBR/dNBR`, `NDWI`, `SAR`, `VH/VV difference`) are capped at `75 km × 75 km` to keep server memory and response times bounded.
