# Final delivery — Aarya Joshi

December 7, 2026. This folder contains the presentation documents. The complete
tool, source and evidence are in the enclosing Canada Factory Mapper project.

- **Final_Report.pdf** — thirteen-page report with a four-meeting development
  timeline, checkpoint screenshots/saved notebook evidence, iteration case studies,
  methods, satellite results, user manual, maintenance map, limitations and sources.
- **Digital_Poster.pdf** — landscape 16:9 poster for the online presentation.
- **Digital_Poster.png** — high-resolution screen-sharing copy of the poster.
- **Presentation_Notes.pdf** — short demonstration order and likely questions.

Launch [Final_Delivery.ipynb](../notebooks/Final_Delivery.ipynb) in Colab using the
matching [external backend ZIP](../colab/canada-factory-mapper-backend.zip). The
notebook also downloads its immutable, hash-checked ZIP automatically. The final
website is Python-authored and opens in a separate browser tab. Keep Colab connected.

[User manual](../docs/USER_MANUAL.md), [maintenance map](../docs/MAINTENANCE_MAP.md),
[verification](../docs/FINAL_VERIFICATION.md), [actual cases](../results/final_live_cases/)
and [source provenance](../docs/SOURCES.md) are included.

The demonstrated software workflow works. All three new satellite cases returned
flagged scene-spanning proposals. No factory-specific training, reviewed factory
labels or independent detection accuracy is claimed. Report and poster preserve
that limitation rather than presenting those boxes as successful detections.

Document source: `tools/build_delivery_documents.py` in the project root. Rebuild
with Python, ReportLab and Pillow; the report reads the retained actual evidence.
