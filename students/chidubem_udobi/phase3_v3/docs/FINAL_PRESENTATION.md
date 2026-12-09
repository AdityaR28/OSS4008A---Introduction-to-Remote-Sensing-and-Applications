# Final poster and presentation update

**Title**  Where Are Homes in Canada? Candidate building mapping and vegetation proximity
**Methods**  Ontario aerial chips → pretrained YOLOv8s boxes or outlines → six-site sensitivity sweep; Sentinel-2 L2A red and NIR → cloud-screened median NDVI → geodesic nearest-pixel proximity.
**Building results**  30 detector runs; current baseline 173 candidates, 20% overlap plus seam safeguard 139. Proxy F1 was 0.286 versus 0.272 at IoU 0.50. Keep the baseline and obtain a reviewed holdout.
**Vegetation results**  Four sites, NDVI cutoffs 0.2, 0.3, 0.4 and 0.5 and five proximity radii. Toronto had 95.6% valid pixels; Kanata had 18.1%. Always show coverage.
**Limits**  Candidate buildings have unverified use. OSM agreement is provisional. NDVI includes urban and agricultural vegetation and does not measure wildfire risk.

Use the [count comparison](../results/dec09/detection-comparison.pdf), [OSM proxy operating points](../results/dec09/reference-operating-points.pdf), and [Kanata vegetation and WUI figure](../results/dec09/sentinel/kanata-core/sensitivity.pdf) with attribution. The original poster and earlier presentation materials are kept as milestone evidence.

## Five-minute video demonstration outline

1. **0:00–0:45** Introduce the project at Canada scale and show the Ontario coverage statement.
2. **0:45–1:40** Load archived Test 2, then show the live-mask screenshot and a checked GeoJSON export.
3. **1:40–2:35** Show the six-site comparison and explain why more detections or fewer boxes alone do not imply better performance.
4. **2:35–3:50** Show a Sentinel-2 panel and proximity sensitivity. Identify the difference between masked coverage and the total count.
5. **3:50–5:00** Show Analytics, Export results and the local assistant. Explain the missing reviewed holdout and next steps.

Add a video link after recording. No video is attached to this update.
