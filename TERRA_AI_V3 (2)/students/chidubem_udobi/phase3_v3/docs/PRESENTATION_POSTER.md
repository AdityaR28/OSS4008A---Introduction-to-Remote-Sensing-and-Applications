# Presentation and poster content

**Where Are Homes in Canada?**

Oje Udobi · Carleton University · OSS4008A · M. Hamed Mozaffari · Aditya Rawal

## Six-slide presentation

1. **Research question.** Where can high-resolution imagery suggest buildings, and how close are those candidates to green vegetation? Show the Canada landing map. Explain Ontario coverage.
2. **Imagery pipeline.** Ontario export → overlapping RGB chips → pretrained YOLOv8s → projected boxes → IoU suppression. Demonstrate the rectangle and confidence slider.
3. **Live Kanata cases.** Core retained 55 of 86 candidates over 0.0574 km². West retained 47 of 68 over 0.0669 km². Five west chips had some missing pixels. Show actual output evidence and describe one miss, one apparent pool false positive and one residual duplicate.
4. **Vegetation and WUI.** Summarize NDVI from Sentinel-2 and the editable threshold and distance. Explain the gray unknown class and the need for live Earth Engine validation.
5. **Usability.** Replay the 60-candidate archive, open the confidence chart, export a GeoJSON and ask the assistant what the current results represent.
6. **Next steps.** Confirm imagery terms, annotate and verify site-separated imagery, compare pretrained and tuned models, and validate live Earth Engine output. Distinguish a roof candidate from a verified residential building and a vegetation proximity screen from a wildfire risk estimate.

## Poster copy

**Question**

How can remotely sensed imagery support exploratory mapping of buildings and surrounding vegetation in Canada?

**Method**

Navigate Canada. Select a small study area in covered Ontario orthophotography. Split the area into overlapping image chips and detect candidate building boxes with a pretrained YOLOv8s checkpoint. Align the boxes geographically and suppress overlaps. The companion vegetation workflow uses a Sentinel-2 median NDVI composite and classifies candidates by geodesic distance to thresholded cells.

**Case study results**

| Canadian imagery site | Retained candidates | Time | Selected area |
| --- | ---: | ---: | ---: |
| Kanata core | 55 | 22.48 s | 0.0574 km² |
| Kanata west | 47 | 9.04 s | 0.0669 km² |

**What the review found**

Multiple candidates matched visible rooftop patterns. Roof misses, apparent pool false positives and overlapping boxes also occurred. Five of nine west chips contained some unavailable imagery.

**Interpretation and next steps**

Counts measure predictions. Residential use is unverified, local accuracy awaits reviewed Canadian annotations, and the WUI screen estimates proximity only. Next milestones are a geographically held-out LabelMe dataset, box-model fine-tuning and a live Earth Engine test.

**Sources**

Ontario GEO Imagery Data Service 2023–2027, ESA/Copernicus Sentinel-2 L2A via Google Earth Engine, and the Keremberke YOLOv8s building segmentation checkpoint. See the source notes in the [draft report](ACADEMIC_REPORT.md).
