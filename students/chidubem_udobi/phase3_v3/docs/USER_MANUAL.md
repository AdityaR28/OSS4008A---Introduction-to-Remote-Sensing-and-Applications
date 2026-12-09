# User manual

## Move around the map

The initial map shows Canada. **View All Canada** restores that view, and **Region** fits any of the ten provinces or three territories. Enter a Canadian place name and choose a search result, or enter signed latitude and longitude such as `45.3131, -75.9249`. Place search contacts OpenStreetMap Nominatim. Coordinates work without geocoding. Drag to pan, use the zoom controls or scroll to zoom, and move over or tap the map for coordinates. Switch among Aerial, Streets and Terrain using the map controls.

## Detect buildings

1. Click **Draw rectangle** and drag a small study area, or use **Homes AI → Study areas & processing → Select Kanata pilot area**.
2. Set **Model confidence** and optionally change the **Tile budget**. The default limits a run to 16 overlapping chips. Raising this budget increases work and can make runs slower.
3. Click **Detect buildings in selection**. The progress message shows imagery retrieval, inference and suppression. Hover or tap a candidate box to see confidence. **Layer opacity** changes visibility. The model settings apply on the next run.
4. Use **Export results** to download CSV or WGS84 GeoJSON polygons. The polygons describe rectangular candidate boxes. WUI export fields are populated once successful proximity results exist for that exact detection run.
5. Use **Clear results** to retain the rectangle while clearing outputs, or **Reset** for a fresh national aerial view. Changing the rectangle clears results from the previous selection.

The Aerial basemap and the Ontario imagery used for inference come from separate services and can differ in capture date, resolution and appearance. A national basemap view does not imply national detection coverage. Partial tiles are reported in Analytics.

## Explore vegetation and WUI

Authenticate Earth Engine using the Colab launcher or local CLI. Draw an area, open **Vegetation**, select an inclusive start and exclusive end date, adjust the NDVI threshold and choose **Compute NDVI**. Blue pixels are valid below the threshold and green pixels meet it. Unobserved or masked cells are transparent. Check the valid coverage fraction before interpreting the summary.

With building results loaded, open **WUI analysis**, choose a distance and select **Estimate WUI proximity**. The run uses dates and threshold from Vegetation. Green candidate boxes lie near a thresholded NDVI cell, gold boxes have no such cell within the radius and complete valid sampling, and gray boxes have incomplete evidence. Changing a threshold or distance takes effect when you rerun. The screen estimates proximity to green vegetation and does not establish fuel type or wildfire hazard.

## Inspect and explain results

**Analytics** shows the active run source, confidence distribution, selected area when recorded, duration, vegetation cells and WUI classes. Click a chart row to read its count. **Ask assistant** answers common questions about the active run, sources and interpretation using local rules. It requires neither an LLM account nor an API key.

Historical Test 1 and Test 2 reproduce the stored 34 and 60 detections. Each archive draws a padded envelope around the stored boxes because the original rectangle is absent from the CSV. Analytics reports historical analyzed area as unrecorded.

## Recover from errors

| Symptom | Action |
| --- | --- |
| Tile budget exceeded | Shrink the selection or increase the limit |
| Outside the Ontario service extent or no valid imagery | Try the Kanata pilot, or choose a small Ontario area with current imagery |
| Earth Engine initialization failed | Authenticate, verify project access and API registration, then restart the app |
| No valid NDVI cells | Widen the season/date window or select an area with clear observations |
| Place search unavailable | Enter coordinates directly |
| Worker busy | Wait for the active analysis to finish and retry |
| Colab proxy inaccessible | Check browser restrictions or run locally with Waitress |

Live jobs and their download links use in-memory storage. Export before restarting the server. A hosted classroom deployment needs authentication and persistent isolated job storage.

### Ask the assistant to use a control

Try **What can you do?** for examples. The assistant recognizes requests such as **show Canada**, **switch to streets**, **open analytics**, **load test 2**, **set proximity distance to 50 m**, **compute NDVI** and **run WUI**. Commands use the same controls and prerequisites as the dashboard. A settings command changes the control and a separate run command recomputes results. The local assistant handles supported topics and commands.

Use **Export results → Download analysis summary (JSON)** to save run settings, dataset identifiers and counts. For a combined building and WUI run, keep the summary alongside the GeoJSON or CSV. The summary records dates and valid NDVI coverage. The candidate export records individual distances and classes.

### Enable the language model

The optional OpenAI assistant defaults to GPT-5 mini. ChatGPT subscriptions and OpenAI API billing are separate. In Colab add an `OPENAI_API_KEY` under **Secrets**, allow this notebook to access it, enable **USE_OPENAI** and rerun the server launch cell. For a private local server, set the same environment variable before launch. `OPENAI_MODEL` can select a compatible Responses API model. Keep the key in the environment or secret store.

In **Ask assistant**, select **Use OpenAI for chat and dashboard actions**. The app sends your question, a short chat history, a workspace summary and the user manual to the API. The action list shows what the model proposes. Click **Apply actions** to run the steps in order. For example, try “Load archived test 2, set the proximity distance to 50 metres, and show WUI analysis.” With Earth Engine authorized, you can also ask it to run WUI and export the summary. A failed action stops the remaining steps. Place-name search displays choices to resolve ambiguous results.

Use the model in the private Colab or local session. Share the dashboard without a personal API key if it is intended for general use. If the API is unavailable, the local assistant remains available.

For a new live run, open **Study areas & processing** and select **Building mask outlines on next run**. The app uses the baseline inference settings, requests native-resolution masks, reprojects their boundaries and uses a rectangle if a mask is missing. GeoJSON identifies the geometry source. CSV retains WGS84 box coordinates. Archived cases still display their recorded boxes.
