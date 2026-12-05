# Current code layout — December 5, 2026

The final-delivery requirements were reviewed again at the student's request. The earlier split-module layout is superseded by a notebook-first, four-file `code/` directory.

- `project.ipynb` contains the readable, commented Python implementation in ordered sections.
- `ships_ports.py` is generated from the notebook's marked implementation cells. It is the same code used by Streamlit and command-line execution; a regression check detects drift.
- `app.py` remains the separate web UI. The notebook opens its public URL in a new tab; the old in-cell main dashboard and widget adapter are removed.
- `requirements.txt` combines the runtime, assessment, optional research and training dependencies.
- Tests and documents remain outside `code/`. Locations and evidence remain data, and the frozen model/labels are unchanged.

All 46 current regression checks passed. The notebook's 21 implementation, export, assessment and UI-link cells executed in order in a local IPython session; the checkout, dependency installation and Colab download cells are platform setup/export steps. The default assessment reproduced six pilot matches, four unmatched predictions and zero missed labels. The source benchmark was preserved, not rerun or reinterpreted as Canadian accuracy.

The new Canva poster was checked against the saved research evidence and inspected visually. Its A3 PDF is preserved in `docs/poster_canva.pdf`; assessment regenerates the report and maintenance map while retaining this reviewed poster.

The historical audit below describes the preceding revision and its original filenames.

---

# Code audit and refactor

Scope: the student's current coursework source and its public deployment mirror. Baseline coursework commit: `7876cda45c70f933d4c7e1e3c8639643eccc1eca`; deployment baseline: `96d87b4f33c5c6231b1d2ae081a292779eccb71d`. Other students' files and local lecture/lab material are outside this project.

## Findings and changes

| Finding | Effect | Resolution |
|---|---|---|
| Six notebooks retained inline Python copies and compressed update payloads | A fix to the modules could be overwritten by a later notebook cell; multiple entry points drifted | One thin `project.ipynb` checks out source and calls `workflow.py`; old versions remain in Git history |
| Presets, case-study evidence, pilot regions and split plans were repeated across modules | Adding a location required editing application code | One validated `data/project_config.json`; both interfaces, chat actions and review workflows read it |
| `ship_map.py` mixed scene retrieval and exports with notebook widgets | Public inference unnecessarily imported geemap, IPython and widget libraries | `observation.py` contains imagery processing; `colab_dashboard.py` contains the optional UI |
| `ship_backend.py` mixed training, file operations and prediction | Deployments imported training/data-loading dependencies | `detector.py`, `training.py` and `file_utils.py` have separate responsibilities |
| Web/host requests implemented separate coordinate checks and detection pipelines | Constraints and result metadata could diverge | Shared `geometry.py`, `DetectionRequest` and `run_detection`; web requests retain their own temporary export directories |
| Constructing the notebook UI wrote two Halifax-specific reference files | Opening an interface modified project data and duplicated the national layer | Removed the side effects and old terminal layer; the maintained national reference layer is reused |
| The deployment mirror retained an older test file | Published app and checked-in deployment tests did not represent the same revision | Mirror the reviewed runtime modules and current tests together |
| Model assessment and PDF layout occupied one large module | Document work was entangled with evaluation code | `delivery_documents.py` owns rendering; `delivery_assessment.py` owns evidence and checks |
| Tests and documentation were mixed into `code/` | Runtime, development and delivery responsibilities were difficult to distinguish | Dedicated `tests/` and `docs/`, plus server, Colab and development requirement groups |
| Malformed drawing/action payloads could raise inconsistent exceptions | Unexpected input could escape the user-readable error path | Drawing validation and map-action parsing reject malformed inputs |
| Runtime evidence labels always said Google Colab | A local assessment could be mislabelled | Record the actual platform in assessment/check evidence |
| Windows Git checkout could rewrite frozen JSON line endings | Byte-based label checks failed even when the parsed annotation looked identical | Preserve data/results bytes with scoped Git attributes; normalize source files separately |

## Validation

The regression suite covers the original saved scenes, real widget construction/callbacks, Streamlit startup/session isolation, acquisition-date slider requests, provider limits, annotation gates and export consistency. Added checks cover common area validation, invalid requests before credential/network work, data-only location additions, malformed drawings, matching web/host geometry and self-contained exports, and imports without notebook/training dependencies.

The checkpoint SHA-256 and frozen labels are preserved. The full assessment reruns the English Bay pilot and requires its original six matches, four unmatched predictions and zero missed labels. The historical source benchmark remains a preserved measurement, rather than a new test-set evaluation. Current results and test counts are recorded in `results/delivery_assessment.json` and `results/delivery_test_log.txt`.

All 29 regression checks passed on Windows/Python 3.12 with CPU PyTorch 2.9.1 and torchvision 0.24.1. Original and refactored tiled inference produced exactly identical arrays for all ten English Bay prediction boxes and scores in that same environment. The full assessment reproduced six matches, four unmatched predictions and zero missed labels. Static checks use the project-local Ruff configuration. The optional training pipeline is retained and import-checked; the refactor does not retrain or replace the delivery model. Source-data acquisition and externally credentialed services are separate from the synthetic regression suite.

## Remaining product/research limits

- Independent Canadian annotation review and broader regional evaluation remain future research. No national accuracy claim is introduced.
- The date interval selects one usable observation; this remains a detection tool rather than vessel tracking.
- The class host/interface is external. Its existing adapter contract is preserved.
- Printed delivery and the oral demonstration still require the student.

Historical progress and source references are preserved in `progress_history.md`. Adding another harbour requires configuration and data, not another Python file or notebook.

The single notebook also completed top-to-bottom in Colab (28 checks before the final additional-example UI check was added). The final 29-check suite passed locally; the added UI check confirms a third configured example is visible and selectable.

## Live-only result flow — December 5

Removed bundled-result loading from the notebook implementation and generated Python, the startup result, selection buttons, assistant tool and fallback messages. The initial result is null; metrics, map overlays and downloads appear only for completed live inference. Tests use synthetic live responses and check empty startup, rejected historical-result actions, per-visitor isolation, live date forwarding and failure without substitution. Case-study evidence remains available for report reproducibility, outside the application result flow.

## Image display correction — December 5

The map previously reprojected an annotated low-resolution PNG, enlarging its rasterized boxes and scores and duplicating the geographic vector boxes. It now uses a separate RGBA preview derived from source radiometry before the model's scene-wide uint8 clipping. Area percentiles (0.5/99.9) and a gentle asinh curve retain highlight variation; this is a visualization, not higher-resolution imagery or calibrated reflectance. Inference preprocessing and the checkpoint remain unchanged. Reprojection retains transparent invalid pixels and margins. Brightness, contrast and optional light sharpening change only the map; labels are separate optional HTML markers and boxes are vectors. Added checks cover source highlight detail, constant/masked inputs, transparency, immutable geometry, unchanged inference pixels and display controls without another inference request. No saved detections were reintroduced.

## Assistant command tools — December 5

The assistant now uses eight validated tools: facility filtering, area selection, analysis settings, live detection, image display, map layers, ranked summaries and export preparation. A message can contain up to eight ordered commands and one live analysis. All settings precede analysis; dependent summaries and exports follow it. Unknown commands, extra arguments, invalid coordinates, dates and out-of-range settings are rejected before execution. Host credentials stay in the existing private settings. Actual executor outcomes replace speculative model success messages, and failed analysis retains the previous result and stops dependent commands. Commands are consumed once before widgets render; manual controls show the resulting settings. Navigation/display changes alone do not rerun inference. The four-file code layout and live-only startup remain unchanged. Usage examples and context disclosure are in docs/user_manual.md.

Multi-step requests feed actual tool results back to the model so it can finish remaining steps. Execution is bounded to four planning rounds, eight commands and one live analysis per message. Repeated commands are skipped, and provider failure retains completed work. A combined request can require several free-model calls.

## Folder cleanup — December 5

Removed four unused early-prototype data/output files and consolidated thirteen older UI verification artifacts in docs/archive/verification_history.zip. Its manifest records original paths and SHA-256 hashes. Current case-study exports, frozen Canadian review inputs, the model checkpoint and reviewed poster remain intact. Historical progress links use their original revision; current instructions use code/project.ipynb and the eight assistant tools. The delivery ZIP is rebuilt from the tracked source inventory so obsolete files cannot survive a directory overlay.
