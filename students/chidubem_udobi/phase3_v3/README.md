# TERRA / AI · Version 3

**Where Are Homes in Canada?** · Carleton University · OSS4008A · Oje Udobi

Residential + Wildland–Urban Interface Explorer

Navigate Canada, map candidate buildings from Ontario orthophotography, and explore Sentinel-2 vegetation and experimental building-to-vegetation proximity. The map starts at a national view. Live detection requires source coverage in the current Ontario imagery mosaic.

## Launch

**Colab:** [Open the Version 3 launcher](https://colab.research.google.com/github/AdityaR28/OSS4008A---Introduction-to-Remote-Sensing-and-Applications/blob/chidubem-scientific-validation/students/chidubem_udobi/phase3_v3/Launch_Terra_AI_V3.ipynb) and run top to bottom. Authentication is optional for map navigation, archived cases and live building detection. To enable live NDVI, set an Earth Engine project accessible to your Google account and enable the authentication cell.

**Colab with the delivery archive:** If the branch is unavailable, download `Launch_Terra_AI_V3.ipynb` and `TERRA_AI_V3.zip`. In Colab choose **File → Upload notebook**, open the launcher, then enable **USE_DELIVERY_ZIP** in the first code cell. Upload the ZIP when prompted.

**Local Python 3.11 or 3.12:** If using the delivery ZIP, extract it and enter `students/chidubem_udobi/phase3_v3` inside the extracted directory. Otherwise clone the branch as shown below.

```sh
git clone --branch chidubem-scientific-validation https://github.com/AdityaR28/OSS4008A---Introduction-to-Remote-Sensing-and-Applications.git
cd OSS4008A---Introduction-to-Remote-Sensing-and-Applications/students/chidubem_udobi/phase3_v3
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
waitress-serve --listen=127.0.0.1:3000 app:app
```

Open `http://127.0.0.1:3000/`. On Windows PowerShell activate with `.venv\Scripts\Activate.ps1`. For CPU-only Linux installations, install the [PyTorch CPU wheels](https://pytorch.org/get-started/locally/) before installing app requirements. First live inference downloads the weights. For local NDVI, authenticate with `earthengine authenticate` and set `EE_PROJECT` to a registered, authorized project before launch.

Start with **Homes AI → Study areas & processing → Archived Ottawa runs**. For live inference, use **Select Kanata pilot area** or draw a small rectangle. Capture the bounds, confidence and source whenever reporting a run.

## Project files

| File | Purpose |
| --- | --- |
| `app.py` | Flask routes, bounded run worker, downloads, search and rule-based assistant |
| `detector.py`, `geo.py` | Ontario imagery, YOLO prediction, projections and geometry |
| `vegetation.py` | Earth Engine NDVI, vegetation overlay and proximity |
| `templates/`, `static/` | Jinja template, CSS and Python browser controller using vendored Brython and Leaflet |
| `validation.py`, `cases.py` | LabelMe conversion, train/evaluate commands and live cases |
| [User manual](docs/USER_MANUAL.md) | Navigation, limits and troubleshooting |
| [Testing and validation](docs/VALIDATION.md) | Desktop/mobile checks, Canadian pilot results and annotation workflow |
| [Data and licensing](docs/DATA_AND_LICENSES.md) | Sources, attribution and reuse status |
| [Maintenance roadmap](docs/MAINTENANCE.md) | Progress checklist and shared-dashboard integration |
| [Academic report](docs/ACADEMIC_REPORT.md) | Draft research report |
| [Presentation and poster](docs/PRESENTATION_POSTER.md), [print-ready poster](docs/Poster_Terra_AI.pdf) | Slide copy, speaking points and a 36 × 24 inch PDF |
| [Canada screenshot](results/terra-ai-canada.png), [Kanata archive screenshot](results/terra-ai-kanata-archive.png) | Verified desktop views |

All project logic is Python. HTML and CSS define the layout. Vendored browser libraries run Python and provide the map. Launching requires no Node installation or JavaScript build. The Flask routes and processing modules allow later integration into a shared class shell.

## Checks and repeatable runs

```sh
python -m pip install -r requirements-dev.txt
python -m pytest -q
python cases.py work/live-pilot
```

Archived CSVs remain in the original student results directory. Detections propose building boxes with unverified residential use. WUI output is an experimental vegetation-proximity estimate. Live Earth Engine validation and independently verified Canadian annotations are pending. See the documentation for evidence, limits and release licensing considerations.

## Optional language model

The Colab launcher can use GPT-5 mini through a separately billed OpenAI API account. See [assistant setup and action controls](docs/USER_MANUAL.md#enable-the-language-model).

## December 9 scientific update

See the [scientific report](docs/SCIENTIFIC_REPORT.md) and [PDF copy](docs/SCIENTIFIC_REPORT.pdf), [experiment commands](research/README.md), [recorded results](results/dec09/README.md), [LabelMe and GPU training workflow](research/TRAINING.md), and [updated poster and presentation copy](docs/FINAL_PRESENTATION.md). The approved design and older results are preserved. Enable **Building mask outlines on next run** in the study-area panel for live segmentation outlines.
