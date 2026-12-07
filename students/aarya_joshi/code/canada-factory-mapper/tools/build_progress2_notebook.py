"""Update the versioned teaching notebook; embed only the small ZIP loader, not backend bytes."""
import copy
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def cell(kind, text):
    result = dict(cell_type=kind, metadata={}, source=text.splitlines(keepends=True))
    if kind == 'code':
        result.update(outputs=[], execution_count=None)
    return result


def build():
    notebook = json.loads((ROOT/'notebooks/Progress_2.ipynb').read_text())
    notebook['cells'][0] = cell('markdown', '''# Canada Factory Mapper — Progress 2
Aarya Joshi | OSS4008A | November 9, 2026 — updated after RA feedback

**You need two files:** this notebook and `canada-factory-mapper-backend.zip`.
The backend is NOT embedded. Run cells individually from top to bottom.
This is a standalone dashboard; access to the existing class dashboard is pending.
The 2,333 NPRI manufacturing candidates and 30 pilot sites are reference records,
not AI detections. The chatbot is a small trained language-intent classifier,
not a general-purpose LLM or satellite image detector.
''')
    notebook['cells'][1] = cell('markdown', '''## 1. Upload the backend ZIP
Download the new `canada-factory-mapper-backend.zip` to your computer first.
Upload the ZIP itself, not separate Python files or a folder. Colab renaming the
ZIP with `(1)` is supported. Old Progress 1 ZIPs are rejected clearly.

Run this cell and use its upload picker. If it fails, use Colab's left Files pane
→ Upload → choose the ZIP → rerun this cell. You can also set ZIP_PATH below.
No GitHub login is needed. Files extract into a fresh temporary session directory.
''')
    notebook['cells'][2] = cell('code', (ROOT/'tools/colab_zip_loader.py').read_text()+'''
import importlib.util, subprocess
from urllib.request import urlopen
ZIP_PATH = None  # Example: '/content/canada-factory-mapper-backend (1).zip'
try:
    IN_COLAB = importlib.util.find_spec('google.colab') is not None
except ModuleNotFoundError:
    IN_COLAB = False
if IN_COLAB:
    from google.colab import files
    PROJECT_ROOT = choose_backend('/content', upload=files.upload, zip_path=ZIP_PATH)
else:
    PROJECT_ROOT = choose_backend(Path.cwd(), zip_path=ZIP_PATH)
PROJECT_ROOT = activate_backend(PROJECT_ROOT)
from factory_mapper.service import FactoryService
prepared = FactoryService(PROJECT_ROOT)
print('Backend ready:', len(prepared.features), 'candidates;', len(prepared.pilot_ids), 'pilot sites.')
print('Extracted to:', PROJECT_ROOT)
print('Now run section 2. Keep the runtime connected.')
''')
    for c in notebook['cells'][3:]:
        source = ''.join(c['source'])
        source = source.replace('start_server(port=8765', 'start_server(port=0')
        if 'enable_earth_engine=True' in source:
            source = '''if imagery_verified:
    dashboard_server.shutdown()
    dashboard_server.server_close()
    dashboard_server = start_server(port=0, root=PROJECT_ROOT, enable_earth_engine=True, project=EARTH_ENGINE_PROJECT)
    BASE = f'http://127.0.0.1:{dashboard_server.server_port}'
    if IN_COLAB:
        output.serve_kernel_port_as_iframe(dashboard_server.server_port, height=1150)
    else:
        display(IFrame(BASE, width='100%', height=1050))
else:
    print('Reference-data dashboard remains active. GEE imagery is not enabled.')
'''
        if source.startswith('## 5.'):
            source = '''## 5. Demonstrate map controls and chatbot
Inside the map use Region, Sector, Pilot sites, and Select box. For a box, click
two opposite corners; Escape cancels. Factories hides/shows markers without changing
the underlying candidate count. Clear filters resets all data filters.

Use the right-hand chatbot: “Show factories in Ontario”, “How many pilot sites are
there?”, “Summarize the current selection”, or “Explain the selected facility”.
It uses a trained TF-IDF intent model and actual backend counts, not an LLM.
The assistant moves below the map on narrow screens.

Colab uses its authenticated port proxy, not a public tunnel. Tiles need internet.
The proxy display still needs verification in your live Colab session.
'''
        if source.startswith('from IPython.display import display, IFrame'):
            source = '''from IPython.display import display, IFrame
if IN_COLAB:
    from google.colab import output
    from IPython.display import HTML
    import html
    output.serve_kernel_port_as_iframe(dashboard_server.server_port, height=1150)
    proxy_url = output.eval_js(f'google.colab.kernel.proxyPort({dashboard_server.server_port})')
    display(HTML('<a target="_blank" rel="noopener" href="'+html.escape(proxy_url, quote=True)+'">Open dashboard in a new tab (more map space)</a>'))
else:
    print('Dashboard:', BASE)
    display(IFrame(BASE, width='100%', height=1050))
'''
        if source.startswith('## 9.'):
            source = '''## 9. Current status and RA handoff
Working: Python inventory backend, map filter buttons + box selection, table/export,
and a right-hand trained-intent chatbot. No factory detections are claimed.
Pending: access/merge into the existing class dashboard; authenticated GEE image
evidence; reviewed LabelMe boxes; PyTorch factory detector and held-out evaluation.

GEE is used for the satellite layer in the optional sections above. The default
basemap is OpenStreetMap. `first-project-508720` is a project ID, not an API key.
The hosted private snapshot demo cannot use your Colab Google authentication.

See docs/REQUIREMENTS.md, docs/INTEGRATION.md, and RA_MEETING_GUIDE.md.
PDF checkpoints: Nov 9 UI; Nov 23 AI/testing; Dec 7 testing/case studies/delivery.
Progress_3.ipynb adds intent training/testing and the remaining detector checklist.
'''
        c['source'] = source.splitlines(keepends=True)
        if c['cell_type'] == 'code':
            c.update(outputs=[], execution_count=None)
    for name in ['Progress_2.ipynb', 'Progress_2_Colab.ipynb']:
        (ROOT/'notebooks'/name).write_text(json.dumps(notebook, indent=1)+'\n')
    next_notebook = copy.deepcopy(notebook)
    next_notebook['metadata']['colab']['name'] = 'Progress_3.ipynb'
    next_notebook['cells'][0] = cell('markdown', '''# Canada Factory Mapper — Progress 3 preparation
Aarya Joshi | OSS4008A | November 23, 2026 — AI/testing checkpoint

Run sections 1–8 in order, uploading the external backend ZIP. Sections 9–11 add
language-intent training, testing, and a satellite AI readiness check.
This does NOT claim the PDF's satellite detector is finished.
''')
    next_notebook['cells'][-1:] = [
        cell('markdown', '''## 9. Train and test the explainable intent model
Python trains TF-IDF class centroids from 67 command examples; browser JS runs
inference and maps entities to supported API filters. No LLM/API key is required.
Similarity is not probability. This small held-out regression set is not an
estimate of general chatbot accuracy, and not a satellite detection evaluation.'''),
        cell('code', '''from factory_mapper.intent_model import train, predict, write_json
intent_model = train()
held_out = [
    ('Display manufacturing plants in Quebec', 'filter'),
    ('How many facilities match my selection?', 'count'),
    ('Give a sector breakdown of these records', 'summary'),
    ('Tell me about the selected marker', 'selected'),
    ('How can I access Sentinel imagery?', 'imagery'),
    ('Is the factory detection model trained yet?', 'status'),
    ('Clear every active filter', 'reset'),
    ('What questions can you answer?', 'help'),
]
correct = 0
for question, expected in held_out:
    prediction = predict(question, intent_model)
    correct += prediction['intent'] == expected
    print(expected, '→', prediction, '|', question)
print(f'Held-out command checks: {correct}/{len(held_out)}')
if correct != len(held_out):
    raise AssertionError('Intent regression. Review the model before presenting.')
write_json(PROJECT_ROOT/'models/map_assistant.json', intent_model)
print('Model saved. Reload the dashboard to load it.')
'''),
        cell('markdown', '''## 10. Manual end-to-end checklist in Colab
Record pass/fail and keep real error messages:

| Action | Expected |
| --- | --- |
| Region → ON | 1,107 candidates; table/export agree |
| Clear → Pilot sites | 30 candidates |
| Clear → Select box, two corners | Only points in the box |
| “Show factories in Ontario” | Filter changes; answer 1,107 |
| Clear → “How many pilot sites are there?” | 30; pilot filter active |
| “Summarize the current selection” | Actual sector counts, no invented detections |
| Ask about selected facility before selecting | Asks to select a marker |
| Optional GEE preview | Real PNG + provenance, or record the error |
'''),
        cell('markdown', '''## 11. Satellite detector readiness — separate unfinished work
The chatbot does NOT satisfy the PDF's PyTorch factory detector requirement.
Remaining: verified GEE images, reviewed LabelMe boxes, site-level train/test split,
detector training, held-out precision/recall/IoU, and detections on the map.
File counts below do not establish reviewed-label quality.'''),
        cell('code', '''annotations = list((PROJECT_ROOT/'data/annotations').glob('*.json'))
images = [p for p in (PROJECT_ROOT/'data/images').glob('*') if p.suffix.lower() in {'.png','.jpg','.jpeg','.tif','.tiff'}]
print('Local images:', len(images), '| Annotation files:', len(annotations))
print('Reviewed labels: not established. Satellite detector trained: False.')
print('Next: verify imagery, agree label definitions, and prepare held-out sites.')
'''), notebook['cells'][-1]]
    (ROOT/'notebooks/Progress_3.ipynb').write_text(json.dumps(next_notebook, indent=1)+'\n')
    print('Generated Progress_2, Progress_2_Colab, and Progress_3; no backend payload embedded.')


if __name__ == '__main__':
    build()
    from build_progress3_notebook import build as build_vision
    build_vision()
