# December 7 demonstration

Public link: https://canada-ships-ports.streamlit.app/

## Before the session

1. Open the public link early. If the app is asleep, click **Yes, get this app back up!** and let it start.
2. Confirm the saved Halifax example opens and keep `results/delivery_report.pdf` available.
3. Open the assigned GitHub folder and Notebook 05. Run the assessment in Colab if its files or dependencies have changed.
4. Check AI chat once. Free quotas can vary; retain the recorded provider checks and a working saved map.
5. Use the current public app rather than the expired temporary Cloudflare link.

## Demonstration sequence (about eight minutes)

| Time | Action and explanation |
| --- | --- |
| 0:00-0:45 | State the aim: find candidate ships in selected Canadian satellite imagery and explore published facilities. Explain that the two layers have different sources. |
| 0:45-2:00 | In Analyse, show Halifax, then Vancouver. Explain the acquisition date, 10 m pixels, confidence threshold, and prediction count. Click a red box. Counts are model outputs. |
| 2:00-3:00 | In Ports, filter to Yukon. Explain the separate park-dock supplement and uneven facility coverage. Reset the filter. |
| 3:00-4:00 | Ask: “How many predictions are displayed, and when was the image acquired?” Then ask “Show Halifax.” Explain that chat uses the current summary and two restricted map actions. |
| 4:00-5:30 | Select Halifax, press Use this area, use the inclusive date slider from June 1 to August 31, 2025, score 0.55, cloud maximum 30, then Detect ships. Confirm the heading says Live satellite analysis. Allow extra time for the first model load. |
| 5:30-6:15 | In Downloads, export the table and run details. Explain that PNG previews are convenient; GeoJSON carries geographic boxes and JSON carries provenance. |
| 6:15-7:15 | Show source AP50 0.2434 and the exploratory English Bay 6 TP / 4 FP / 0 FN result. Explain that one visual-reference scene does not establish national accuracy. |
| 7:15-8:00 | Show the report, reproducible notebook, maintenance map and printed poster. Describe independent annotation review and the scope decision for port boundaries. |

## If a live service fails

- Keep the saved Halifax/Vancouver result on screen. The existing result survives an unsuccessful request.
- Show the November 29 hosted checks and explain the distinction between acquisition date and processing date.
- For no usable scene, try another date window or small area. Do not imply that no result means no ships.
- For an AI quota error, continue with the map and reference filters. No paid-model fallback is configured.
- If the host is starting, use saved PNGs and the PDF report while it wakes.

## Discussion points

- AP50 is average precision, not “24% of all Canadian ships.” Confidence is not independently calibrated probability.
- The source dataset has geographic source splits. Canadian examples demonstrate transfer but do not provide representative national validation.
- Ships smaller than a few 10 m pixels, clouds, wakes, shadows and port structures are difficult cases.
- Port markers come from published facility records. A trained port-boundary detector is a separate scope.
- No class host URL or final template was supplied. The project manifest provides a link and Python adapter contract; actual host integration awaits the maintainer.

## Maintenance

Check the public link before use. Keep secrets in the host settings. Run the Colab checks before dependency, schema or model changes. Preserve source snapshots and hashes, test changes in the assigned folder, then mirror only app files into the deployment repository. Retain the validated checkpoint until a validation-selected model improves it. Record weekly progress in the project README.
