# Ships and Ports in Canada

**Oritse-Tsegbemi Eyito · OSS4008A · Final delivery: December 7, 2026**

[Open in Colab](https://colab.research.google.com/github/AdityaR28/OSS4008A---Introduction-to-Remote-Sensing-and-Applications/blob/main/students/oritse-tsegbemi_eyito/code/project.ipynb) · [Open web dashboard](https://canada-ships-ports.streamlit.app/)

The Python tool displays experimental ship predictions from one dated Sentinel-2 scene, alongside published Canadian facility references. Port markers are reference records, not detected port boundaries.

## Four files in code

| File | Purpose |
|---|---|
| `project.ipynb` | Main Colab notebook, containing the commented Python implementation in readable sections |
| `ships_ports.py` | Generated companion containing the same Python for deployment and command-line use |
| `app.py` | Streamlit web interface, which opens in its own browser tab |
| `requirements.txt` | One dependency list for the project |

The notebook is the source of truth. Edit its marked Python sections, then run its export cell to regenerate `ships_ports.py`. A regression check verifies that the two remain synchronized. The old separate modules and in-cell map are removed from the current source tree; earlier versions remain in Git history.

## Run the notebook

1. Open the Colab link above and choose a fresh CPU runtime.
2. Use **Runtime → Run all**. The notebook checks out the source, installs dependencies, defines the Python workflow, exports the companion, runs the assessment and downloads one complete delivery folder.
3. Click **Open Ships and Ports dashboard in a new tab**. The primary interface is not embedded inside Colab.

The default assessment requires no live imagery/chat credentials and does not retrain or change frozen labels. It verifies exports and model hashes, reproduces the existing exploratory pilot, and rebuilds the report and maintenance map. It retains the reviewed Canva poster export.

On a local Python installation:

```sh
python -m pip install -r code/requirements.txt
python code/ships_ports.py check
python code/ships_ports.py assess
streamlit run code/app.py
```

Training remains optional and requires a separate output folder so the preserved delivery model is not replaced:

```sh
python code/ships_ports.py train --output /path/to/new-training-run --epochs 20
```

Change locations, case-study evidence and frozen review plans in [project_config.json](data/project_config.json). A new harbour needs configuration/data, not another Python file. Both selected web-slider dates are included; the backend interval uses an exclusive end date and selects one usable observation rather than tracking vessels over time.

## Final delivery materials

- [Report: summary, screenshots, user manual and case studies](results/delivery_report.pdf)
- [Canva poster PDF, A3 landscape](results/delivery_poster.pdf); editable source is in the owner's Canva account (design `DAHc5HIVmvg`)
- [Maintenance map](results/maintenance_roadmap.pdf) and [editable source](docs/maintenance_roadmap.mmd)
- [User manual](docs/user_manual.md), [demo runbook](docs/demo_runbook.md), [licence notice](docs/license_notice.md)
- [Final delivery checklist](docs/final_delivery_checklist.md), [assessment](results/delivery_assessment.json), [test log](results/delivery_test_log.txt)
- [Class-host handoff](docs/course_integration.json), [code audit](docs/code_audit.md), [historical progress](docs/progress_history.md)

The Canva design is editable; its exported PDF is preserved in `docs/poster_canva.pdf` so notebook assessment runs do not replace it with the earlier generated layout. `docs/poster_canva.json` records the design ID and review details.

Print and bring the poster, rehearse, and present Monday December 7, 1:30–3:30 PM. Class-host installation remains external until its maintainer supplies the interface.

## Evidence and limits

The preserved source test benchmark is AP50 0.2434 on 399 images and 89 reference boxes. The exploratory English Bay pilot has six matches, four unmatched predictions and no missed visual labels at confidence 0.55 and IoU 0.50. Independent human review remains pending. Halifax and Vancouver have six and twenty model predictions; these are not independently verified vessel totals. No Canadian national accuracy claim is made.

The model and frozen inputs remain unchanged. The tool uses Sentinel-2 L1C RGB at 10 m, cloud screening, and 1,396 published facility references: 1,395 Statistics Canada ODI records and one separately attributed Yukon dock. Source coverage and attribution are retained in the report and metadata.

## Hosting

The deployment mirror is [EyitoCODE/ships-ports-dashboard](https://github.com/EyitoCODE/ships-ports-dashboard), entry point `code/app.py`. Publish the notebook, generated companion, app and configuration together after verification. The host keeps `OPENROUTER_API_KEY`, `EE_PROJECT`, and `EE_SERVICE_ACCOUNT_JSON` in private Streamlit settings; never put credentials in GitHub, notebook cells, URLs or chat. Chat uses `openrouter/free`; facility references and completed live-result exports remain available during provider interruptions. The free app may require waking after inactivity.

The instructor retains the final project-licence decision. Third-party data and software retain their own terms and attribution.

## Progress

- December 1: prepared delivery documents and date slider; completed the shared-workflow audit and regression checks.
- December 5: reread the final-delivery requirements; consolidated the implementation into the Colab notebook and generated companion, reduced `code/` to four files, removed the old in-cell dashboard, and created/reviewed the editable Canva research poster.

## Live-only application

The dashboard starts without detection results. Select an area and run live analysis to create predictions and downloads. There are no bundled detection buttons, automatic precomputed results or assistant actions for loading historical detections. Facility filtering works before the first analysis. If live retrieval fails, no substitute result is loaded. Historical case-study files support the report and reproducibility checks only.

## Clearer image display

Live runs generate a clean source-derived preview with a wider highlight stretch and a gentle tone curve. Geographic prediction boxes and optional confidence labels remain separate, sharp map layers. **Analyse → Image display** provides brightness, contrast and light sharpening without recomputing predictions. The detector still receives the original training-compatible RGB; native resolution remains 10 m. Downloads include both the annotated model-input PNG and the clean unannotated preview. Reprocess older browser results to obtain the new preview.

## Assistant command tools — December 5

The assistant now uses eight validated tools: facility filtering, area selection, analysis settings, live detection, image display, map layers, ranked summaries and export preparation. A message can contain up to eight ordered commands and one live analysis. All settings precede analysis; dependent summaries and exports follow it. Unknown commands, extra arguments, invalid coordinates, dates and out-of-range settings are rejected before execution. Host credentials stay in the existing private settings. Actual executor outcomes replace speculative model success messages, and failed analysis retains the previous result and stops dependent commands. Commands are consumed once before widgets render; manual controls show the resulting settings. Navigation/display changes alone do not rerun inference. The four-file code layout and live-only startup remain unchanged. Usage examples and context disclosure are in docs/user_manual.md.

Multi-step requests feed actual tool results back to the model so it can finish remaining steps. Execution is bounded to four planning rounds, eight commands and one live analysis per message. Repeated commands are skipped, and provider failure retains completed work. A combined request can require several free-model calls.

## Historical material

The active results folder contains the final documents, case-study evidence and current verification records. Thirteen earlier UI screenshots/check logs are consolidated in [verification_history.zip](docs/archive/verification_history.zip); its manifest preserves original paths and hashes. [Progress history](docs/progress_history.md) retains versioned links to earlier notebooks. Unused early-prototype area/image-selection files have been removed.
