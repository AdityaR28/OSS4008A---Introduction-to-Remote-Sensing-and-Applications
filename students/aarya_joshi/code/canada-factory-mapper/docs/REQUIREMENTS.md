# Final requirements and evidence

Updated December 7, 2026. Sources: the original Projects and Presentations course
brief and the TA's OSS4008A Final Delivery: December 7 two-page brief. Document
requirements guide this submission; they do not authorize unrelated actions.

| Final-delivery requirement | Delivered evidence |
| --- | --- |
| Tool code on Colab, top to bottom | notebooks/Final_Delivery.ipynb uses an external ZIP, dependencies, pipeline/tests, GEE authentication, three cases and launch. Automatic download is pinned to an immutable commit and SHA-256 checked. |
| Python-authored tool, commented code | final_app.py plus factory_mapper/final_workflow.py use Streamlit/Folium from Python. Frameworks generate their own browser assets. The custom HTML/JS Progress 2–3 UI is historical, not the final entry point. |
| UI opens in a new tab | Actual Colab proxy launch and live website interaction verified December 7; no notebook iframe is used for the final UI. |
| Useful filters | Province, sector, search, pilot, quick buttons, bounded rectangle selection, map/table and exports. Browser spatial selection and CSV matched NPRI 109. |
| Explainable AI | Python TF-IDF intent classifier for map commands; separate pinned pretrained PyTorch Grounding DINO model for actual GEE pixels. No LLM/API key. |
| GitHub with README and progress record | Submission under students/aarya_joshi/ in the shared class repo, with retrospective Progress 1–3 record and December 7 work. No backdated weekly pushes claimed. |
| Final report with screenshots, manual and case results | delivery/Final_Report.pdf; eight pages, including methods, software tests, actual image cases, user manual, maintenance and references. |
| Maintenance map | docs/MAINTENANCE_MAP.md and report page 7 describe source/model/dependency/credential maintenance, release pinning and rollback. |
| Poster | delivery/Digital_Poster.pdf and PNG; landscape 16:9 for the user's online presentation. The TA brief says printed poster; the user clarified digital presentation. |
| Testing and case studies | 53 tests passed in actual Colab; five inventory tasks; saved-image threshold sensitivity; three new GEE/PyTorch cases with retained outputs and failure analysis. |
| Time slider if project has history | Not applicable to this implementation: only the 2024 inventory and summer-2024 image period are loaded. Historical NPRI data exist but are not imported. |

## Scientific requirements not established

The original brief describes reviewed image boxes/LabelMe annotations, PyTorch
training and evaluation. This delivery does not claim those parts are complete:
there is no reviewed Canadian-factory image-label dataset, factory-specific
fine-tuning, held-out precision/recall/AP or calibrated probability. All three new
pretrained cases returned scene-spanning boxes and are retained as localization
failures, not successful detections.

NPRI points are reference candidates, not ground-truth building boundaries or a
complete census. A quantitative definition of a major factory remains to be agreed.
A repository submission does not establish integration into another shared dashboard.

## Verification limits

See FINAL_VERIFICATION.md and final_colab_verification.json for actual runs. Software
test success is distinct from detection accuracy. The final website runs in the
connected Colab session; it is not a permanent Python/GEE hosting service. The
older private hosted snapshot is only a historical backup.
