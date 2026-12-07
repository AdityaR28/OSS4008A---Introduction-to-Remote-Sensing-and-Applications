"""Build the real Colab vision workflow without embedding backend/data/weights."""
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]


def build():
    from build_progress2_notebook import cell
    previous=json.loads((ROOT/'notebooks/Progress_2.ipynb').read_text())
    cells=[cell('markdown', '''# Canada Factory Mapper — Progress 3: live vision integration
Aarya Joshi | OSS4008A | November 23, 2026

**Use Google Colab.** Upload this notebook and keep the NEW
`canada-factory-mapper-backend.zip` available. Run cells individually, top to bottom.
The backend is external, not embedded. A GPU is helpful but CPU also works.
First model download is several hundred MB and can take several minutes.

Workflow: backend ZIP → dependencies → GEE sign-in → satellite RGB image → real
pretrained PyTorch model → geographic proposal boxes → map + right-side chatbot.

**Scope:** Grounding DINO is pretrained zero-shot AI, not a custom Canadian-factory
detector. Its boxes are unreviewed proposals. No factory accuracy, fine-tuning,
or manually reviewed labels are claimed. The shared class UI merge still needs access.
'''),*previous['cells'][1:3]]
    cells.append(cell('code', '''# Reject an old backend before starting expensive downloads.
# VISION_REQUIRED comes from section 1's small standard-library ZIP helper.
missing=[p for p in VISION_REQUIRED if not (PROJECT_ROOT/p).is_file()]
if missing:
    raise RuntimeError('Old backend ZIP. Download the current canada-factory-mapper-backend.zip and rerun section 1. Missing: '+', '.join(missing))
RUN_LIVE_VISION = IN_COLAB  # True by default in Colab. False only for offline/local checks.
EARTH_ENGINE_PROJECT='first-project-508720'  # Project ID, NOT an API key.
'''))
    def md(text):cells.append(cell('markdown',text))
    def code(text):cells.append(cell('code',text))
    md('''## 2. Install / check vision dependencies
Colab normally already has a matched torch/torchvision pair. Preserve it; do not
blindly upgrade CUDA packages. This adds the fixed Transformers version and GEE.
If you already imported a different Transformers version, use Runtime → Restart
session, then rerun from section 1. No API key or paid inference provider is used.''')
    code('''if RUN_LIVE_VISION:
    subprocess.check_call([sys.executable,'-m','pip','install','-q','-r',str(PROJECT_ROOT/'requirements-vision.txt'),'-r',str(PROJECT_ROOT/'requirements-earthengine.txt')])
    import torch, torchvision, transformers
    from PIL import Image
    from transformers import AutoProcessor, AutoModelForZeroShotObjectDetection
    if transformers.__version__!='4.57.6':
        raise RuntimeError('Restart the Colab session to load Transformers 4.57.6, then rerun the notebook.')
    print('Vision imports OK:',torch.__version__,torchvision.__version__,transformers.__version__)
    print('Device:', 'cuda' if torch.cuda.is_available() else 'cpu')
else:
    print('Offline/local mode: installation and authenticated live inference disabled.')
''')
    md('''## 3. Run automated checks
Tests exercise actual HTTP routes, filters, exports, georeferencing, score bounds,
job states, session-token protection, ZIP setup, and failure behavior.
Test-only fake image/model objects validate plumbing; they are not accuracy evidence.''')
    code('''checks=subprocess.run([sys.executable,'-m','unittest','discover','-s','tests','-v'],cwd=PROJECT_ROOT,capture_output=True,text=True)
print(checks.stdout+checks.stderr)
if checks.returncode:
    raise RuntimeError('Tests failed. Keep the error output; do not treat this run as verified.')
''')
    md('''## 4. Authenticate Google Earth Engine
Complete Google's sign-in/permission prompts yourself. This does not copy an API key.
The project ID is already set. Google authentication can grant notebook code access
to Drive/Cloud data; review the code before approving. No credentials are printed,
exported, uploaded to GitHub, or used by the private hosted snapshot.
Successful initialization is checked with a real read request.''')
    code('''gee_verified=False
if RUN_LIVE_VISION:
    import ee
    try:
        ee.Initialize(project=EARTH_ENGINE_PROJECT)
    except Exception:
        ee.Authenticate()
        ee.Initialize(project=EARTH_ENGINE_PROJECT)
    assert ee.Number(1).getInfo()==1
    gee_verified=True
    print('GEE initialized and read access verified:',EARTH_ENGINE_PROJECT)
else:
    print('Live GEE not run in offline/local mode.')
''')
    md('''## 5. Retrieve one real GEE pilot image
The selected pilot comes from NPRI, but no inventory coordinates are used to invent
prediction boxes. The model will inspect the pixels. This is native 10 m Sentinel-2
RGB, not high-resolution building imagery. The raster is north-up EPSG:4326;
pixel bounds are recorded for geographic conversion. Masked scenes fail clearly.
Choose another tile index if the first location is not useful; don't cherry-pick
only successful detections for a future evaluation.''')
    code('''from factory_mapper.pipeline import read_json
config=read_json(PROJECT_ROOT/'config.json')
tile_requests=read_json(PROJECT_ROOT/'results/tile_requests.json')
PILOT_INDEX=0
tile_request=tile_requests[PILOT_INDEX]
print('Selected pilot:',tile_request['facility_id'],tile_request['bbox_wgs84'])
if RUN_LIVE_VISION:
    from factory_mapper.earth_engine import inference_raster
    image,image_bytes,image_evidence=inference_raster(config,tile_request['bbox_wgs84'])
    print(json.dumps(image_evidence,indent=2))
    from IPython.display import display
    display(image)
''')
    md('''## 6. Load the pinned pretrained vision model and run inference
Grounding DINO Tiny is a real PyTorch vision model using safe-tensor weights at a
fixed upstream revision. Prompt: “a factory building. an industrial building.”
No remote Python code or hosted inference API is used. The first download is large.
Zero results is valid: it must not be replaced with inventory rectangles.
Boxes can confuse factories with warehouses, and the model is not calibrated for
10 m Canadian imagery. A score is not a probability or measured precision.''')
    code('''vision_detector=None
prediction_result=None
if RUN_LIVE_VISION:
    from factory_mapper.detector import GroundedFactoryDetector, feature_collection, draw_proposals
    vision_detector=GroundedFactoryDetector().load()
    proposals=vision_detector.predict(image,threshold=.25)
    prediction_result=feature_collection(proposals,image.size,tile_request['bbox_wgs84'],image_evidence)
    print('Real pretrained model proposals:',len(proposals))
    print('Quality warnings:',prediction_result['quality_warnings'])
    print('Fine-tuned on Canada: False. Held-out Canadian factory accuracy: not measured.')
    display(draw_proposals(image,proposals))
''')
    md('''## 7. Start the complete Python UI / API
The browser UI calls the same server for inventory, chatbot metadata, bounded GEE
inference jobs, source images, and GeoJSON proposals. Only one vision job runs at
a time; each box is capped at 5 km per side. No public tunnel is created.
The preloaded model is shared with the server rather than loaded twice.''')
    code('''from factory_mapper.server import start_server
if 'dashboard_server' in globals():
    dashboard_server.shutdown(); dashboard_server.server_close()
dashboard_server=start_server(port=0,root=PROJECT_ROOT,enable_earth_engine=gee_verified,
                              project=EARTH_ENGINE_PROJECT,enable_vision=RUN_LIVE_VISION,
                              detector=vision_detector)
BASE=f'http://127.0.0.1:{dashboard_server.server_port}'
with urlopen(BASE+'/api/vision/status') as response:
    vision_state=json.load(response)
print(json.dumps(vision_state,indent=2))
if RUN_LIVE_VISION and not vision_state['ready']:
    raise RuntimeError('Vision API is not ready. Check GEE sign-in and dependency imports above.')
''')
    md('''## 8. Open the interactive map + chatbot + image-inference controls
Colab's new-tab view gives the map and right-side chatbot more space.
Select a pilot facility (Table → inspect is easiest), then **Analyze selected area**.
Or use **Select box** and click two corners around a small area (max 5 km per side).
Orange polygons are model proposals. Green/gold points are inventory candidates.
Use the score threshold and Download proposal GeoJSON; verify labels before drawing
conclusions. The default base map is OSM; the analyzed image overlay comes from GEE.
Keep the runtime connected. If the frame is blank, use the new-tab link.''')
    md('''The **View recorded GEE test (not live)** button is a separate backup. It replays
the included real November 23 case and its known scene-spanning-box warning.
It does not call GEE or run the model again. Use Analyze selected area for live work.''')
    code('''from IPython.display import display,IFrame,HTML
if IN_COLAB:
    from google.colab import output
    import html
    output.serve_kernel_port_as_iframe(dashboard_server.server_port,height=1250)
    proxy_url=output.eval_js(f'google.colab.kernel.proxyPort({dashboard_server.server_port})')
    display(HTML('<a target="_blank" rel="noopener" href="'+html.escape(proxy_url,quote=True)+'">Open the live map and AI dashboard in a new tab</a>'))
else:
    print('Offline/local dashboard:',BASE)
    display(IFrame(BASE,width='100%',height=1050))
''')
    md('''## 9. Save evidence for the meeting (session files only)
This writes the real raster, annotated image, and proposal GeoJSON to this Colab
session. It does not save OAuth tokens or temporary GEE URLs and does not export
to Drive automatically. Download the files you want to keep before runtime expiry.''')
    code('''if prediction_result is not None:
    from factory_mapper.pipeline import write_json
    evidence_dir=PROJECT_ROOT/'results/vision_session'
    evidence_dir.mkdir(parents=True,exist_ok=True)
    (evidence_dir/'source.png').write_bytes(image_bytes)
    draw_proposals(image,proposals).save(evidence_dir/'annotated.png')
    write_json(evidence_dir/'proposals.geojson',prediction_result)
    write_json(evidence_dir/'image_provenance.json',image_evidence)
    print('Saved to:',evidence_dir)
else:
    print('No live vision evidence was generated in this offline/local run.')
''')
    md('''## Meeting claims / remaining scientific work
Implemented: external ZIP setup; real GEE RGB retrieval; pinned pretrained PyTorch
inference; geographic proposal boxes; interactive map controls, exports, and chatbot.

Not established: reviewed factory labels, a Canadian-factory fine-tuned model,
held-out precision/recall/AP, or completion of the shared class dashboard merge.
The pretrained demonstration is not evidence that every proposal is a factory.
The PDF's training/evaluation portion still needs actual reviewed targets.

References: [model card](https://huggingface.co/IDEA-Research/grounding-dino-tiny),
[official Grounding DINO](https://github.com/IDEA-Research/GroundingDINO),
[GEE authentication](https://developers.google.com/earth-engine/guides/auth).
''')
    notebook={'cells':cells,'metadata':{'kernelspec':{'display_name':'Python 3','language':'python','name':'python3'},
              'colab':{'name':'Progress_3.ipynb','provenance':[]},'language_info':{'name':'python','version':'3.12'}},'nbformat':4,'nbformat_minor':4}
    (ROOT/'notebooks/Progress_3.ipynb').write_text(json.dumps(notebook,indent=1)+'\n')
    print('Generated the external-ZIP Colab vision workflow.')


if __name__=='__main__':
    build()
