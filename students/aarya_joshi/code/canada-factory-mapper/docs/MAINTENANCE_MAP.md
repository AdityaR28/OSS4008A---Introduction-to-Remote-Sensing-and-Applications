# Maintenance map and handoff

Final delivery, December 7, 2026. The project maintainer owns releases; the TA or
instructor reviews scientific scope and any future shared-dashboard integration.
No unattended updates or account access are configured by this document.

## Component map

```text
Official ECCC NPRI layer -> saved raw JSON + timestamp/hash
  -> config.json + factory_mapper.pipeline -> CSV/GeoJSON/audit/pilot requests
  -> FactoryService query/export -> final_app.py (Python Streamlit UI)
  -> Python TF-IDF intent model -> validated inventory queries / bounded AI action

Google sign-in in Colab -> authorized GEE project -> masked Sentinel-2 RGB
  -> pinned Grounding DINO weights -> pixel proposals -> WGS84 GeoJSON
  -> quality warnings + source/annotated images -> downloadable case evidence

Source + tests + case evidence -> backend ZIP -> immutable GitHub commit
  -> colab/release.json -> final notebook with ZIP SHA-256 -> new-tab website
```

## Update responsibilities and verification

| Component | Trigger and maintainer action | Verification before release |
| --- | --- | --- |
| Inventory | Deliberate new reporting-year release, not a background refresh. Change config year and use the official source. Preserve the previous snapshot and provenance. | Review field names, sectors and raw NAICS anomalies; validate completeness, coordinates, duplicates and exclusions. Compare audit counts. A missing annual record does not prove a closure. |
| Pilot and imagery | Change target scope/date/cloud mask only when justified. Review whether the imagery resolution supports the intended object definition. | Preserve collection, dates, CRS, exact bbox, dimensions, source hash and scene/valid-pixel counts. Inspect masks and actual image visibility. |
| Chatbot | Add reviewed command examples and retrain with `python -m factory_mapper.intent_model`. | Preserve a separate held-out command set. Test supported filters, ambiguous requests, unknown questions and zero results. Scores remain similarities. |
| Vision model | Review upstream model licence/revision and image-domain suitability before replacing weights or prompts. | Run the same preselected cases. Preserve poor and zero outputs. Establish independent labels before reporting precision, recall or AP. Never call a point-derived rectangle ground truth. |
| Dependencies | Update intentionally when a bug/security issue or compatibility change warrants it. Use a fresh Colab runtime. | Run the full tests and browser workflow, including component rendering, drawing, downloads and separate-tab proxy behavior. Record exact versions. |
| Credentials | Authenticate per runtime with the user's authorized account/project. | No credentials in source, PDFs, notebooks, release ZIPs, screenshots or commits. Stop the runtime to end its server session. |
| UI | Change `final_app.py`; keep final authored application logic in Python. Historical custom JS UI is not the final entry point. | Check map/table consistency, combined filters, empty results, chatbot state, drawn-area validation, explicit replay/live labels and downloads. |

## Release procedure

1. Work only in `students/aarya_joshi/` in the class repo. Preserve other students' files.
2. Reproduce pipeline outputs from the saved snapshot. Run `python -m unittest
   discover -s tests -v` with final dependencies installed. Run the case scripts.
3. Verify the final notebook in a fresh Colab runtime and open the website in a
   separate tab. Record errors and scientific limitations, not just test counts.
4. Build the backend with `python tools/package_backend.py`. Upload the ZIP to the
   class repo and record that immutable commit in `colab/release.json`.
5. Run `python tools/build_final_notebook.py` after packaging. It embeds the ZIP's
   hash and immutable source URL. Upload the notebook and release metadata. Do not
   change the referenced ZIP without making a new release and rebuilding the notebook.
6. Update the report/poster only with actual evidence. Verify PDF renders and links.
   Record the release date and changes honestly; do not backdate progress.

## Recovery and rollback

Use the prior known-good GitHub commit and its matching notebook/ZIP. If a new
inventory or model fails validation, preserve its error record and keep the old
release available. Each runtime is temporary; downloading results is required for
retention. The hosted Progress 3 snapshot is a historical backup, not the final
Python runtime or a live GEE service.

## Scientific work still needed

Agree on “major factory” and building versus complex boundaries; obtain reviewed
labels and suitable-resolution imagery; create geographically separated training,
validation and test sets; then fine-tune and evaluate. Future images from one site
must stay in the same split. This delivery does not invent those labels or metrics.
