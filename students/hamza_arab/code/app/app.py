"""Colab-native, multi-source road-map viewer of official Canadian healthcare reference records.
No Gradio service. This code and the notebook copy share the same template.
"""
from __future__ import annotations
import html
import json
import math
from pathlib import Path
import pandas as pd
from IPython.display import HTML, display

DATA_PATHS=(Path('/content/odhf_facilities.csv'),Path('/content/odhf_hospitals.csv'),Path('odhf_facilities.csv'),Path('odhf_hospitals.csv'))


def load_facilities():
    path=next((p for p in DATA_PATHS if p.is_file()),None)
    if path is None:
        return pd.DataFrame(columns=['name','latitude','longitude','type','emergency_services','ownership']), 'Reference dataset unavailable. The data setup cell did not complete.'
    data=pd.read_csv(path,low_memory=False).fillna('')
    for field in ('name','latitude','longitude'):
        if field not in data:
            raise ValueError(f'Reference file is missing required column {field}: {path}')
    for optional in ('id','type','address','province','emergency_services','ownership'):
        if optional not in data: data[optional]=''
    data['latitude']=pd.to_numeric(data['latitude'],errors='coerce')
    data['longitude']=pd.to_numeric(data['longitude'],errors='coerce')
    data=data[data.latitude.between(41,84)&data.longitude.between(-142,-52)].copy()
    data['type']=data['type'].astype(str).str.strip().replace('','Unspecified')
    return data,f'{len(data):,} reference records from {path}'


def normalize_records(data):
    if len(data)>40000:raise ValueError('Unexpectedly large reference dataset')
    result=[]
    for _,r in data.iterrows():
        try:
            lat,lon=float(r['latitude']),float(r['longitude'])
            if not (math.isfinite(lat) and math.isfinite(lon) and 41<=lat<=84 and -142<=lon<=-52):continue
        except (ValueError,TypeError):continue
        def val(field):
            x=str(r.get(field,'') or '').strip()
            return '' if x.lower() in ('nan','none','null') else x[:280]
        result.append({'key':str(len(result)),'name':val('name') or 'Unnamed facility','lat':lat,'lon':lon,
          'type':val('type') or 'Unspecified','address':val('address'),'province':val('province'),
          'er':val('emergency_services'),'ownership':val('ownership')})
    return result



DEFAULT_AI_PROJECT_DIR = Path('/content/drive/MyDrive/OSS4008_Hospital_AI_Pilot')


def load_verified_model_predictions(project_dir=DEFAULT_AI_PROJECT_DIR):
    """Load only predictions from the real, evaluated checkpoint matching reviewed data.

    A missing model is a normal state. Synthetic predictor results and ODHF
    reference locations NEVER become green model markers.
    """
    import hashlib
    root=Path(project_dir)
    report_path=root/'detector'/'training_report.json'
    weights=root/'detector'/'hospital_best.pt'
    geojson_path=root/'predictions'/'trained_hospital_test_predictions.geojson'
    split_path=root/'hospital_yolo'/'site_split_manifest.csv'
    review_path=root/'review_manifest.csv'
    if not all(f.is_file() for f in [report_path,weights,geojson_path,split_path,review_path]):
        return [], 'No evaluated hospital AI predictions yet; reference map only.'
    def digest(file):
        h=hashlib.sha256()
        with file.open('rb') as stream:
            for chunk in iter(lambda:stream.read(1048576),b''):h.update(chunk)
        return h.hexdigest()
    try:
        report=json.loads(report_path.read_text(encoding='utf-8'))
        if (report.get('status')!='TRAINED_AND_EVALUATED' or
            report.get('weights_sha256')!=digest(weights) or
            report.get('split_manifest_sha256')!=digest(split_path) or
            report.get('source_manifest_sha256')!=digest(review_path)):
            return [], 'AI checkpoint or labels changed; predictions hidden pending re-evaluation.'
        geo=json.loads(geojson_path.read_text(encoding='utf-8'))
        if geo.get('type')!='FeatureCollection' or not isinstance(geo.get('features'),list):
            raise ValueError('Expected GeoJSON FeatureCollection')
        if len(geo['features'])>3000:
            raise ValueError('Prediction count exceeds map safety limit')
        output=[]
        for feature in geo['features']:
            if feature.get('geometry',{}).get('type')!='Point':
                raise ValueError('Only georeferenced detector Point features are supported')
            coords=feature['geometry'].get('coordinates')
            if not isinstance(coords,list) or len(coords)!=2:
                raise ValueError('Invalid geographic coordinates')
            lon,lat=map(float,coords)
            properties=feature.get('properties') or {}
            confidence=float(properties.get('confidence',float('nan')))
            if (not math.isfinite(lon) or not math.isfinite(lat) or not math.isfinite(confidence) or
                not (-142 <= lon <= -52 and 41 <= lat <= 84 and 0 <= confidence <= 1) or
                properties.get('method')!='trained_YOLO_hospital_building_detector' or
                properties.get('weights_sha256')!=report['weights_sha256']):
                raise ValueError('Prediction origin / coordinates / confidence not verified')
            output.append({'lat':lat,'lon':lon,'conf':confidence})
        return output, f'{len(output)} evaluated model detections available on the map.'
    except (OSError,ValueError,KeyError,TypeError) as e:
        return [], 'Unverified predictions suppressed: '+str(e)[:180]


def load_evaluated_model_summary(project_dir=DEFAULT_AI_PROJECT_DIR):
    """Read genuine held-out detector metrics only when model/dataset hashes match.

    Absence of training is an expected, honest status; no fictional numbers.
    These are object-detection metrics, not a hospital identification accuracy rate.
    """
    import hashlib
    root = Path(project_dir)
    report_file = root/'detector'/'training_report.json'
    weights = root/'detector'/'hospital_best.pt'
    split = root/'hospital_yolo'/'site_split_manifest.csv'
    manifest = root/'review_manifest.csv'
    missing = [x for x in (report_file, weights, split, manifest) if not x.is_file()]
    if missing:
        return {'ready': False, 'status': 'Not trained — review hospital roofs first',
                'metrics': None, 'test_sites': None}
    try:
        def digest(path):
            h = hashlib.sha256()
            with path.open('rb') as stream:
                for chunk in iter(lambda: stream.read(1048576), b''):
                    h.update(chunk)
            return h.hexdigest()
        report = json.loads(report_file.read_text(encoding='utf-8'))
        if (report.get('status') != 'TRAINED_AND_EVALUATED' or
            report.get('weights_sha256') != digest(weights) or
            report.get('split_manifest_sha256') != digest(split) or
            report.get('source_manifest_sha256') != digest(manifest)):
            raise ValueError('Checkpoint or reviewed dataset does not match the evaluation')
        values = report.get('test_metrics')
        required = ('precision','recall','mAP50','mAP50_95')
        if not isinstance(values,dict) or any(k not in values for k in required):
            raise ValueError('Held-out evaluation metrics not recorded')
        metrics = {k:float(values[k]) for k in required}
        if any(not math.isfinite(v) or not 0 <= v <= 1 for v in metrics.values()):
            raise ValueError('Invalid held-out metric value')
        splits = pd.read_csv(split, keep_default_na=False)
        if not {'split','site_id'}.issubset(splits.columns):
            raise ValueError('Test-site provenance is incomplete')
        count = int(splits.loc[splits['split'].eq('test'),'site_id'].nunique())
        if count < 1:
            raise ValueError('No independent test site found')
        return {'ready': True, 'status': 'Evaluated hospital-building detector',
                'metrics': metrics, 'test_sites': count,
                'scope': 'Held-out test sites; rooftop candidates only, not nationwide clinical-site accuracy'}
    except (OSError, ValueError, TypeError, KeyError, OverflowError) as exc:
        return {'ready': False, 'status': 'AI evaluation unavailable: '+str(exc)[:140],
                'metrics': None, 'test_sites': None}

def load_auto_footprints(data,root,matcher_sha256,reference_csv):
    """Load only existing, version-matched official selections; no geographic reprocessing."""
    import hashlib
    from pyproj import Geod
    from shapely.geometry import shape
    root=Path(root)
    def digest(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
    try:
        manifest=json.loads((root/'inventory.json').read_text())
        cache=json.loads((root/'official_trace_cache.json').read_text())
        sites={s['site_key']:s for s in manifest['sites']}
        if (not manifest.get('run_complete') or not matcher_sha256 or
            manifest['reference_csv_sha256']!=digest(reference_csv) or
            cache['inventory_sha256']!=digest(root/'inventory.json') or
            cache['matcher_sha256']!=matcher_sha256 or
            set(cache['sites'])!=set(sites)):
            raise ValueError('Official footprint cache does not match current source data')
        geod=Geod(ellps='WGS84'); index={}
        for key,s in sites.items():
            index.setdefault((round(float(s['latitude']),7),round(float(s['longitude']),7)),[]).append(key)
        features={}
        for key,r in cache['sites'].items():
            if r.get('status') not in ('CANDIDATE','REVIEW_CANDIDATE') or not r.get('selected') or not r.get('geometry'):continue
            g=shape(r['geometry'])
            if g.geom_type not in ('Polygon','MultiPolygon') or g.is_empty or not g.is_valid:continue
            features[key]={'geometry':r['geometry'],'status':r['status'],'site_key':key}
        by_record={}
        for r in normalize_records(data):
            if r['type'].strip().lower()!='hospital':continue
            near=index.get((round(r['lat'],7),round(r['lon'],7))) or sites.keys()
            ranked=sorted((abs(geod.inv(r['lon'],r['lat'],float(sites[k]['longitude']),float(sites[k]['latitude']))[2]),k) for k in near)
            if ranked and ranked[0][0]<=2 and ranked[0][1] in features:by_record[r['key']]=ranked[0][1]
        return {'ready':True,'by_record':by_record,'features':features}
    except (OSError,ValueError,KeyError,TypeError) as exc:
        return {'ready':False,'by_record':{},'features':{},'message':'Automatic outlines unavailable: '+str(exc)[:140]}


def build_dashboard_html(data,status=None,model_predictions=None,evaluation=None,auto_footprints=None):
    status=status or {'label':'Canadian healthcare reference data','message':''}
    payload=json.dumps(normalize_records(data),ensure_ascii=False,separators=(',',':'),allow_nan=False)
    source=json.dumps(status,ensure_ascii=False,separators=(',',':'))
    evaluation_json=json.dumps(evaluation or {'ready':False,'status':'AI detector not trained','metrics':None,'test_sites':None},ensure_ascii=False,separators=(',',':'),allow_nan=False)
    def safe_json(x):return x.replace('<','\\u003c').replace('>','\\u003e').replace('&','\\u0026')
    rendered=(UI_TEMPLATE.replace('__FACILITY_DATA_JSON__',safe_json(payload))
                         .replace('__DATASET_STATUS_JSON__',safe_json(source))
                         .replace('__MODEL_EVALUATION_JSON__',safe_json(evaluation_json))
                         .replace('__AUTO_FOOTPRINTS_JSON__',safe_json(json.dumps(auto_footprints or {'ready':False,'by_record':{},'features':{}},ensure_ascii=False,separators=(',',':'),allow_nan=False))))
    if model_predictions:
        # Preload only model-verified candidates into the existing green marker layer.
        signature='let importedPredictions=[];'
        if rendered.count(signature)!=1:
            raise RuntimeError('Map overlay integration signature changed; cannot preload safely')
        sanitized=[]
        for point in model_predictions:
            lat,lon,conf=float(point['lat']),float(point['lon']),float(point['conf'])
            if not all(math.isfinite(v) for v in (lat,lon,conf)) or not (-142<=lon<=-52 and 41<=lat<=84 and 0<=conf<=1):
                raise ValueError('Invalid AI prediction location/confidence')
            sanitized.append({'lat':lat,'lon':lon,'conf':conf})
        rendered=rendered.replace(signature,'let importedPredictions='+safe_json(json.dumps(sanitized,allow_nan=False,separators=(',',':')))+';',1)
    # UI owns Run AI/chat commands directly; do not inject handlers twice.
    return rendered


def launch_colab_dashboard(screen_margin_px=65,official_matcher_sha256=None):
    data,message=load_facilities()
    source_file=Path('/content/odhf_facilities.source.json') if Path('/content').exists() else Path('odhf_facilities.source.json')
    source={'label':'Statistics Canada references','message':message}
    if source_file.is_file():
        try:
            meta=json.loads(source_file.read_text())
            source['label']=meta.get('source_version','Statistics Canada references')
        except (OSError,ValueError):pass
    print('Dashboard source:',source['label'],'|',message)
    predictions, prediction_status=[], 'Legacy YOLO overlays disabled; saved U-Net used for explicit scans only.'
    evaluation={'ready':False,'status':'U-Net model not found','mask_available':False}
    print('AI overlay:', prediction_status)
    print('AI evaluation:', evaluation['status'])
    import os
    root=Path(os.environ.get('OSS4008_PROJECT_ROOT','/content/drive/MyDrive/carleton/Fourth Year/First Semester/Remote Sensing/Project'))/'03_Data'/'hospital_subsets_v2'
    auto=load_auto_footprints(data,root,official_matcher_sha256,Path('/content/odhf_facilities.csv'))
    output=build_dashboard_html(data,source,model_predictions=predictions,evaluation=evaluation,auto_footprints=auto)
    if 'evaluated model detections available' in prediction_status:
        output=output.replace(
            'Image-based hospital detection is planned, but no trained detector is connected.',
            'An Ontario-trained experimental hospital-building detector is connected for areas with approved imagery. Draw a small circle and type run AI to request new inference. Green markers are unverified model candidates, never confirmed hospital identity.')
    # Smaller screen margin => taller dashboard; 65px fits the approved Colab canvas.
    screen_margin_px = int(screen_margin_px)
    if not 40 <= screen_margin_px <= 240:
        raise ValueError("screen_margin_px must be between 40 and 240")
    markup=('<iframe title="Hospital Infrastructure Canada dashboard" '
            f'style="display:block;width:100%;height:1100px;min-height:560px;border:0;border-radius:10px" '
            'sandbox="allow-scripts allow-same-origin allow-forms allow-popups allow-popups-to-escape-sandbox" '
            'referrerpolicy="strict-origin-when-cross-origin" srcdoc="'+html.escape(output,quote=True)+'"></iframe>')
    import warnings
    with warnings.catch_warnings():
        warnings.filterwarnings('ignore',message='Consider using IPython.display.IFrame instead',category=UserWarning)
        display(HTML(markup))
    return {'records_loaded':len(data),'data_source':source['label'],'ui':'Notebook-native Leaflet (no Gradio)'}

UI_TEMPLATE = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8"/>
<meta name="viewport" content="width=device-width, initial-scale=1"/>
<meta name="referrer" content="strict-origin-when-cross-origin"/>
<title>Hospital Infrastructure Canada</title>
<link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css"/>
<link rel="stylesheet" href="https://unpkg.com/leaflet.markercluster@1.5.3/dist/MarkerCluster.css"/>
<link rel="stylesheet" href="https://unpkg.com/leaflet.markercluster@1.5.3/dist/MarkerCluster.Default.css"/>
<link rel="stylesheet" href="https://unpkg.com/leaflet-draw@1.0.4/dist/leaflet.draw.css"/>
<link rel="stylesheet" href="https://unpkg.com/maplibre-gl@5.9.0/dist/maplibre-gl.css"/>
<style>

:root{font-family:system-ui,-apple-system,'Segoe UI',sans-serif;color:#203248;background:#f4f7fb;font-size:13px}
*{box-sizing:border-box}
html,body{margin:0;min-height:100%;overflow-x:hidden}
body{background:#f8fafc}
button,input,select{font:inherit}
button{cursor:pointer}
.page{width:100%;height:var(--dashboard-height,1100px);min-height:560px;display:flex;flex-direction:column;padding:12px 14px;gap:9px;background:#f8fafc}
.header{display:flex;justify-content:space-between;align-items:center;gap:8px;flex:0 0 auto;min-height:33px}
.display-controls{display:flex;gap:8px 14px;align-items:center;flex-wrap:wrap;justify-content:flex-start;padding:9px 10px}.display-controls label{margin:0;display:flex;align-items:center;gap:4px;white-space:nowrap}.display-controls input[type=range]{width:76px;height:18px;padding:0}.display-controls select{width:55px;height:24px;padding:0 3px}.header{flex-wrap:wrap}.map-footer{flex-wrap:wrap}
.header-title{font-size:18px;font-weight:750;line-height:1.15;letter-spacing:-.25px}
.subtitle,.muted{font-size:10px;color:#657387}
.header-actions{display:flex;align-items:center;gap:8px;flex-wrap:wrap}.header-actions a{text-decoration:none}.layer-dot{display:inline-block;width:9px;height:9px;border:1px solid #0002;border-radius:50%;flex:0 0 9px}.layer-dots{display:inline-flex;align-items:center;gap:3px;flex:0 0 auto}.tag{border:1px solid #dce3ea;border-radius:14px;color:#5b6980;font-size:10px;padding:4px 8px;white-space:nowrap}
.main{order:1;flex:1;min-height:365px;display:grid;grid-template-columns:minmax(0,var(--map-share,2.3333333333fr)) minmax(255px,1fr);gap:12px}
.panel{min-width:0;min-height:0;border:1px solid #dce3ea;border-radius:11px;overflow:hidden;background:#fff}
.main>.panel:first-child{display:flex;flex-direction:column}
.searchbar,.toolbar{display:flex;align-items:center;gap:6px;padding:6px 8px;border-bottom:1px solid #e2e7ed;flex:0 0 auto}
.searchbar input{flex:1;min-width:0}
input,select{border:1px solid #d9e1e8;border-radius:6px;background:#fff;color:#253449;padding:0 8px;height:30px;width:100%;font-size:11px}
.btn{border:1px solid #d9e1e8;border-radius:6px;padding:6px 8px;background:#f6f8fa;color:#2c415a;font-weight:650;font-size:10px;white-space:nowrap}
.btn:hover{background:#eaf1ff}.btn.blue{background:#295fd8;color:#fff;border-color:#295fd8}.btn.active{background:#e0eafb;color:#1f56c2;border-color:#6792f0}
.toolbar{min-height:37px;flex-wrap:wrap}.bottom-toolbar{border-top:1px solid #e2e7ed;border-bottom:1px solid #e2e7ed;background:#fbfcfe}.toolbar .selection{font-size:10px;color:#245ab6;font-weight:650;margin-left:auto}
#map{position:relative;flex:1 1 auto;min-height:255px;width:100%;background:#eaf0e8;z-index:1}
.map-footer{display:flex;justify-content:space-between;align-items:center;gap:10px;padding:6px 8px;color:#69768b;font-size:10px;flex:0 0 auto;min-height:28px}
.assistant{display:flex;flex-direction:column;height:100%}
.assistant-title{flex:0 0 auto;min-height:39px;padding:6px 9px;border-bottom:1px solid #e2e7ed;display:flex;align-items:center;justify-content:space-between;gap:8px}.assistant-title strong{font-size:12px}
.assistant-body{flex:1;min-height:0;overflow:auto;padding:8px;display:flex;flex-direction:column;gap:8px;background:#fff}
.msg{max-width:94%;font-size:11px;line-height:1.45;padding:8px;border:1px solid #e0e6ef;border-radius:9px 9px 9px 3px;background:#f7f9fc;white-space:pre-wrap}
.msg.user{align-self:flex-end;background:#e8efff;color:#274271;border-color:#cbd9f7;border-radius:9px 9px 3px 9px}
 .nav-result-list{margin-top:7px;display:flex;flex-direction:column;gap:5px}.nav-result{display:flex;align-items:center;justify-content:space-between;gap:8px;border-top:1px solid #dee5ec;padding-top:5px}.nav-result span{min-width:0;flex:1}.nav-result button{flex:0 0 auto}
.prompts{display:flex;flex-direction:column;gap:5px;margin-top:7px}.prompts button{border:1px solid #dce3ea;border-radius:6px;background:#fff;color:#374c66;font-size:10px;padding:6px;text-align:left}
.ask{display:flex;gap:5px;padding:6px;border-top:1px solid #e2e7ed;flex:0 0 auto}.ask input{min-width:0;flex:1}.ask button{border:0;background:#295fd8;color:#fff;border-radius:6px;padding:0 12px}
.ask button:disabled{opacity:.85;cursor:wait}.chat-spinner{display:inline-block;width:13px;height:13px;border:2px solid #ffffff70;border-top-color:#fff;border-radius:50%;animation:chatspin .8s linear infinite;vertical-align:middle}@keyframes chatspin{to{transform:rotate(360deg)}}.chat-status{font-size:10px;color:#52647a;padding:0 8px 4px}.chat-status[hidden]{display:none}
.settings-band{order:2;display:grid;grid-template-columns:minmax(0,1.25fr) minmax(0,1fr);gap:9px;flex:0 0 auto}.filters,.accessibility{border:1px solid #dce3ea;border-radius:10px;overflow:visible;background:#fff;flex:0 0 auto}
.heading{padding:5px 9px;display:flex;justify-content:space-between;align-items:center;gap:8px;border-bottom:1px solid #e2e7ed}.heading strong{font-size:11px}
.filter-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:8px;padding:6px 9px}
label{display:block;font-weight:650;font-size:10px;color:#657387;margin-bottom:4px}select:disabled{opacity:.48;cursor:not-allowed}
.filter-foot{display:flex;gap:9px;align-items:center;flex-wrap:wrap;padding:0 9px 5px}
.ai-state{font-size:10px;color:#50617b;font-weight:600}.ai-state.ready{color:#167b56}.filter-foot label{color:#364d68;display:flex;align-items:center;gap:5px;margin:0;font-weight:500;font-size:10px}.filter-foot input[type=checkbox]{width:13px;height:13px;accent-color:#295fd8}.filter-foot .muted{flex:1;font-size:9px}
.advanced{padding:4px 8px;border-top:1px solid #eef1f4}.advanced summary{cursor:pointer;color:#445d7c;font-size:10px;font-weight:600}.advanced input{margin-top:7px;padding:7px;height:auto}
#result-rows,.results{display:none!important}
.notice{order:3;flex:0 0 auto;font-size:10px;color:#596a83;margin:0;padding:1px 3px;max-height:22px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.notice.error{color:#aa3333}
.pin{display:block;width:15px;height:15px;border:2px solid #fff;border-radius:50%;background:#cf4949;box-shadow:0 1px 5px #0005}.ref-cluster{width:34px;height:34px;border-radius:50%;background:rgba(207,73,73,.92);border:2px solid #fff;color:#fff;display:flex;align-items:center;justify-content:center;font:700 12px/1 system-ui,Segoe UI,Arial,sans-serif;box-shadow:0 2px 7px #0004}.cluster-icon{background:transparent;border:0}
.leaflet-popup-content{font-size:12px;line-height:1.5}.leaflet-control-attribution{font-size:9px!important}
@media(max-width:1050px){.settings-band{grid-template-columns:1fr}}
@media(max-width:740px){html,body{overflow:auto;height:auto}.page{height:var(--dashboard-height,1100px);min-height:700px}.main{grid-template-columns:1fr;min-height:590px}.main>.panel:first-child{min-height:350px}#map{min-height:255px}.assistant{height:230px}.filter-grid{grid-template-columns:repeat(2,minmax(0,1fr))}.toolbar .selection{margin-left:0}}

/* The standalone tab can use a compact height; the inline map keeps its original minimum. */
@media(min-width:1051px){body.standalone.compact .page{min-height:380px;padding:6px 8px;gap:5px}body.standalone.compact .main{min-height:145px;gap:8px}body.standalone.compact #map{min-height:65px}body.standalone.compact .header{min-height:28px}body.standalone.compact .searchbar,body.standalone.compact .toolbar{padding:3px 6px}body.standalone.compact .map-footer{min-height:20px;padding:3px 6px}body.standalone.compact .filter-grid{padding:3px 7px}body.standalone.compact .filter-foot{padding-bottom:3px}body.standalone.compact .heading{padding:3px 7px}}
</style>
</head>
<body>
<div class="page">
<div class="header">
 <div><div class="header-title">Hospital Infrastructure Canada</div><div class="subtitle">Remote sensing · Facility explorer · OSS 4008</div></div>
 <div class="header-actions"><a class="btn" href="https://drive.google.com/file/d/1ZcNVsCi3KxmogXM7YpsP8NwiKZ80cBkV/view" target="_blank" rel="noopener noreferrer" title="Open the illustrated user guide (PDF)">User guide</a><span class="tag">Interactive research map</span></div>
</div>
<div class="main">
 <section class="panel">
  <form class="searchbar" id="search-form"><span aria-hidden="true">⌕</span><input id="search" aria-label="Search Canadian city" value="Ottawa" placeholder="Search any Canadian city or town"/><button class="btn blue" type="submit" id="search-btn">Search</button></form>

  <div id="map" aria-label="Interactive map showing Statistics Canada reference healthcare facilities"></div>
  <div class="toolbar bottom-toolbar" aria-label="Map actions"><button class="btn" id="draw-circle" type="button">◯ Draw circle</button><button class="btn" id="clear-area" type="button">Clear selection</button><button class="btn" id="reset-view" type="button">⌖ Reset view</button><button class="btn blue" id="run-ai" type="button" title="Find hospitals in the selected city area and analyze available hospital-site imagery">✦ Run AI</button><button class="btn" id="image-only" type="button" title="Independent image-only research test, 20–500 m radius where imagery is available">Image-only test</button><span class="selection" id="selection">25 km study radius</span></div>
  <div class="map-footer"><span><span id="location-label">Ottawa, Ontario</span> · <span id="map-provider">Loading map…</span></span><span id="location-count">Loading references…</span><span id="highlight-status" role="status" aria-live="polite"></span></div>
 </section>
 <section class="panel assistant">
  <div class="assistant-title"><div><strong>✦ Map assistant</strong><div class="subtitle">Hospital map expert · reference-grounded answers</div></div><span class="tag">Grounded references + optional local AI</span></div>
  <div class="assistant-body" id="messages"><div class="msg">Search a city or draw a circle to explore Canadian healthcare facilities. I can help navigate the map and count known reference sites.<div class="prompts"><button data-prompt="Show hospitals in Ottawa" type="button">Show hospitals in Ottawa</button><button data-prompt="How many facilities are in my selected area?" type="button">Count selected facilities</button><button data-prompt="Can AI identify hospitals from satellite images?" type="button">Explain AI detection</button></div></div></div>
  <div class="chat-status" id="chat-status" role="status" aria-live="polite" hidden>Thinking…</div><form class="ask" id="chat-form"><input id="question" placeholder="Ask about a hospital or selected area…" aria-label="Ask map assistant"/><button id="chat-send" type="submit" aria-label="Send message">➤</button></form>
 </section>
</div>
<div class="settings-band">
<section class="filters">
 <div class="heading"><strong>Filters &amp; map layers</strong><span class="muted" id="data-state">Source: waiting for data</span></div>
 <div class="filter-grid">
  <div><label for="facility-type">Facility type</label><select id="facility-type"><option value="all">All facility types</option></select></div>
  <div><label for="study-radius">Area radius</label><select id="study-radius"><option value="5">5 km</option><option value="10">10 km</option><option selected value="25">25 km</option><option value="50">50 km</option><option value="100">100 km</option></select></div>
 </div>
 <div class="filter-foot"><label title="Red: recorded location or grouped pins. Gold: mapped candidate building footprint; dashed gold means lower confidence."><input type="checkbox" checked id="show-refs"/><span class="layer-dots" aria-hidden="true"><span class="layer-dot" style="background:#cf4949"></span><span class="layer-dot" style="background:#e9ad25"></span></span> Known facilities</label><label title="Green: AI prediction matched a reference footprint. Purple dashed: eligible reference missed by AI. Run AI to generate predictions."><input type="checkbox" id="show-pred"/><span class="layer-dots" aria-hidden="true"><span class="layer-dot" style="background:#00b77b"></span><span class="layer-dot" style="background:#a04dd3"></span></span> AI predicted boundaries <span id="ai-count">(0)</span></label><label title="Orange: unmatched prediction (possible error). Grey: unscored or uncertain prediction. Requires the AI layer."><input type="checkbox" id="show-errors"/><span class="layer-dots" aria-hidden="true"><span class="layer-dot" style="background:#e58920"></span><span class="layer-dot" style="background:#9b8c7a"></span></span> Show unmatched / uncertain predictions</label><span class="ai-state" id="ai-state">AI not trained</span><button class="btn" id="reset-filters">Reset filters</button></div>

</section>
<section class="accessibility" aria-label="Accessibility and display">
 <div class="heading"><strong>Accessibility &amp; display</strong></div>
 <div class="display-controls"><label>Height <input id="display-height" type="range" min="560" max="1200" step="20" value="1100"/><span id="height-value">1100 px</span></label><label>Map width <input id="map-width" type="range" min="55" max="80" step="5" value="70"/><span id="width-value">70%</span></label><label>Trace zoom <select id="outline-zoom"><option>15</option><option selected>16</option><option>17</option><option>18</option></select></label><button class="btn" id="reset-display" type="button">Reset size</button></div>
</section>
</div>
<div hidden id="results-count"></div><div hidden id="area-description"></div><div hidden id="result-rows"></div>
<div class="notice" id="source-note">Red = reference location · Gold = official footprint candidate (dashed = lower confidence).</div>
<script type="application/json" id="facility-data">__FACILITY_DATA_JSON__</script><script type="application/json" id="dataset-status">__DATASET_STATUS_JSON__</script><script type="application/json" id="model-evaluation">__MODEL_EVALUATION_JSON__</script><script type="application/json" id="auto-footprints">__AUTO_FOOTPRINTS_JSON__</script>
<script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
<script src="https://unpkg.com/leaflet.markercluster@1.5.3/dist/leaflet.markercluster.js"></script>
<script src="https://unpkg.com/leaflet-draw@1.0.4/dist/leaflet.draw.js"></script>
<script src="https://unpkg.com/maplibre-gl@5.9.0/dist/maplibre-gl.js"></script>
<script src="https://unpkg.com/@maplibre/maplibre-gl-leaflet@0.1.4/leaflet-maplibre-gl.js"></script>
<script>
(function(){'use strict';
 const $=id=>document.getElementById(id);
 const records=JSON.parse($('facility-data').textContent);
 const datasetStatus=JSON.parse($('dataset-status').textContent);
 const evaluation=JSON.parse($('model-evaluation').textContent);
 const autoFootprints=JSON.parse($('auto-footprints').textContent);
 let experimentalReady=Boolean(evaluation.mask_available); let lastScan=null;
 let selectedFacilityKey=null;let chatScope=null;let chatBusy=false;
 const centerFallback={lat:45.4215,lon:-75.6972,name:'Ottawa, Ontario'};
 const commonCities={ottawa:[45.4215,-75.6972,'Ottawa, Ontario'],halifax:[44.6488,-63.5752,'Halifax, Nova Scotia'],toronto:[43.6532,-79.3832,'Toronto, Ontario'],vancouver:[49.2827,-123.1207,'Vancouver, British Columbia'],montreal:[45.5017,-73.5673,'Montréal, Quebec'],calgary:[51.0447,-114.0719,'Calgary, Alberta'],edmonton:[53.5461,-113.4938,'Edmonton, Alberta'],winnipeg:[49.8951,-97.1384,'Winnipeg, Manitoba']};
 let city={...centerFallback};let selectedCircle=null;let selected=[];let importedPredictions=[];let drawing=false;let busy=false;
 const typeSelect=$('facility-type');
 if(!window.L){$('map').textContent='Map tiles could not load. Check network access to the Leaflet CDN.';return;}
 const map=L.map('map',{zoomControl:false,scrollWheelZoom:true,preferCanvas:true}).setView([city.lat,city.lon],11);
 L.control.zoom({position:'topright'}).addTo(map);
 // OpenFreeMap is a keyless vector basemap. Leaflet keeps markers and drawing on top.
 // Use live raster fallbacks when the MapLibre bridge, vector service or WebGL fails.
 const esriStreets=L.tileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/World_Street_Map/MapServer/tile/{z}/{y}/{x}',{maxZoom:19,attribution:'Basemap © Esri, HERE, Garmin, OpenStreetMap contributors'});
 const esriImagery=L.tileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}',{maxZoom:19,attribution:'Imagery © Esri, Vantor, Earthstar Geographics, GIS User Community'});
 const osm=L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png',{maxZoom:19,attribution:'© OpenStreetMap contributors'});
 let vector=null;
 try {if(window.maplibregl && L.maplibreGL && maplibregl.supported()) vector=L.maplibreGL({style:'https://tiles.openfreemap.org/styles/liberty',interactive:false});}
 catch(err){console.warn('Vector basemap unsupported:',err);}
 const providerOptions=vector?{'Streets · OpenFreeMap':vector,'Satellite · Esri':esriImagery,'Streets · Esri (legacy)':esriStreets,'Streets · OpenStreetMap':osm}
   :{'Satellite · Esri':esriImagery,'Streets · Esri (legacy)':esriStreets,'Streets · OpenStreetMap':osm};
 const providers=[...Object.entries(providerOptions)];
 let currentBase=null,baseReady=false,baseChoice=0;
 const failures=new Map();
 function activateBase(index, explanation='') {
   if(index>=providers.length){$('map-provider').textContent='Map background unavailable — check internet/CDN access';return;}
   baseChoice=index;
   const [name,layer]=providers[index];
   if(currentBase && map.hasLayer(currentBase)){map.removeLayer(currentBase);}
   currentBase=layer; baseReady=false;
   $('map-provider').textContent=(explanation?explanation+' · ':'')+'Loading '+name;
   try{layer.addTo(map);}catch(err){console.warn('Map layer unavailable',name,err);activateBase(index+1,'Fallback');}
 }
 for(const [i,p] of providers.entries()) {
   const [name,layer]=p;
   if(layer instanceof L.TileLayer){
     layer.on('tileload',()=>{if(currentBase===layer){baseReady=true;$('map-provider').textContent=name;}});
     layer.on('tileerror',()=>{if(currentBase!==layer||baseReady)return;
        const count=(failures.get(name)||0)+1;failures.set(name,count);
        if(count>=3)activateBase(i+1,'Map source blocked');
     });
   }
 }
 activateBase(0);
 if(vector){
   try {const ml=vector.getMaplibreMap();
       ml.on('load',()=>{if(currentBase===vector){baseReady=true;$('map-provider').textContent='Streets · OpenFreeMap';}});
       ml.on('error',(event)=>{if(currentBase===vector && !baseReady){console.warn('OpenFreeMap load error',event);activateBase(1,'Fallback');}});
   } catch(err) {activateBase(1,'Fallback');}
   // If a vector style silently fails to load, switch to a real raster map.
   setTimeout(()=>{if(currentBase===vector && !baseReady)activateBase(1,'Fallback');},9000);
 }
 // Leaflet layer selector permits users to choose streets or satellite imagery.
 L.control.layers(providerOptions,null,{position:'bottomright',collapsed:true}).addTo(map);
 map.on('baselayerchange',(event)=>{
   const index=providers.findIndex(([name,layer])=>layer===event.layer);
   if(index>=0){currentBase=event.layer;baseChoice=index;baseReady=false;failures.set(providers[index][0],0);$('map-provider').textContent='Loading '+providers[index][0];}
 });
 const studyCircle=L.circle([city.lat,city.lon],{radius:25000,color:'#2563db',weight:1.7,fillColor:'#2563db',fillOpacity:.045,dashArray:'6 4'}).addTo(map);
 const drawnGroup=L.featureGroup().addTo(map);
 const cluster=(L.markerClusterGroup?L.markerClusterGroup({chunkedLoading:true,showCoverageOnHover:false,maxClusterRadius:45,
   iconCreateFunction(group){return L.divIcon({html:'<div class="ref-cluster"><span>'+group.getChildCount()+'</span></div>',className:'cluster-icon',iconSize:[34,34]});}
 }):L.layerGroup()).addTo(map);
 const predictionLayer=L.layerGroup().addTo(map);
 const automaticFootprintLayer=L.featureGroup().addTo(map);
 const mappedFootprintLayer=L.featureGroup().addTo(map);
 const AUTO_HIGHLIGHT_RADIUS=250, AUTO_HIGHLIGHT_MIN_AREA=500;
 function closeScale(){return map.getZoom()>=Number($('outline-zoom').value||16);}
 let lastOutlineMode=null;
 function applyDisplaySize(){
   const height=Number($('display-height').value),width=Number($('map-width').value);
   document.body.classList.toggle('compact',height<560);
   $('height-value').textContent=height+' px';$('width-value').textContent=width+'%';
   // Set the dashboard itself as well as the optional Colab iframe.
   document.documentElement.style.setProperty('--dashboard-height',height+'px');
   document.documentElement.style.setProperty('--map-share',(width/(100-width))+'fr');
   try{if(window.frameElement){window.frameElement.style.height=height+'px';const host=window.parent;host.google?.colab?.output?.setIframeHeight?.(height+8,true,{maxHeight:1600});}}catch(e){console.warn('Colab output sizing:',e);}
   requestAnimationFrame(()=>map.invalidateSize());
 }
 $('display-height').oninput=applyDisplaySize;$('map-width').oninput=applyDisplaySize;
 $('outline-zoom').onchange=()=>{clearHighlight();renderKnownLayers();};
 $('reset-display').onclick=()=>{$('display-height').value=$('display-height').defaultValue;$('map-width').value='70';$('outline-zoom').value='16';applyDisplaySize();clearHighlight();renderKnownLayers();};
 const availableTypes=Array.from(new Set(records.map(r=>r.type||'Unspecified'))).sort((a,b)=>a.localeCompare(b));
 for(const type of availableTypes){const opt=document.createElement('option');opt.value=type;opt.textContent=type;typeSelect.appendChild(opt);}
 const defaultHospital=availableTypes.find(t=>/^hospitals?$/i.test(t.trim()));
 if(defaultHospital)typeSelect.value=defaultHospital;
 function esc(value){const span=document.createElement('span');span.textContent=String(value??'');return span.innerHTML;}
 const icon=()=>L.divIcon({className:'',html:'<span class="pin"></span>',iconSize:[18,18],iconAnchor:[9,9]});
 // Group only plausible same-site records, never delete raw source rows.
 const isHospital=r=>/^hospitals?$/i.test((r.type||'').trim());
 function addressKey(address){
   const tokens=String(address||'').normalize('NFD').replace(/[\u0300-\u036f]/g,'').toLowerCase().match(/[a-z0-9]+/g)||[];
   const number=tokens.find(t=>/^\d+[a-z]?$/.test(t));
   if(!number)return '';
   const aliases={street:'st',avenue:'ave',road:'rd',boulevard:'blvd',drive:'dr',rue:'st',chemin:'rd',avenue:'ave'};
   const rest=tokens.filter(t=>t!==number).map(t=>aliases[t]||t).sort();
   return rest.length?number+' '+rest.join(' '):'';
 }
 function groupSites(rows,distance){
   const groups=[];
   const ordered=[...rows].sort((a,b)=>Number(isHospital(b))-Number(isHospital(a))||String(a.key).localeCompare(String(b.key),undefined,{numeric:true}));
   for(const r of ordered){
     const addr=addressKey(r.address);
     const group=groups.find(g=>{
       const a=g.primary, d=distance([r.lat,r.lon],[a.lat,a.lon]);
       if(r.province&&a.province&&r.province!==a.province)return false;
       const other=addressKey(a.address);
       return (addr&&other&&addr===other&&d<=180)|| (d<=8&&(!addr||!other||addr===other));
     });
     if(group)group.members.push(r);else groups.push({primary:r,members:[r]});
   }
   return groups;
 }
 let highlightRequest=0,hiddenManualMarker=null,hiddenAutoOutline=null;
 function clearHighlight(){highlightRequest++;mappedFootprintLayer.clearLayers();if(hiddenManualMarker){if($('show-refs').checked)cluster.addLayer(hiddenManualMarker);hiddenManualMarker=null;}if(hiddenAutoOutline){if($('show-refs').checked)automaticFootprintLayer.addLayer(hiddenAutoOutline);hiddenAutoOutline=null;}$('highlight-status').textContent='';}
 function cachedFeature(group){
   const hits=group.members.filter(isHospital).map(r=>autoFootprints.features[autoFootprints.by_record[r.key]]).filter(Boolean);
   return hits.find(f=>f.status==='CANDIDATE')||hits[0]||null;
 }
 function outlineStyle(review){return {color:'#e9ad25',weight:3,opacity:1,fillColor:'#facc15',fillOpacity:.25,...(review?{dashArray:'6 5'}:{})};}
 function addAutomaticOutline(group,f){
   const review=f.status==='REVIEW_CANDIDATE';
   const layer=L.geoJSON(f.geometry,{style:outlineStyle(review)}).addTo(automaticFootprintLayer);
   const note=document.createElement('span');note.textContent=group.primary.name+' · '+(review?'Lower-confidence candidate':'Official footprint candidate')+' · Unverified';
   layer.bindTooltip(note);layer.bindPopup(()=>popupContent(group),{autoPan:false,maxHeight:250});
   layer.on('click',()=>{selectedFacilityKey=group.primary.key;});
   return layer;
 }
 function renderHighlightedFeature(feature,data,title,lat,lon){
   const props=feature.properties||{},source=String(data?.source||'Official Canadian building and road data');
   const review=props.status==='REVIEW_CANDIDATE';
   const note=document.createElement('span');note.textContent=(review?'Lower-confidence candidate':'Building footprint candidate')+' · '+source+' · '+(data.scope==='area'?'Nearby building, not verified hospital':'Not verified hospital roof');
   const layer=L.geoJSON(feature.geometry,{style:outlineStyle(review)});
   layer.bindTooltip(note);
   const bounds=layer.getBounds();if(bounds.isValid()){map.fitBounds(bounds.extend([lat,lon]),{maxZoom:18,padding:[35,35],animate:false});if(!closeScale())map.setView(bounds.getCenter(),Number($('outline-zoom').value),{animate:false});}layer.addTo(mappedFootprintLayer);
   $('highlight-status').textContent=review?'Lower-confidence outline (unverified)':'Official footprint candidate (unverified)';
   return {source,props,layer};
 }
 async function autoHighlightReference(key){return showMappedFootprint({key:String(key),radius_m:AUTO_HIGHLIGHT_RADIUS,minimum_area_m2:AUTO_HIGHLIGHT_MIN_AREA,automatic:true},{silent:true});}
 function activeArea(){if(selectedCircle)return {center:selectedCircle.getLatLng(),radius:selectedCircle.getRadius()};return {center:L.latLng(city.lat,city.lon),radius:Number($('study-radius').value)*1000};}
 function getMatches(){const a=activeArea();const kind=typeSelect.value;
 return records.filter(r=>Number.isFinite(r.lat)&&Number.isFinite(r.lon)&&(chatScope?chatScope.keys.has(r.key):map.distance(a.center,[r.lat,r.lon])<=a.radius)&&
 (kind==='all'||r.type===kind))
 .map(r=>({...r,dist:map.distance(a.center,[r.lat,r.lon])/1000})).sort((a,b)=>a.dist-b.dist);
 }
 function updateAreaOverlay(){if(chatScope&&chatScope.boundary){map.removeLayer(studyCircle);$('selection').textContent='Chat: '+chatScope.label;return;}if(selectedCircle){map.removeLayer(studyCircle);$('selection').textContent='Drawn circle: '+(selectedCircle.getRadius()/1000).toFixed(1)+' km';}
 else {const a=activeArea();studyCircle.setLatLng(a.center).setRadius(a.radius);if(!map.hasLayer(studyCircle))studyCircle.addTo(map);$('selection').textContent=Number($('study-radius').value)+' km study radius';}}
 function popupContent(group){
   const r=group.primary,div=document.createElement('div');
   div.innerHTML='<strong>'+esc(r.name)+'</strong><div>'+esc(r.address||'Address not listed')+'</div><div style="margin-top:5px;font-size:11px">'+group.members.length+' reference record(s) at this location</div>';
   for(const member of group.members){
     const line=document.createElement('div');line.style.cssText='border-top:1px solid #e2e7ed;padding-top:5px;margin-top:5px';
     const label=document.createElement('div');label.textContent=member.name+' · '+member.type;line.appendChild(label);
     const ask=document.createElement('button');ask.type='button';ask.className='btn';ask.textContent='Ask about this facility';
     ask.onclick=()=>{if(chatBusy)return;selectedFacilityKey=member.key;map.closePopup();answer('What services does this facility offer?',true);};line.appendChild(ask);div.appendChild(line);
   }
   const note=document.createElement('div');note.style.cssText='font-size:10px;color:#777;margin-top:5px';note.textContent='Statistics Canada records grouped by address/location; not AI detections.';div.appendChild(note);
   return div;
 }
 const markersById=new Map();
 function focusSite(r){
   const entry=markersById.get(r.key),primary=entry?.group.primary||r;
   // Navigation within the same study area keeps the completed AI layer visible.
   selectedFacilityKey=r.key;renderPredictions();clearHighlight();
   const f=entry&&cachedFeature(entry.group);
   const targetZoom=Math.max(17,Number($('outline-zoom').value||16));
   if(f){const bounds=L.geoJSON(f.geometry).getBounds();if(bounds.isValid())map.setView(bounds.getCenter(),targetZoom,{animate:false});else map.setView([primary.lat,primary.lon],targetZoom,{animate:false});}
   else map.setView([primary.lat,primary.lon],targetZoom,{animate:false});
   if(lastOutlineMode!==closeScale())renderKnownLayers();
   const current=markersById.get(r.key);
   if(current?.outline){const bounds=current.outline.getBounds();map.openPopup(popupContent(current.group),bounds.getCenter(),{autoPan:false,maxHeight:250});return;}
   if(current?.marker){if(cluster.zoomToShowLayer)cluster.zoomToShowLayer(current.marker,()=>current.marker.openPopup());else current.marker.openPopup();}
   // If cache is unavailable rather than a known unmatched site, keep existing manual fallback.
   if(!autoFootprints.ready&&(isHospital(r)||isHospital(primary)))autoHighlightReference(isHospital(r)?r.key:primary.key);
 }
 function locate(r){focusSite(r);}
 function navigateToReference(key){
   const target=records.find(x=>x.key===String(key)&&isHospital(x));
   if(!target){addChat('This hospital reference is not available in the current dataset.');return;}
   // Preserve the entire current search, including other visible facilities.
   if(!markersById.has(target.key)){
     chatScope=null;city={lat:target.lat,lon:target.lon,name:target.name};selectedCircle=null;drawnGroup.clearLayers();
     $('show-refs').checked=true;typeSelect.value=defaultHospital||'all';$('study-radius').value='5';$('search').value=target.name;refresh();
   }
   focusSite(target);addChat('Map moved to '+target.name+'. Looking for its building outline.');
 }
 async function showMappedFootprint(request,options={}){
   const silent=!!options.silent, radius=Number(request?.radius_m), minArea=Number(request.minimum_area_m2||AUTO_HIGHLIGHT_MIN_AREA);
   if(!Number.isFinite(radius)||radius<20||radius>350||!Number.isFinite(minArea)||minArea<200||minArea>5000){if(!silent)addChat('Choose a 20–350 m search radius and 200–5000 m² minimum area.');return;}
   const ref=request.key!==undefined?records.find(x=>x.key===String(request.key)&&isHospital(x)):null;
   if(request.key!==undefined&&!ref){if(!silent)addChat('Select an official hospital reference.');return;}
   const lat=ref?.lat??Number(request.lat),lon=ref?.lon??Number(request.lon),title=ref?.name||'selected area';
   if(!Number.isFinite(lat)||!Number.isFinite(lon)||lat<41||lat>84||lon< -142||lon> -52)return;
   clearHighlight();const ticket=highlightRequest;$('highlight-status').textContent='Finding building…';
   const unavailable=(message)=>{if(ticket!==highlightRequest)return;const note=String(message||'No reliable building outline available.');$('highlight-status').textContent=note;if(!silent)addChat(note);};
   let kernel=null;try{kernel=window.google?.colab?.kernel||window.parent?.google?.colab?.kernel||null;}catch(e){kernel=window.google?.colab?.kernel||null;}
   if(!kernel||typeof kernel.invokeFunction!=='function'){unavailable('Tracing requires the active Colab runtime.');return;}
   try{
     const [args,kwargs]=hostArgumentEnvelope(kernel,{...request,minimum_area_m2:minArea,mode:'nearby'});
     const raw=await kernel.invokeFunction('oss4008.hospital_footprint',args,kwargs);
     if(ticket!==highlightRequest)return;
     const data=raw?.data?.['application/json'];const chosen=data?.ok&&Array.isArray(data.features)?data.features[0]:null;
     if(!chosen||!['Polygon','MultiPolygon'].includes(chosen.geometry?.type)){unavailable(data?.message||data?.error||'No reliable building outline available.');return;}
     const rendered=renderHighlightedFeature(chosen,data,title,lat,lon);
     const entry=ref&&markersById.get(ref.key);
     if(entry?.marker&&cluster.hasLayer(entry.marker)){
       hiddenManualMarker=entry.marker;cluster.removeLayer(entry.marker);
     }
     if(entry?.outline&&automaticFootprintLayer.hasLayer(entry.outline)){hiddenAutoOutline=entry.outline;automaticFootprintLayer.removeLayer(entry.outline);}
     if(entry)rendered.layer.bindPopup(()=>popupContent(entry.group),{autoPan:false,maxHeight:250});
     if(!silent)addChat('Highlighted '+title+' using '+rendered.source+'. '+(data.scope==='area'?'Nearby building candidate, not confirmed hospital.':'Reference-guided building candidate, not a verified roof label.'));
   }catch(_err){unavailable('Official footprint tracing unavailable.');}

 }

 function appendNavigation(message,items,limit=30){
   if(!Array.isArray(items)||!items.length)return;
   // A dedicated, readable Navigate control for each official hospital result.
   const panel=document.createElement('div');panel.className='nav-result-list';
   const seenSites=new Set();
   for(const item of items.slice(0,limit)){
     const r=records.find(x=>x.key===String(item.key) && (x.type||'').toLowerCase()==='hospital');
     if(!r)continue;
     const g=markersById.get(r.key)?.group;const siteKey=g?.primary.key||r.key;if(seenSites.has(siteKey))continue;seenSites.add(siteKey);
     const row=document.createElement('div');row.className='nav-result';
     const label=document.createElement('span');label.textContent=r.name+' · '+Number(item.distance_km||0).toFixed(1)+' km (straight-line)';
     const btn=document.createElement('button');btn.type='button';btn.className='btn';
     btn.textContent='Navigate';btn.setAttribute('aria-label','Navigate map to '+r.name);
     btn.onclick=()=>navigateToReference(r.key);
     row.append(label,btn);panel.appendChild(row);
   }
   if(panel.childElementCount)message.appendChild(panel);
 }

 let currentGroups=[];
 function renderKnownLayers(){
   cluster.clearLayers();automaticFootprintLayer.clearLayers();markersById.clear();
   const close=closeScale();lastOutlineMode=close;let outlined=0;
   if($('show-refs').checked){for(const group of currentGroups.slice(0,1800)){
     const f=close?cachedFeature(group):null;
     if(f){const outline=addAutomaticOutline(group,f);outlined++;for(const member of group.members)markersById.set(member.key,{outline,group});continue;}
     const r=group.primary,m=L.marker([r.lat,r.lon],{icon:icon()}).bindPopup(()=>popupContent(group),{autoPan:false,maxHeight:250});
     m.on('click',()=>focusSite(r));cluster.addLayer(m);for(const member of group.members)markersById.set(member.key,{marker:m,group});
   }}
   if($('show-refs').checked)$('highlight-status').textContent=autoFootprints.ready?(close?outlined+' outlines · '+(Math.min(currentGroups.length,1800)-outlined)+' pins':'Zoom in for building outlines'):(autoFootprints.message||'Automatic outlines unavailable; reference pins retained.');
 }
 function refresh(){clearHighlight();updateAreaOverlay();selected=getMatches();
 const groups=groupSites(selected,(a,b)=>map.distance(a,b));currentGroups=groups;
 if(selectedFacilityKey!==null&&!selected.some(r=>r.key===selectedFacilityKey))selectedFacilityKey=null;
 renderKnownLayers();
 const area=activeArea();$('location-label').textContent=city.name;
 $('location-count').textContent=records.length?groups.length.toLocaleString()+' mapped locations · '+selected.length.toLocaleString()+' records':'Reference data unavailable';
 $('results-count').textContent=groups.length+' locations';$('area-description').textContent=chatScope?('Chat search: '+chatScope.label):selectedCircle?'Within drawn circle':('Within '+(area.radius/1000).toFixed(0)+' km of '+city.name);
 const list=$('result-rows');list.replaceChildren();
 for(const group of groups.slice(0,12)){const line=document.createElement('div');line.className='result-line';const label=document.createElement('div');label.textContent=group.primary.name+' · '+group.members.length+' records';const btn=document.createElement('button');btn.textContent='Locate';btn.onclick=()=>locate(group.primary);line.append(label,btn);list.append(line);}
 renderPredictions();}
 let predictionOrigin=evaluation.ready && importedPredictions.length?'evaluated':'none';
 function scanScopeKey(){const a=activeArea();return JSON.stringify([a.center.lat,a.center.lng,a.radius,Boolean(selectedCircle),chatScope?.label||'',typeSelect.value]);}
 function renderPredictions(){
   predictionLayer.clearLayers();
   if(lastScan && lastScan.scope!==scanScopeKey()){lastScan=null;importedPredictions=[];}
   $('ai-count').textContent='('+importedPredictions.filter(f=>f.properties?.kind!=='missed').length+')';
   if(!$('show-pred').checked)return;
   const colors={matched:'#00b77b',unmatched:'#e58920',uncertain:'#9b8c7a',missed:'#a04dd3'};
   const labels={matched:'Matched reference candidate',unmatched:'Unmatched prediction — not confirmed false positive',uncertain:'Unscored prediction',missed:'Missed reference candidate — not confirmed false negative'};
   for(const f of importedPredictions){
     const props=f.properties||{},kind=props.kind;if(!colors[kind])continue;
     if((kind==='unmatched'||kind==='uncertain')&&!$('show-errors').checked)continue;
     const popup=document.createElement('div');popup.textContent=labels[kind]+' · '+String(props.name||'')+(Number.isFinite(props.iou)?' · IoU '+(props.iou*100).toFixed(1)+'%':'');
     L.geoJSON(f,{style:{color:colors[kind],weight:3,fillOpacity:kind==='missed'?0:.20,dashArray:kind==='missed'?'6 4':null}}).bindPopup(popup).addTo(predictionLayer);
   }
 }
 map.on('zoomend',()=>{if(lastOutlineMode!==closeScale()){if(!closeScale())clearHighlight();renderKnownLayers();}renderPredictions();});

 function setDrawing(active){drawing=active;$('draw-circle').classList.toggle('active',active);}
 $('draw-circle').onclick=()=>{if(!L.Draw||!L.Draw.Circle){addChat('Circle-drawing library did not load. Check network access.');return;}setDrawing(true);new L.Draw.Circle(map,{shapeOptions:{color:'#2861d8',weight:2,fillOpacity:.1}}).enable();};
 map.on('draw:created',e=>{if(e.layerType!=='circle')return;chatScope=null;drawnGroup.clearLayers();selectedCircle=e.layer;drawnGroup.addLayer(selectedCircle);setDrawing(false);$('show-refs').checked=true;typeSelect.value=defaultHospital||'all';refresh();showHospitalSelection();});
 map.on('draw:drawstop',()=>setDrawing(false));
 $('clear-area').onclick=()=>{chatScope=null;selectedCircle=null;drawnGroup.clearLayers();refresh();};
 $('reset-view').onclick=()=>{clearHighlight();map.setView([city.lat,city.lon],11);};
 $('study-radius').onchange=()=>{chatScope=null;refresh();};typeSelect.onchange=()=>{chatScope=null;refresh();};$('show-refs').onchange=refresh;$('show-pred').onchange=renderPredictions;$('show-errors').onchange=renderPredictions;
 $('reset-filters').onclick=()=>{chatScope=null;typeSelect.value=defaultHospital||'all';$('study-radius').value='25';$('show-refs').checked=true;$('show-pred').checked=false;$('show-errors').checked=false;selectedCircle=null;drawnGroup.clearLayers();refresh();};
 async function searchCity(query){const q=String(query||'').trim().split(',')[0].trim();if(q.length<2)throw new Error('Enter a city or town name.');
 let found=null;try{const u='https://geocoding-api.open-meteo.com/v1/search?name='+encodeURIComponent(q)+'&count=10&language=en&countryCode=CA';const result=await fetch(u);if(!result.ok)throw Error('geocoding service '+result.status);const payload=await result.json();const hits=(payload.results||[]).filter(x=>x.country_code==='CA');const exact=hits.find(x=>x.name.toLowerCase()===q.toLowerCase());const item=exact||hits[0];if(item)found={lat:item.latitude,lon:item.longitude,name:item.name+', '+(item.admin1||'Canada')};}
 catch(err){const offline=commonCities[q.toLowerCase()];if(offline)found={lat:offline[0],lon:offline[1],name:offline[2]};else throw new Error('Geocoding unavailable. Check connection or try Ottawa, Halifax, Toronto, Vancouver, Montréal, Calgary, Edmonton or Winnipeg.');}
 if(!found)throw new Error('No Canadian location found for '+q+'. Try a city name.');
 chatScope=null;city=found;selectedFacilityKey=null;selectedCircle=null;drawnGroup.clearLayers();map.setView([city.lat,city.lon],11);$('search').value=city.name;refresh();return city.name;}
 $('search-form').onsubmit=async e=>{
   e.preventDefault();const b=$('search-btn');if(busy)return;busy=true;b.disabled=true;
   try{
     await searchCity($('search').value);
     // Search shows reference locations only; experimental imagery scan is explicit.
     $('show-pred').checked=false;renderPredictions();
   }catch(err){addChat('Search: '+String(err.message).slice(0,180));}
   finally{busy=false;b.disabled=false;}
 };
 function addChat(message,user=false){const el=document.createElement('div');el.className='msg'+(user?' user':'');el.textContent=message;$('messages').appendChild(el);$('messages').scrollTop=$('messages').scrollHeight;return el;}
 function formatPct(x){return typeof x==='number'?(x*100).toFixed(1)+'%':'N/A';}
 function showEvaluation(){
   if(!evaluation.mask_available){addChat('Saved U-Net model unavailable. Finish 03_AI_Training.ipynb and reopen the launcher.');return;}
   const m=evaluation.mask_metrics||{};
   addChat('Held-out segmentation test (20 images; automatic labels, NOT independent ground truth):\nPrecision '+formatPct(m.precision_proxy)+' · Recall '+formatPct(m.recall_proxy)+'\nIoU '+formatPct(m.iou_proxy)+' · Dice '+formatPct(m.dice_proxy));
 }
 function showScanResult(res){
   const a=res.agreement, guided=res.mode==='reference_sites', exposure=a.known_split_site_overlap||{};
   const message=addChat('Hospital analysis complete\n\n'+(guided?'I analyzed available aerial images around mapped hospitals in your selection.':'I analyzed the selected area using aerial imagery alone.')+'\n\n'+
     'Matched hospital outlines: '+a.matched+'\nPossible incorrect detections: '+a.unmatched+'\nMissed eligible hospital outlines: '+a.missed+'\nUncertain predictions: '+a.unscored_predictions+'\n\n'+
     'Performance against reference boundaries\nPrecision: '+formatPct(a.precision_proxy)+'\nRecall: '+formatPct(a.recall_proxy)+'\nF1 score: '+formatPct(a.f1_proxy)+'\n\n'+
     (a.eligible_references===0?'No eligible hospital outlines were available for comparison.':a.missed===0?'The model matched every hospital outline eligible for comparison.':'The model matched '+a.matched+' of '+a.eligible_references+' eligible hospital outlines.')+
     (a.unmatched?' Additional predictions need verification.':'')+'\n'+res.image_chips+' of '+res.tiles_attempted+' requested images processed ('+formatPct(res.coverage_fraction)+' of '+(guided?'requested hospital-site imagery':'the circle')+' covered).'+
     (res.skipped_sites?' '+res.skipped_sites+' sites could not be included.':'')+(res.errors.length?' '+res.errors.length+' images could not be processed.':'')+'\n\n'+
     (guided?'This checks mapped hospital sites, not every building in the city. ':'')+'These are reference comparisons, not independently verified accuracy. The model was trained in Ontario; results elsewhere are experimental.');
   const details=document.createElement('details');details.style.cssText='margin-top:8px;border-top:1px solid #dee5ec;padding-top:6px;white-space:normal';
   const summary=document.createElement('summary');summary.textContent='Technical details';summary.style.cssText='cursor:pointer;font-weight:650;color:#295fd8';
   const body=document.createElement('div');body.style.cssText='white-space:pre-wrap;margin-top:6px;font-size:10px;color:#52647a';
   body.textContent='Ontario-trained U-Net · '+res.predictions+' predicted regions\nMinimum area: '+res.min_area_m2+' m²\nOne-to-one matching: IoU ≥ '+formatPct(a.match_iou??.5)+'\nEligible references: '+a.eligible_references+'\nExcluded partial/uncovered: '+a.excluded_reference_objects+'\nUncertain reference records: '+a.uncertain_reference_records+'\nKnown split overlap: training '+(exposure.train??0)+', validation '+(exposure.val??0)+', test '+(exposure.test??0)+'\n'+(a.missed_names?.length?'Missed reference names: '+a.missed_names.join('; ')+'\n':'')+(res.errors.length?'First imagery error: '+res.errors[0].error+'\n':'')+(Object.keys(res.imagery_sources||{}).length?'Imagery sources: '+Object.entries(res.imagery_sources).map(([n,v])=>n+' ('+v.chips+' images; '+v.license_url+')').join('; ')+'\n':'')+res.note;
   details.append(summary,body);message.appendChild(details);
   if(guided){const tip=document.createElement('div');tip.style.cssText='margin-top:6px;font-size:10px;color:#52647a';tip.textContent='Use “Show unmatched / uncertain predictions” to inspect possible errors on the map.';message.appendChild(tip);}
   $('messages').scrollTop=$('messages').scrollHeight;
 }
 // One city search selects the real hospital-reference locations in its study radius.
 // The model scans genuine nearby image chips, not the entire city's every roof.
 function referenceSiteTargets(){
   return groupSites(getMatches().filter(isHospital),(a,b)=>map.distance(a,b)).map(g=>({lat:g.primary.lat,lon:g.primary.lon,name:g.primary.name,province:g.primary.province,key:g.primary.key,distance_km:g.primary.dist}));
 }
 function showHospitalSelection(){
   const sites=referenceSiteTargets(),a=activeArea();
   const on=sites.filter(s=>s.province==='ON').length;
   const message=addChat('Hospital search · '+(chatScope?.label||((a.radius/1000).toFixed(2)+' km radius'))+'\n'+sites.length+' recorded hospital locations in this selection. '+on+' in Ontario, '+(sites.length-on)+' elsewhere.\nRed pins / gold outlines are geographic references, not AI detections.'+(sites.length?' Select Navigate to inspect a hospital.':' No mapped hospital locations here; the reference database may be incomplete.'));
   appendNavigation(message,sites,sites.length);return sites;
 }
 function hostArgumentEnvelope(kernel,payload){
   // Colab rejects iframe-realm objects in some versions; create both in host realm.
   let host=window;
   try{if(window.parent&&window.parent!==window&&window.parent.google?.colab?.kernel===kernel)host=window.parent;}catch(e){}
   return [host.JSON.parse(JSON.stringify([payload])),host.JSON.parse('{}')];
 }
 async function runAiSearch(independent=false){
   const btn=$('run-ai'),test=$('image-only');if(btn.disabled||test.disabled)return;
   const a=activeArea();let payload;
   if(independent){
     if(!selectedCircle||a.radius<20||a.radius>500){addChat('Your selection is ready for a city hospital search. Click Run AI to analyze mapped hospitals. Image-only test is for a small research area (20–500 m radius where approved imagery is available).');return;}
     payload={mode:'circle',lat:a.center.lat,lon:a.center.lng,radius_m:a.radius};
   }else{
     typeSelect.value=defaultHospital||'all';$('show-refs').checked=true;refresh();
     const sites=showHospitalSelection();
     if(!sites.length){addChat('No mapped hospital sites in this selection. Use Image-only test for a small independent imagery scan.');return;}
     payload={mode:'reference_sites',sites:sites};
     if(!chatScope)payload.selection={lat:a.center.lat,lon:a.center.lng,radius_m:a.radius};
   }
   if(!experimentalReady){addChat('Hospital reference search remains available. Saved U-Net model unavailable in this runtime.');return;}
   let kernel=null;try{kernel=window.google?.colab?.kernel||window.parent?.google?.colab?.kernel||null;}catch(e){kernel=window.google?.colab?.kernel||null;}
   if(!kernel||typeof kernel.invokeFunction!=='function'){addChat('Colab callback unavailable. Hospital locations are still shown; reopen the main launcher for AI.');return;}
   if(!independent)addChat('I’m analyzing aerial imagery around '+payload.sites.length+' mapped hospital locations in your selection, where imagery is available.');
   const scope=scanScopeKey();lastScan=null;importedPredictions=[];$('show-pred').checked=true;$('show-errors').checked=independent;renderPredictions();btn.disabled=true;test.disabled=true;(independent?test:btn).textContent='Scanning…';
   try{const [args,kwargs]=hostArgumentEnvelope(kernel,payload);const reply=await kernel.invokeFunction('oss4008.hospital_detection',args,kwargs);const res=reply?.data?.['application/json'];
     if(!res?.ok){addChat('Segmentation scan unavailable: '+String(res?.error||'No Colab result')+'. Geographic hospital search remains available.');return;}
     if(scope!==scanScopeKey()){addChat('Scan completed for a previous selection. Results discarded because the search area changed.');return;}
     importedPredictions=res.features||[];lastScan={scope,result:res};renderPredictions();showScanResult(res);
   }catch(err){addChat('Segmentation scan failed: '+String(err).slice(0,240));}
   finally{btn.disabled=false;test.disabled=false;btn.textContent='✦ Run AI';test.textContent='Image-only test';}
 }
 $('run-ai').onclick=()=>runAiSearch();$('image-only').onclick=()=>runAiSearch(true);

 const aiStatus=$('ai-state');aiStatus.textContent=evaluation.status;
 if(evaluation.ready)aiStatus.classList.add('ready');

 async function answer(query,facilityOverview=false){const text=String(query).trim();if(!text||chatBusy)return;chatBusy=true;
   const send=$('chat-send'),status=$('chat-status');send.disabled=true;send.innerHTML='<span class="chat-spinner" aria-hidden="true"></span>';send.setAttribute('aria-label','Assistant thinking');status.hidden=false;
   try{addChat(text,true);const low=text.toLowerCase();
   if(/\b(accuracy|precision|recall|iou|dice|f1|false positives?|false negatives?|true positives?|missed hospitals?|evaluation|scan results?)\b/i.test(text) && !facilityOverview){if(lastScan&&lastScan.scope===scanScopeKey())showScanResult(lastScan.result);else showEvaluation();return;}
   // Keep original map navigation actions responsive without invoking an LLM.
   if(/\b(run|start|perform)\s+(?:the\s+)?(?:ai|hospital\s+detection|detector)\b/.test(low)){
     await runAiSearch();return;
   }
   if(selectedCircle&&!facilityOverview&&/\b(count|how many|show|find|list)\b/.test(low)&&/\b(hospitals?|facilities|selected area|circle)\b/.test(low)&&!/\b(in|near|around|within)\s+(?!my\b|the\b|this\b|selected\b|drawn\b)/.test(low)){showHospitalSelection();return;}
   if(/(clear|remove).*(circle|selection)/.test(low)){$('clear-area').click();addChat('Selection cleared.');return;}
   if(/^(draw|circle)(\b|\s)/.test(low)){addChat('Select Draw circle below the map and draw around a city. Run AI finds all mapped hospitals and analyzes their available approved imagery. Image-only test is a separate 20–500 m research scan.');return;}
   const area=activeArea();
   let kernel=null;try{kernel=window.google?.colab?.kernel||window.parent?.google?.colab?.kernel||null;}catch(_error){kernel=window.google?.colab?.kernel||null;}
   if(!kernel||typeof kernel.invokeFunction!=='function'){
     const r=records.find(x=>x.key===selectedFacilityKey);
     if(r) addChat('Official reference: '+r.name+' · '+(r.address||'address not listed')+
       ' · '+r.lat.toFixed(5)+', '+r.lon.toFixed(5)+'. Parking, ER, pricing and helipad details are not verified by this map.');
     else addChat(selected.length+' official healthcare reference facilities are visible. Click a marker and choose Ask about this facility. No language model is connected in this browser session.');
     return;
   }
   const [args,kwargs]=hostArgumentEnvelope(kernel,{
     question:text, facility_overview:facilityOverview, lat:area.center.lat, lon:area.center.lng, radius_m:area.radius,
     selected_key:selectedFacilityKey,scope_keys:chatScope?Array.from(chatScope.keys):null,scope_label:chatScope?.label||null
   });
   try{
     const reply=await kernel.invokeFunction('oss4008.hospital_chat',args,kwargs);
     const data=reply?.data?.['application/json'];
     if(!data?.ok){addChat('Hospital assistant: '+String(data?.error||'No response from notebook').slice(0,200));return;}
     if(data.map_scope){$('show-pred').checked=false;const scope=data.map_scope;chatScope={label:scope.label,keys:new Set(scope.keys.map(String)),boundary:scope.boundary};city={lat:scope.lat,lon:scope.lon,name:scope.label};selectedFacilityKey=null;selectedCircle=null;drawnGroup.clearLayers();$('show-refs').checked=true;typeSelect.value=defaultHospital||'all';$('study-radius').value=String([5,10,25,50,100].find(n=>n*1000>=scope.radius_m)||100);$('search').value=scope.label;map.setView([city.lat,city.lon],11);refresh();const hits=records.filter(r=>chatScope.keys.has(r.key));if(hits.length>1)map.fitBounds(hits.map(r=>[r.lat,r.lon]),{padding:[35,35],maxZoom:13});}
     const provider=(data.mode==='gemini'?'Gemini LLM':data.mode==='local-qwen'?'Local Qwen LLM (keyless)':'Official reference-data assistant');
     const message=addChat(data.answer+'\n— '+provider+
       (data.note?'\n'+data.note:''));
     for(const source of (data.source_links||[])){
       if(!/^https:\/\//.test(source.url||''))continue;const link=document.createElement('a');link.href=source.url;link.target='_blank';link.rel='noopener noreferrer';link.textContent=source.label;link.style.display='block';message.appendChild(link);
     }
     appendNavigation(message,data.nav_results);
   }catch(err){addChat('Hospital assistant unavailable. Check the notebook connection and try again.');}
   }finally{chatBusy=false;send.disabled=false;send.textContent='➤';send.setAttribute('aria-label','Send message');status.hidden=true;}
 }
 $('chat-form').onsubmit=async e=>{e.preventDefault();const x=$('question');if(chatBusy)return;const q=x.value;x.value='';await answer(q);};
 document.querySelectorAll('[data-prompt]').forEach(b=>b.onclick=()=>answer(b.dataset.prompt));
 $('source-note').textContent=(records.length?datasetStatus.label+' · '+records.length.toLocaleString()+' records. ':'No records loaded. '+datasetStatus.message+' ')+ 'Red = reference pin at overview zoom or without an outline. Gold = unverified official footprint at close zoom (dashed = lower confidence). AI: green = matched, orange = unmatched, purple dashed = missed reference, grey = unscored. Reference agreement only.';
 $('data-state').textContent=records.length?datasetStatus.label+' ('+records.length.toLocaleString()+')':'No reference data';
 if(!records.length){$('source-note').classList.add('error');$('location-count').textContent='No reference dataset loaded';}
 refresh();setTimeout(()=>{applyDisplaySize();map.invalidateSize();},250);
})();
</script>
</div>
</body></html>
"""
