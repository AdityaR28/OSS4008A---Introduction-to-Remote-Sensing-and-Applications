"""Generate the final Colab entry point with an external ZIP and a new-tab UI."""
import hashlib
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]


def build():
    from build_progress2_notebook import cell
    cells=[]
    def md(text):cells.append(cell('markdown',text))
    def code(text):cells.append(cell('code',text))
    archive=ROOT/'colab/canada-factory-mapper-backend.zip'
    digest=hashlib.sha256(archive.read_bytes()).hexdigest() if archive.exists() else ''
    release_path=ROOT/'colab/release.json'
    release=json.loads(release_path.read_text()) if release_path.exists() else {'ref':'main'}
    release_ref=release['ref']
    md('''# Canada Factory Mapper — Final Delivery
Aarya Joshi · OSS4008A · December 7, 2026

Run top to bottom in **Google Colab**. The final interface is authored in Python
with Streamlit/Folium. It opens as a **separate browser tab**, not a Colab iframe.
The backend is an external ZIP, not embedded. A CPU runtime works; a GPU is optional.

Scope: an interactive 2024 manufacturing-candidate inventory with real Sentinel-2
imagery and explainable AI. Grounding DINO is pretrained, not fine-tuned on Canadian
factories. Proposals require review. No detection accuracy is claimed.
''')
    md('''## 1. Load the external backend ZIP
The public class-repository ZIP is downloaded and its SHA-256 checked. If you
already uploaded the ZIP through Colab's left Files pane, it is used first.
If downloading fails, the normal ZIP picker is offered. Old archives are rejected.
You do not need a GitHub token. Never upload Google credentials or model weights.
''')
    code((ROOT/'tools/colab_zip_loader.py').read_text()+f'''
import importlib.util,subprocess,os,time,socket,hashlib
from urllib.request import urlopen
try:
    IN_COLAB=importlib.util.find_spec('google.colab') is not None
except ModuleNotFoundError:
    IN_COLAB=False
ZIP_PATH=None  # Optional absolute path to an already uploaded ZIP.
EXPECTED_ZIP_SHA256='{digest}'
PUBLIC_ZIP_URL='https://raw.githubusercontent.com/AdityaR28/OSS4008A---Introduction-to-Remote-Sensing-and-Applications/{release_ref}/students/aarya_joshi/code/canada-factory-mapper/colab/canada-factory-mapper-backend.zip'
if IN_COLAB:
    from google.colab import files
    try:
        PROJECT_ROOT=choose_backend('/content',zip_path=ZIP_PATH)
    except (FileNotFoundError,ValueError):
        try:
            with urlopen(PUBLIC_ZIP_URL,timeout=60) as response:
                payload=response.read(20_000_001)
            if len(payload)>20_000_000 or hashlib.sha256(payload).hexdigest()!=EXPECTED_ZIP_SHA256:
                raise ValueError('Download does not match this final notebook release.')
            PROJECT_ROOT=extract_backend(payload,require_vision=True)
            print('Downloaded and hash-verified the public backend ZIP.')
        except Exception:
            PROJECT_ROOT=choose_backend('/content',upload=files.upload,zip_path=ZIP_PATH)
else:
    PROJECT_ROOT=choose_backend(Path.cwd(),zip_path=ZIP_PATH)
PROJECT_ROOT=activate_backend(PROJECT_ROOT)
for needed in ['final_app.py','factory_mapper/final_workflow.py','requirements-final.txt']:
    if not (PROJECT_ROOT/needed).is_file():
        raise RuntimeError('Old backend ZIP. Upload the final-delivery ZIP, then rerun section 1.')
os.chdir(PROJECT_ROOT)
RUN_LIVE_GEE=IN_COLAB  # Offline local verification never signs in automatically.
EARTH_ENGINE_PROJECT='first-project-508720'  # Project ID, not an API key.
print('Final backend loaded:',PROJECT_ROOT)
''')
    md('''## 2. Install dependencies
The UI and vision dependency versions are recorded. The first model download is
approximately 689 MB. Preserve Colab's compatible PyTorch/torchvision installation.
If Colab asks to restart after installation, restart and rerun sections in order.
''')
    code('''if IN_COLAB:
    subprocess.check_call([sys.executable,'-m','pip','install','-q',
        '-r',str(PROJECT_ROOT/'requirements-final.txt'),
        '-r',str(PROJECT_ROOT/'requirements-earthengine.txt'),
        '-r',str(PROJECT_ROOT/'requirements-vision.txt')])
import streamlit,streamlit_folium,folium,torch,transformers
print('Streamlit',streamlit.__version__,'Folium',folium.__version__,
      'PyTorch',torch.__version__,'Transformers',transformers.__version__)
''')
    md('''## 3. Reproduce the data pipeline, tests and inventory cases
The raw snapshot is included, so no fresh inventory download is needed. Tests
exercise software behavior; they do not establish factory-detection accuracy.
''')
    code('''subprocess.check_call([sys.executable,'-m','factory_mapper.pipeline','--no-map'],cwd=PROJECT_ROOT)
checks=subprocess.run([sys.executable,'-m','unittest','discover','-s','tests','-v'],
                      cwd=PROJECT_ROOT,capture_output=True,text=True)
print(checks.stdout+checks.stderr)
if checks.returncode:
    raise RuntimeError('Tests failed; do not present this run as verified.')
subprocess.check_call([sys.executable,'tools/run_final_cases.py','--inventory-only'],cwd=PROJECT_ROOT)
''')
    md('''## 4. Authenticate Google Earth Engine
Complete Google's sign-in/consent yourself. Authentication is local to this Colab
runtime, not committed to GitHub. This cell checks access with a real read request.
The inventory and labelled recorded replay still work without GEE, but live analysis
requires successful authentication. Do not paste passwords or tokens into cells.
''')
    code('''gee_verified=False
if RUN_LIVE_GEE:
    import ee
    try:
        ee.Initialize(project=EARTH_ENGINE_PROJECT)
    except Exception:
        ee.Authenticate()
        ee.Initialize(project=EARTH_ENGINE_PROJECT)
    assert ee.Number(1).getInfo()==1
    gee_verified=True
    print('GEE authenticated and live read verified for',EARTH_ENGINE_PROJECT)
else:
    print('Offline verification: GEE authentication skipped.')
''')
    md('''## 5. Run three actual satellite case studies
Pilot indices 0, 10 and 20 are selected before inference. Every result, including
zero proposals, oversized boxes and failures, is retained. This is a feasibility
and error-analysis study, not an independent labelled accuracy benchmark.
The first case downloads pretrained weights; allow several minutes.
''')
    code('''LIVE_CASES_GENERATED=False
if gee_verified:
    from tools.run_live_cases import run
    live_cases=run(EARTH_ENGINE_PROJECT)
    LIVE_CASES_GENERATED=True
    print(json.dumps(live_cases,indent=2))
else:
    print('No live case study was run. Included recorded evidence is clearly labelled.')
''')
    md('''## 6. Launch the Python website in a NEW TAB
The Streamlit server binds only to loopback. Colab supplies its authenticated port
proxy; no public tunnel or third-party tunnel account is used. Keep the runtime
connected. The UI itself is not displayed inside a notebook cell.
''')
    code('''from urllib.parse import urlparse
from IPython.display import display,Markdown
if 'final_ui_process' in globals() and final_ui_process.poll() is None:
    final_ui_process.terminate()
    final_ui_process.wait(timeout=10)
with socket.socket() as reserve:
    reserve.bind(('127.0.0.1',0));UI_PORT=reserve.getsockname()[1]
command=[sys.executable,'-m','streamlit','run',str(PROJECT_ROOT/'final_app.py'),
         '--server.address','127.0.0.1','--server.port',str(UI_PORT),
         '--server.headless','true','--browser.gatherUsageStats','false']
if IN_COLAB:
    from google.colab import output
    proxy_url=output.eval_js(f'google.colab.kernel.proxyPort({UI_PORT})')
    command += ['--browser.serverAddress',urlparse(proxy_url).hostname,'--browser.serverPort','443']
environment={**os.environ,'EARTH_ENGINE_PROJECT':EARTH_ENGINE_PROJECT}
ui_log=open('/tmp/canada_factory_mapper_ui.log','w')
final_ui_process=subprocess.Popen(command,cwd=PROJECT_ROOT,env=environment,
                                  stdout=ui_log,stderr=subprocess.STDOUT)
for attempt in range(60):
    if final_ui_process.poll() is not None:
        raise RuntimeError('UI process exited. Inspect /tmp/canada_factory_mapper_ui.log in this session.')
    try:
        with urlopen(f'http://127.0.0.1:{UI_PORT}/_stcore/health',timeout=2) as response:
            if response.read()==b'ok':break
    except Exception:time.sleep(.5)
else:raise RuntimeError('UI did not become ready within 30 seconds.')
if IN_COLAB:
    print('Click the link below to open the final Python tool in a new browser tab.')
    output.serve_kernel_port_as_window(UI_PORT,anchor_text='Open Canada Factory Mapper in a new tab')
else:
    print(f'Open the final website in a browser: http://127.0.0.1:{UI_PORT}/')
''')
    md('''## 7. Download the live case-study evidence
This ZIP contains the real images/proposals generated in section 5. No credentials
or temporary Earth Engine URLs are included. Download before the runtime expires.
''')
    code('''import shutil
case_dir=PROJECT_ROOT/'results/final_live_cases'
if LIVE_CASES_GENERATED and case_dir.exists():
    evidence_zip=shutil.make_archive('/content/factory_final_case_studies' if IN_COLAB else '/tmp/factory_final_case_studies','zip',case_dir)
    if IN_COLAB:files.download(evidence_zip)
    else:print(evidence_zip)
else:print('No new live cases were generated in this run. Included cases remain recorded evidence.')
''')
    md('''## Presentation and interpretation
Show filters, table/CSV/GeoJSON export, right-side assistant, actual GEE imagery,
model proposals and quality warnings. “View recorded test (not live)” is replay.
Inventory markers are not detections. A higher model score is not measured accuracy.
The final report documents limitations and case-study outcomes without inventing
ground truth, model training, independent validation or historical inventory data.
''')
    notebook={'cells':cells,'metadata':{'kernelspec':{'display_name':'Python 3','language':'python','name':'python3'},
        'colab':{'name':'Final_Delivery.ipynb','provenance':[]},'language_info':{'name':'python'}},'nbformat':4,'nbformat_minor':4}
    (ROOT/'notebooks/Final_Delivery.ipynb').write_text(json.dumps(notebook,indent=1)+'\n')
    print('Built Final_Delivery.ipynb; expected backend SHA-256',digest)


if __name__=='__main__':build()
