# Canadian Pipeline Network — Interactive Map with Local AI Chat

A Google Colab–based geospatial application that combines Canadian pipeline datasets into a standardized dataset, assigns province or territory information where coordinates are available, clips pipeline geometries to Canada, and serves an interactive **Mapbox GL JS** web map. A chat sidebar uses a locally running **Qwen2.5 Instruct** model to interpret natural-language requests and apply filters or request summaries of the mapped pipeline data.

The application is designed to run from the submitted Jupyter notebook in Google Colab. The Python notebook performs data ingestion, cleaning, geospatial processing, model inference, and local web serving; the browser interface displays the map and chat.

---

## Features

### 1. Automated data ingestion and standardization

- Retrieves supported data files from the public GitHub folder:
  `students/supparna_saravanan/data` in
  [`AdityaR28/OSS4008A---Introduction-to-Remote-Sensing-and-Applications`](https://github.com/AdityaR28/OSS4008A---Introduction-to-Remote-Sensing-and-Applications).
- Supports CSV, TXT, XLSX, XLS, GeoJSON, and JSON files.
- Uses retry handling for temporary GitHub and network errors.
- Caches downloaded source files and reuses them on later runs unless a refresh is requested.
- Normalizes source column names to lowercase `snake_case` and maps source-specific names to a common schema through `ALIASES` and `STANDARD_COLUMNS`.
- Parses geometry from WKT or GeoJSON-compatible values and extracts representative latitude and longitude coordinates where possible.
- Preserves original non-geometry source attributes in the `source_fields` JSON field.
- Uses available source identifiers to remove duplicate records.
- Standardizes pipeline length values by comparing reported lengths with geodesic geometry lengths measured on the WGS84 ellipsoid. It handles likely kilometre, metre, mile, and foot units and records the selected length source.

### 2. Province and territory assignment

- Uses Statistics Canada province and territory boundary data.
- Performs a spatial join to assign a province or territory to records with representative coordinates.
- Uses a nearest-province fallback for points that do not fall within a boundary polygon, subject to the distance limit defined in the notebook.
- Adds province information to the cleaned dataset before map generation.

### 3. Canada boundary clipping and map preparation

- Retrieves Canada’s country boundary from the Natural Earth 1:10m country dataset.
- Clips pipeline line geometries to the Canadian boundary, using a small tolerance to reduce unintended trimming near coastlines and borders.
- Keeps line geometries and drops empty, invalid, or non-line geometry results.
- Builds a GeoJSON `FeatureCollection` containing the attributes used by the map pop-ups and filter logic.
- Creates an outside-Canada mask so areas outside Canada are visually greyed out.
- Caches the Canada boundary and processed map features to avoid repeating expensive spatial operations when the source dataset and clipping settings have not changed.

### 4. Interactive Mapbox web interface

- Displays the prepared pipeline features on a Mapbox GL JS map.
- Starts with a Canada-focused map view and constrains map panning to the configured Canada bounds.
- Displays pipeline lines with zoom-dependent styling.
- Opens feature pop-ups when a pipeline line is clicked. Available attributes include pipeline name, company, province, commodity, length, capacity, status, and location details.
- Includes a map legend for the pipeline network and outside-Canada mask.
- Provides quick region controls for All Regions, Alberta, British Columbia, New Brunswick, Ontario, Quebec, Saskatchewan, and Northwest Territories.
- Includes a collapsible chat sidebar, suggested prompts, a filter status bar, and a **Show all** reset control.

### 5. Local AI chat and data analysis

- Loads `Qwen/Qwen2.5-3B-Instruct` in `float16` when a GPU is available.
- Falls back to `Qwen/Qwen2.5-1.5B-Instruct` in `float32` when running on CPU.
- Runs model inference locally in the Colab runtime; the notebook does not require a hosted external LLM API for chat inference.
- Uses deterministic greedy decoding (`do_sample=False`) and prompts the model to continue a JSON response.
- Translates natural-language requests into structured actions such as filtering, resetting, analysis, or a conversational response.
- Uses a browser-side rule parser for common/simple requests before sending more complex requests to the local model.
- Uses Python and `pandas` for deterministic data summaries rather than asking the language model to calculate the statistics.

The analysis functionality in the notebook includes:
- Dataset overview summaries.
- Longest and shortest pipeline/segment queries.
- Grouped summaries by province, commodity, company, or status.
- Counts and total pipeline length for supported groupings.

The filters and analyses operate on the dataset/features available to the application. The map can only draw records that have usable line geometry and survive the Canada clipping process.

---

## Project structure

The project is provided as a Google Colab notebook. Its main sections are:

| Notebook section | Purpose |
|---|---|
| **1. Setup** | Installs dependencies, imports libraries, configures cache folders, retrieves source datasets from GitHub, and loads access tokens. |
| **2. Data cleaning** | Defines the standard schema and aliases, reads source formats, parses geometries, preserves source attributes, standardizes lengths, removes duplicates, and defines province assignment. |
| **3. Map builder** | Loads the Canada boundary, clips geometries, converts records to GeoJSON, creates the outside-Canada mask, and generates the HTML/JavaScript map page. |
| **4. Local AI model** | Loads the appropriate Qwen2.5 Instruct model and defines the local chat-generation function. |
| **5. Run** | Loads the cleaned dataset from cache or rebuilds it, then generates and serves the interactive map. |

### Important functions and components

| Function / component | Purpose |
|---|---|
| `fetch_from_github()` | Retrieves supported source files from the configured public GitHub folder. |
| `read_file()` and file-reading helpers | Read the supported tabular and geospatial formats. |
| `normalize_column()` and `ALIASES` | Normalize and map source fields to the common schema. |
| Geometry helpers | Parse WKT/GeoJSON geometries, validate them, and derive representative coordinates. |
| Length helpers | Compare reported lengths with WGS84 geodesic measurements and standardize to kilometres. |
| `clean_pipeline_dataset()` | Combines, standardizes, and deduplicates the source datasets. |
| `add_provinces()` | Assigns province or territory information using boundary data. |
| `get_canada_boundary()` | Loads or retrieves the Natural Earth Canada boundary. |
| `build_canada_clipper()` | Keeps pipeline line geometry within the Canada clipping area. |
| `dataframe_to_geojson()` | Converts usable pipeline geometries and selected attributes into GeoJSON. |
| `generate_pipeline_map()` | Builds the complete HTML map page and reuses cached map features where possible. |
| `run_chat()` | Runs local Qwen model inference and returns the generated structured response. |
| `analyze_pipeline_data()` | Performs supported deterministic `pandas` summaries. |

---

## Requirements

### Runtime

- Google Colab.
- A **T4 GPU** runtime is recommended for faster model inference.
- CPU execution is supported through the smaller Qwen model, but responses may be slower.
- Google Drive access is used by default for persistent caching.

### Python packages

The notebook installs the main dependencies in its setup cell:

- `geopandas`
- `shapely`
- `pandas`
- `numpy`
- `requests`
- `openpyxl`
- `transformers`
- `accelerate`
- `pyarrow`
- `torch` (available in the standard Colab runtime)

The notebook also uses Python standard-library modules and Google Colab modules.

### Required and optional secrets

Add secrets in the Google Colab **Secrets** panel and enable notebook access for each secret.

| Secret / variable | Required? | Purpose |
|---|---:|---|
| `MAPBOX_ACCESS_TOKEN` | Yes | Public Mapbox access token used by the generated web map. The notebook also accepts `MAPBOX_TOKEN`. |
| `HF_TOKEN` | No | Optional Hugging Face authentication token that can help with model downloads and rate limits. |

Use a **public Mapbox token** beginning with `pk.`. The token is inserted into the generated map page and should be configured with appropriate public-token restrictions in your Mapbox account.

---

## Data sources and outputs

### Pipeline source data

The notebook reads supported files from:

`AdityaR28/OSS4008A---Introduction-to-Remote-Sensing-and-Applications` → `students/supparna_saravanan/data` → `main`

The sample execution included these five cached datasets:

- `Pipeline_AB`
- `Pipeline_Canada`
- `Pipeline_Canada2`
- `Pipeline_NB`
- `Pipeline_Segments_BC`

The notebook automatically detects supported files in the configured GitHub folder; the list above describes the files present in the recorded sample run and may change if the repository contents change.

### Geographic boundary data

- **Canada country boundary:** Natural Earth 1:10m Admin 0 countries GeoJSON.
- **Province and territory boundaries:** Statistics Canada boundary data, as referenced and loaded by the notebook's province-assignment functions.

### Generated data and cache

The notebook writes the cleaned dataset to:

- `/content/data/Canadian_Pipelines_Clean.csv`

When the province-enriched dataset is rebuilt, the notebook also exports:

- `Canadian_Pipelines_With_Province.csv` in the data output folder.

The processed dataset is cached in Google Drive by default under:

- `MyDrive/pipeline_map_cache`

The cache can include downloaded source files, the cleaned dataset (Parquet or Pickle), cache metadata, the Canada boundary, clipped map features, and Hugging Face model files when model caching is enabled.

---

## Configuration and caching

The cache settings are defined in notebook section **1.2b**:

| Setting | Default | Description |
|---|---:|---|
| `USE_DRIVE_CACHE` | `True` | Stores cache files in Google Drive so they can be reused after a Colab runtime reset. |
| `CACHE_MODEL_ON_DRIVE` | `True` | Sets the Hugging Face model cache under the Google Drive cache folder when Drive caching is active. |
| `FORCE_REBUILD` | `False` | Ignores processed-data and map-feature caches and rebuilds them. |
| `REDOWNLOAD_SOURCES` | `False` | Removes cached source files and downloads the GitHub data again. |
| `CACHE_VERSION` | `"v3"` | Included in the processed-data fingerprint; change it when making changes that should invalidate the processed-data cache. |

The processed-data cache is checked against a fingerprint of the source files and cache version. The map-feature cache is also checked against the dataset fingerprint and clipping tolerance.

Set `USE_DRIVE_CACHE = False` if you do not want to mount Google Drive. In that case, cached files are stored temporarily in the Colab environment and are lost when the runtime resets.

---

## How to run

1. Open the project notebook in **Google Colab**.
2. Select **Runtime → Change runtime type → T4 GPU** (recommended). CPU is supported but slower.
3. Open the Colab **Secrets** panel.
4. Add `MAPBOX_ACCESS_TOKEN`, enable notebook access, and optionally add `HF_TOKEN`.
5. Run the notebook cells from top to bottom. The setup section installs dependencies, mounts/configures Google Drive caching, and loads the supported source datasets from GitHub.
6. Allow the notebook to prepare the cleaned pipeline dataset. On a first run, this can take time because it may need to download source files, clean the data, assign provinces, and build caches.
7. Allow the Qwen model to load. The first model load downloads the selected model weights; later runs can reuse the Hugging Face cache.
8. Run **5.1 Load the dataset (cached)**. This loads the valid processed cache when possible; otherwise it cleans the source data, assigns provinces, exports the CSV, and saves the processed cache.
9. Run **5.2 Launch the map**. The notebook generates the map page and starts the local web server on port `8765`.
10. Click the Colab link produced by `output.serve_kernel_port_as_window(8765)` to open the map in a new browser tab.
11. Keep the Colab runtime running while using the map and chat.

---

## Using the web application

### Explore the map

- Pan and zoom around Canada.
- Use the region buttons to focus on a listed province or territory.
- Click a pipeline line to open its available attributes.
- Use the sidebar toggle to hide or reopen the chat panel.

### Ask the chat assistant

Enter a natural-language request in the chat panel and select **Send**. Example prompts include:

- `Show pipelines in Alberta`
- `Show oil pipelines in Alberta`
- `Show natural gas pipelines in British Columbia`
- `Show the 5 longest pipelines`
- `Show the shortest pipeline`
- `Show all`

The exact results depend on the fields and usable geometries present in the prepared dataset. The chat assistant converts a request into a structured action; filtering and numerical summaries are applied by the application code.

### Reset the map

- Select **Show all** in the filter status bar, or
- Enter `Show all` in the chat to clear the active filter.

---

## Server endpoints

The notebook runs a Python `ThreadingHTTPServer` on port `8765` inside the Colab runtime.

| Method | Endpoint | Purpose |
|---|---|---|
| `GET` | `/` | Serves the generated interactive map page. |
| `GET` | `/index.html` | Serves the generated interactive map page. |
| `POST` | `/chat` | Receives chat messages, runs the local Qwen model, and returns its response in the JSON format expected by the browser client. |

The server is local to the active Colab session and is exposed through the Colab port-window link. It is not a permanently hosted public web service. Re-running section 5.2 updates the served page if the server is already running.

---

## Sample run notes and data coverage

In the saved execution output of the submitted notebook:

- The processed dataset contained **330,010 records and 28 columns**.
- The map generator reported **39 pipeline features for Canada**.
- The notebook loaded cached source data and cached map features during that recorded session.

These figures describe that particular saved notebook run, not guaranteed totals for every future run. The number of map features is not expected to equal the number of cleaned table rows: only records with usable line geometries that survive the Canada clipping process can be drawn on the map.

**Data-coverage note:** the sample run's 39 mapped features are substantially fewer than the 330,010 cleaned records. Before treating the map as a complete national pipeline inventory, inspect geometry availability, parsing success, coordinate reference systems, and clipping outcomes for each source dataset. The map represents the spatially usable subset, not necessarily every record in the cleaned table.

---

## Troubleshooting

| Issue | What to check |
|---|---|
| GitHub source files cannot be found or downloaded | Check that the repository and `students/supparna_saravanan/data` folder are public and that supported files are present. Check the GitHub API response and retry after temporary rate limits. |
| New source files are not being downloaded | Set `REDOWNLOAD_SOURCES = True` in section 1.2b and rerun the source-loading cell. |
| Mapbox map is blank or reports an access-token error | Check that `MAPBOX_ACCESS_TOKEN` is present in Colab Secrets, notebook access is enabled, and the token is a valid public `pk.` token. |
| Hugging Face model download is slow or rate-limited | Add `HF_TOKEN` in Colab Secrets. The token is optional. |
| Chat responses are slow | Use a T4 GPU runtime, restart the runtime if needed, and run the notebook cells again. On CPU the notebook uses the smaller 1.5B model. |
| Chat does not understand a request | Try a shorter, more specific prompt using a field available in the dataset, such as province, commodity, company, status, or length. |
| Map contains fewer lines than expected | Check the number of records with valid geometry, geometry parsing results, source coordinate systems, and the Canada clipping counts. Records without usable line geometry cannot appear as pipeline lines. |
| Map or chat stops responding | The Colab runtime may have disconnected. Reconnect and rerun the notebook through sections 4 and 5, as needed. |
| Processed data appears outdated after code changes | Set `FORCE_REBUILD = True` or increment `CACHE_VERSION` in section 1.2b, then rerun the data-loading and map-launch sections. |
| Want to avoid Google Drive | Set `USE_DRIVE_CACHE = False`. Cache files will then be temporary and will not survive a runtime reset. |
| Need to refresh the map after changing data | Refresh the source files if necessary, rebuild the processed dataset, and rerun section 5.2. |

---

## Limitations

- The map can only display records with valid, usable line geometry that intersects the Canada clipping area.
- Province assignment requires representative coordinates; records without usable coordinates may remain unassigned.
- The app depends on a live Google Colab runtime and a valid Mapbox public token.
- Model output is generated locally and is constrained to structured responses, but natural-language interpretation can still be imperfect. Rephrase unclear requests and verify important results against the underlying data.
- The notebook's saved sample output reports 39 map features from a cleaned table of 330,010 rows. This coverage gap should be investigated and documented before the map is described as comprehensive.

---

## Future improvements

- Improve geometry coverage and report valid-geometry and mapped-record percentages by source dataset.
- Add a data-quality summary showing total records, records with valid geometries, mapped features, missing coordinates, and province assignment coverage.
- Expand and test filters for additional reliable fields.
- Add automated tests for schema mapping, geometry parsing, clipping, filters, and AI-generated JSON.
- Add export options for filtered features and analysis summaries.
- Deploy the web application to a persistent hosting environment if it is intended for use beyond the Colab session.
- Maintain a versioned record of source dataset dates, attribution, and licences.

---

## Acknowledgements and references

- **Pipeline source repository:** [AdityaR28 — OSS4008A Introduction to Remote Sensing and Applications](https://github.com/AdityaR28/OSS4008A---Introduction-to-Remote-Sensing-and-Applications), `students/supparna_saravanan/data`.
- **Canada country boundary:** [Natural Earth — 1:10m Admin 0 Countries](https://www.naturalearthdata.com/downloads/10m-cultural-vectors/10m-admin-0-countries/).
- **Province and territory boundaries:** Statistics Canada boundary data, as used by the notebook's province-assignment step.
- **Map library:** [Mapbox GL JS](https://docs.mapbox.com/mapbox-gl-js/).
- **Language model:** [Qwen2.5 Instruct models](https://huggingface.co/Qwen).
- **Development environment:** [Google Colab](https://colab.research.google.com/).

Dataset-specific publication details, dates, and licence statements should be added once the precise source records and terms are confirmed.
