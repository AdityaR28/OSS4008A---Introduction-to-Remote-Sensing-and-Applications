# Final tool user manual

The final entry point is `notebooks/Final_Delivery.ipynb` and the Python-authored
`final_app.py`. Earlier progress notebooks and the custom browser UI are historical
checkpoints. Streamlit and Folium generate their own standard browser assets.

## Start in Google Colab

1. Open the final notebook. Use a normal CPU runtime; a GPU is optional.
2. Run cells top to bottom. Section 1 downloads an immutable backend ZIP and checks
   its SHA-256. A manually uploaded ZIP can be used instead. No GitHub token is needed.
3. Install dependencies, reproduce the data pipeline and run the tests.
4. Complete Google consent for Earth Engine yourself. Use an authorized Google
   Cloud project; `first-project-508720` is a project ID, not a key or permission grant.
5. Run the three preselected image cases, then the launch cell. Click **Open Canada
   Factory Mapper in a new tab**. The website is separate from the Colab cells.
6. Keep the runtime connected. Download evidence before closing or disconnecting it.

## Explore the inventory

Use Province, Manufacturing sector, company/city/NPRI-ID search, the pilot toggle,
or the All Canada / Ontario / 30-site pilot quick buttons. Filters combine. Clear
all filters returns the national dataset. National: 2,333 candidates; Ontario:
1,107; Ontario Chemicals: 186; pilot: 30. A zero-result query remains zero.

Map markers are official inventory candidates. Orange pilot markers identify the
study sample, not AI detections. The count cards summarize inventory records. The
layer control shows/hides markers without changing the underlying query.
Table view displays the same filtered records. CSV and GeoJSON downloads export
that selection. GeoJSON coordinates are longitude, latitude in WGS84.

## Inspect satellite imagery and AI proposals

Choose a pilot facility in the inspection selector. Use Zoom to selected pilot,
or use the map rectangle tool and **Use drawn box**. A drawn analysis box is limited
to 5 km per side; Clear selected box removes that constraint. The pilot selector
is an analysis target and is independent of the inventory filter.

Click **Analyze selected area**. The Python process retrieves actual GEE Sentinel-2
RGB pixels and runs the pretrained Grounding DINO model. An applied drawn box takes
precedence over the selected pilot window. The minimum-score slider applies to the
next run; changing it does not retrospectively filter a completed result.

Review the source image, annotated image, proposal count, provenance and quality
warnings. Download the evidence ZIP containing source PNG, annotated PNG and
proposal GeoJSON. Scores are not probabilities or measured detection accuracy.
Scene-spanning boxes are flagged as poor localization. No result is silently
replaced with an inventory rectangle.

**View recorded test (not live)** shows saved actual imagery/model output. It does
not make a new GEE request or execute new inference. The recorded/live label stays
visible. This is a backup and an error-analysis example, not a successful boundary.
Use **Saved satellite case** to choose among the retained November 23 case and
three December 7 cases before clicking the replay button.

## Use the right-side assistant

Examples: “Show factories in Ontario”, “How many pilot sites are there?”,
“Summarize the current selection”, “Tell me about the selected facility”,
“Clear all filters” and “Analyze selected area”. Supported language tasks are
classified by a small Python TF-IDF model trained on 67 examples across eight
intents. Entities constrain the actual inventory query. Counts come from records.
The assistant is not an LLM, online search service or image interpretation agent.
Unsupported questions get help rather than invented answers.

## Recovery

| Symptom | Action |
| --- | --- |
| Download mismatch or old ZIP | Use the notebook and backend ZIP from the same final release. Retry the immutable download or upload that ZIP through Files and rerun setup. |
| Google access/project error | Complete the notebook sign-in step and verify project registration/permissions. Never paste a token into the UI. |
| First analysis is slow | Allow the model download to finish; check internet access. CPU is supported. |
| No proposals | A valid model outcome; retain it. Lowering the threshold does not establish correctness. |
| Oversized box | Review the scene-spanning warning. Do not present it as a factory boundary. |
| Website disconnected | Reconnect Colab, rerun setup/authentication as needed and relaunch. The old proxy link is temporary. |
| Map background fails | Internet is required for basemap tiles. Table and exports still provide the inventory; saved satellite evidence remains separate. |

The application uses only the 2024 inventory and a summer-2024 image period. It
does not provide historical change analysis, a year slider or live monitoring.
