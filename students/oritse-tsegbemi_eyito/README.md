# Ships and Ports in Canada

Oritse-Tsegbemi Eyito · OSS4008A

[Open the dashboard](https://canada-ships-ports.streamlit.app/) · [Open the project notebook](https://colab.research.google.com/github/AdityaR28/OSS4008A---Introduction-to-Remote-Sensing-and-Applications/blob/main/students/oritse-tsegbemi_eyito/code/project.ipynb)

The tool detects ship candidates in one dated Sentinel-2 observation and displays them with published Canadian facility references. Facility markers are references, rather than model-detected port boundaries. Predictions remain experimental.

## Run

Python 3.12 is tested locally. Use the notebook for a fresh Colab environment. The public dashboard works without running a notebook.

```sh
python -m pip install -r code/requirements.txt
streamlit run code/app.py
```

For tests, notebooks, training and report generation, install the optional dependencies:

```sh
python -m pip install -r code/requirements-dev.txt
python code/workflow.py check
python code/workflow.py assess
ruff check code tests
```

`assess` checks the saved exports, restores the verified checkpoint, reproduces the exploratory pilot and rebuilds the report, poster and maintenance map. It uses local evidence and requires no imagery/chat credentials. It does not rerun the original source test benchmark.

The single [project notebook](code/project.ipynb) calls these same Python modules. Its default action is `assess`. Optional actions are `map` and `review`; neither automatically authenticates or marks annotations as checked. Training is an explicit command and requires a separate output folder:

```sh
python code/workflow.py train --output /path/to/new-training-run --epochs 20
```

## Change locations in data

Edit [project_config.json](data/project_config.json) to add an area, choose the default saved example, or maintain the frozen pilot/review plan. Both interfaces read the same presets and validators. A new harbour does not need a Python file or a notebook. Saved examples also need the matching PNG, CSV, GeoJSON and JSON exports under `results/`.

Both dates on the web slider are included; the backend API uses an exclusive end date. Each request selects one usable observation. It does not track vessels through time.

## Structure

| Location | Responsibility |
|---|---|
| `code/app.py` | Public Streamlit UI and session state |
| `code/public_backend.py` | Saved results, session exports, credential initialization and model cache |
| `code/detection.py` | Shared validated request and detection pipeline |
| `code/observation.py` | Scene quality checks, native RGB grid, tiled inference and geographic exports |
| `code/detector.py` | Model architecture, checkpoint loading and pixel inference |
| `code/training.py` | Source archive preparation, geographic splits, training and source evaluation |
| `code/geometry.py`, `code/file_utils.py` | Shared validation and file operations |
| `code/project_config.py`, `data/project_config.json` | Common presets, examples and research-case configuration |
| `code/colab_dashboard.py`, `code/dashboard_adapter.py` | Optional widget UI and stable class-host contract |
| `code/canadian_pilot.py`, `code/canadian_validation.py`, `code/independent_review.py`, `code/review_annotations.py` | Reusable scene freezing, annotation gates and review workflows |
| `code/delivery_assessment.py`, `code/delivery_documents.py`, `code/workflow.py` | Evidence assessment, PDF rendering and command entry point |
| `tests/` | Regression tests, separate from deployed application code |
| `docs/` | Manual, runbook, attribution, audit and historical progress |

The six older notebooks and their embedded code copies remain available in [Git history](https://github.com/AdityaR28/OSS4008A---Introduction-to-Remote-Sensing-and-Applications/tree/7876cda45c70f933d4c7e1e3c8639643eccc1eca/students/oritse-tsegbemi_eyito/code). They are replaced in the current tree by `project.ipynb`.

## Delivery

- [Report with screenshots, manual and case studies](results/delivery_report.pdf)
- [A3 landscape poster](results/delivery_poster.pdf)
- [Maintenance roadmap](results/maintenance_roadmap.pdf) and [editable source](docs/maintenance_roadmap.mmd)
- [User manual](docs/user_manual.md), [demo runbook](docs/demo_runbook.md) and [source licence notice](docs/license_notice.md)
- [Assessment evidence](results/delivery_assessment.json) and [test log](results/delivery_test_log.txt)
- [Class-host handoff](code/course_integration.json)
- [Refactor audit](docs/code_audit.md) and [historical weekly progress](docs/progress_history.md)

Print the poster, rehearse, and present on December 7, 2026, 1:30–3:30 PM. Class-host installation remains external until its maintainer provides the host/interface.

## Evidence and limits

The preserved source test benchmark is AP50 0.2434 on 399 images with 89 reference boxes. The exploratory English Bay pilot has six matches, four unmatched predictions and no missed visual labels at confidence 0.55 and IoU 0.50; independent review remains pending. Halifax and Vancouver saved examples have six and twenty predictions. Those counts do not measure Canadian accuracy. National accuracy has not been established.

The original checkpoint and frozen labels remain unchanged. The pipeline uses Sentinel-2 L1C RGB at 10 m with pixel-cloud screening. Published reference data comprises 1,395 Statistics Canada ODI records and one separately attributed Yukon dock. Coverage and source limitations remain in the metadata and report.

## Hosting and credentials

The deployment repository is [EyitoCODE/ships-ports-dashboard](https://github.com/EyitoCODE/ships-ports-dashboard), with entry point `code/app.py`. Mirror the reviewed runtime modules and `data/project_config.json` together. Notebook/training dependencies are optional and are absent from the public runtime requirements.

Set `OPENROUTER_API_KEY`, `EE_PROJECT`, and `EE_SERVICE_ACCOUNT_JSON` only in the host's private secret editor. Do not commit credentials. OpenRouter requests use `openrouter/free`; provider limits can interrupt chat. Earth Engine live analysis requires the existing host service-account permissions. Saved examples and exports remain available during provider interruptions. The free app may need waking after inactivity.

The instructor retains the final project-licence decision; third-party sources retain their own terms and attribution. See the licence notice before redistribution.

## Progress

- December 1: prepared delivery documents, added the inclusive date slider and passed 22 checks in fresh Colab.
- December 1: audited the current source, consolidated six notebooks into one launcher, centralized location data, separated training/UI dependencies, unified request validation and detection, and moved tests/docs into their own folders. See the audit and current test log for validation.
