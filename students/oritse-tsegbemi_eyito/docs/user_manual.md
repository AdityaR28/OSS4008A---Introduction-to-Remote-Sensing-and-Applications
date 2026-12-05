# Ships and Ports user manual

Open https://canada-ships-ports.streamlit.app/ in a current browser. No installation, Colab session, Google sign-in or visitor API key is needed. If the free host is asleep, use its wake button and allow startup to finish.

## Start a live analysis

The app starts with facility references and an unprocessed area. No prediction count, imagery or downloads appear until a live request completes. In **Analyse**, choose an area, dates and settings, then press **Detect ships**. Read the resulting acquisition date, threshold and prediction total together. Red boxes are candidate ships. **Canada** returns to the national view.

## Explore facilities

Open **Ports**. Filter by province/territory, facility type, or a name fragment. Select a reference and use **Go to facility** to move the requested analysis area. Blue facility markers are published reference records. Coverage and facility types vary. The Yukon record is a separately attributed park dock. Facility records do not establish current operation or detected port boundaries.

## Run a new satellite request

1. In **Analyse**, choose a live analysis area and press **Use this area**, select a facility, or draw a rectangle on the map.
2. Use the Acquisition date range slider to choose the first and last dates. Both are included. For the Halifax/Vancouver case-study date range use June 1 to August 31, 2025. The backend converts the last day to an exclusive next-day bound.
3. Set **Minimum confidence** and **Maximum scene cloud percentage**. The rehearsed score threshold is 0.55 and cloud limit is 30. Scene cloud percentage is not the cloud cover of the selected harbour.
4. If needed, expand **Area coordinates** and enter west, south, east and north in decimal longitude/latitude. The request must stay within the supported Canadian map extent, at most 16 square kilometres, with sides between 100 m and 6 km.
5. Press **Detect ships** and wait. The first request may need to load the model. A successful run changes the heading to **Live satellite analysis** and updates the dated result.
6. Inspect the image and boxes. Changing dates, threshold or area does not retrospectively recompute the displayed result. Exports always belong to the displayed run and retain its own acquisition date and threshold.

The pipeline rejects missing/partial or excessively cloudy observations. No usable scene and zero detections have different meanings. Neither establishes that a harbour contains no vessels.

## Adjust the image display

After a successful live run, open **Analyse → Image display**. Adjust **Image brightness** and **Image contrast**, toggle **Light sharpening**, and optionally enable **Show confidence labels**. These controls redraw the existing image without rerunning the detector or changing boxes, confidence scores, dates or exports. The map uses clean imagery with separate vector boxes. Scores are available by hovering or clicking boxes even when labels are hidden. Native Sentinel-2 detail remains 10 m per pixel.

New runs create a separate clean preview directly from the downloaded RGB source values, using an area-based highlight range and a gentle tone curve. This avoids using the model's already clipped display image. Cloud-invalid pixels and reprojection margins are transparent. Older browser-session runs must be processed again to obtain the clean preview; image adjustments cannot recover detail already clipped in an old PNG.

## Ask the assistant

Open **Assistant** and ask a question or give commands. The assistant can combine up to eight commands in one message, with one live analysis. It reports completed actions and stops subsequent commands if analysis fails. Navigation, settings and image adjustments do not run the detector unless you request analysis. No saved detections are loaded.

| Task | Example request |
| --- | --- |
| Navigate | “Go to Vancouver Harbour” or “Select the listed facility” |
| Set analysis | “Use July 1–31, 2025, confidence 0.7 and maximum clouds 20%” |
| Run detection | “Analyse the selected area” |
| Adjust image | “Increase brightness to 1.1 and contrast to 1.2; turn off sharpening” |
| Control layers | “Hide facilities and show confidence labels” |
| Summarize | “List the five highest-confidence detections” |
| Export | “Prepare a GeoJSON download” |
| Combine | “Go to Halifax, analyse July 2025, then show labels and prepare a CSV” |

Named navigation uses configured areas or published facility IDs listed in the context. For another facility, first ask to filter by name, then choose the matching entry. Custom bounds must be supplied as coordinates and still meet the area limits. Dates are inclusive. Inspect the selected area, dates and settings in **Analyse**; the assistant keeps these controls synchronized. Changing the requested area does not change an existing result's acquisition date or detections.

Prepared download buttons appear below the conversation. You click them to save a file. A new successful analysis clears previously prepared downloads so the buttons cannot silently switch to a different run. The regular **Downloads** tab remains available. Ranked summaries use the actual completed result; before the first run the assistant reports that no result exists.

The free-model assistant receives your question, conversation, current settings, result summary, the top twenty confidence scores, and up to twenty currently matching facility names/IDs. Satellite images and host credentials are not sent. It cannot inspect image pixels, establish ground truth, identify vessels, train models, change credentials, run arbitrary Python/system commands, or send files elsewhere. **Clear conversation** clears this session's chat. Free quotas or provider availability can interrupt answers; manual controls remain usable.

## Download results

After a successful live run, in **Downloads**, choose **Download annotated image** (original model-input PNG with boxes), **Download table** (CSV centres and scores), **Download map features** (GeoJSON geographic box polygons), or **Download run details** (JSON imagery and processing provenance). **Download clean image** saves the separate tone-mapped satellite preview without boxes. Brightness, contrast and sharpening controls affect the map display only; this download preserves the base clean preview. Check acquisition and threshold before using an export. GeoJSON uses longitude, latitude in EPSG:4326. The PNG is a display product; the JSON records the native grid and transform. PNG previews do not replace raw scientific reflectance data.

## Interpret the results

Sentinel-2 RGB pixels are 10 m. Small vessels and ambiguous bright objects are difficult to resolve. Land, docks, wakes and shadows can cause errors. A high model score is not a calibrated probability. The source test AP50 of 0.2434 and the single English Bay exploratory pilot do not establish nationwide Canadian accuracy. See the delivery report for the evaluation scope.

## When something fails

| Symptom | Action |
| --- | --- |
| App asleep or starting | Use the host's wake button and allow it to start. |
| No usable scene | Choose another date window or a small nearby area. |
| Area rejected | Reduce the rectangle and check the decimal coordinates. |
| Live service unavailable | Retry later. A completed live result in this session is retained; before the first successful run there are no predictions. |
| AI usage limit | Continue with saved maps and filters; try chat later. |
| Confusing count | Check whether the displayed heading says saved or live, and read the displayed date/threshold. |

## Reproduction and host maintenance

For an independent visual review, call `ships_ports.open_review(PROJECT)` in a separate research-review session before inspecting predictions. It opens blank copies of the configured frozen scenes and preserves the original annotations. Enter tight original-pixel coordinates, a reviewer name and uncertainty notes. Confirm that the full scene was checked and that labels were drawn before predictions. Save a draft if interpretation is uncertain. Scoring is a separate explicit call to `ships_ports.score_review(PROJECT, case)` after the named review is saved; it rejects unchecked templates and leaves source annotations unchanged. A second visual review of two scenes still does not establish nationwide accuracy.

The project notebook calls the shared workflow modules to check evidence, generate documents, open the map, or review annotations. Training is available through ships_ports.py with a separate output folder. Work only inside `students/oritse-tsegbemi_eyito/` in the course repository. The deployment mirror is `EyitoCODE/ships-ports-dashboard` with entry `code/app.py`.

The host keeps OpenRouter and Earth Engine credentials in private Streamlit settings. Do not paste them into notebooks, chat, URLs or GitHub. The existing service-account setup supports image downloads through the approved minimal role. Review changes in Colab before deployment and update the weekly README. See `docs/course_integration.json` for the class-host contract and `docs/license_notice.md` for source attribution and the pending project-licence decision.

Multi-step requests feed actual tool results back to the model so it can finish remaining steps. Execution is bounded to four planning rounds, eight commands and one live analysis per message. Repeated commands are skipped, and provider failure retains completed work. A combined request can require several free-model calls.
