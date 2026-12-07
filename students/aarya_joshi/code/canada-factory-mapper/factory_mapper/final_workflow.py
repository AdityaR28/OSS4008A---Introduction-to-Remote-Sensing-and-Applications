"""Pure-Python application actions shared by the final UI, tests and case studies.

Inventory queries and image proposals deliberately remain separate. A factory
point is never converted into a guessed training rectangle or model prediction.
"""
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
import json
import re

from .intent_model import load_model, predict
from .service import FactoryService, folded

PROVINCES = {'AB':'Alberta','BC':'British Columbia','MB':'Manitoba',
             'NB':'New Brunswick','NL':'Newfoundland and Labrador','NS':'Nova Scotia',
             'ON':'Ontario','PE':'Prince Edward Island','QC':'Quebec','SK':'Saskatchewan'}
SECTOR_ALIASES = {'Aluminum':['aluminum','aluminium'],
    'Cement, Lime and Other Non-Metallic Minerals':['cement','lime','glass'],
    'Chemicals':['chemical','chemicals'],'Iron and Steel':['iron','steel'],
    'Metals (Except Aluminum and Iron and Steel)':['other metals','non ferrous'],
    'Other Manufacturing':['other manufacturing'],'Plastics and Rubber':['plastic','plastics','rubber'],
    'Pulp and Paper':['pulp','paper'],'Transportation Equipment Mfg.':['automotive','vehicles','transportation'],
    'Wood Products':['wood','lumber','sawmill']}


def query(service, filters):
    """Use the same validated service contract as the Progress 3 HTTP API."""
    return service.query({key:[str(value)] for key,value in filters.items()
                          if key in {'q','province','sector','pilot','bbox'} and value not in ('',None,False)})


def phrase(text, value):
    """Match complete normalized words, including accented place names."""
    clean=lambda s:' '+re.sub(r'[^a-z0-9]+',' ',folded(s)).strip()+' '
    return clean(value) in clean(text)


def respond(service, message, filters=None, selected=None, proposal_count=0):
    """Classify intent in Python; derive every numerical answer from real records."""
    if not isinstance(message,str) or not 1 <= len(message.strip()) <= 600:
        raise ValueError('Enter a question of 1–600 characters.')
    filters=dict(filters or {})
    text=folded(message)
    prediction=predict(message,load_model(service.root))
    result={'intent':prediction['intent'],'similarity':prediction['similarity'],
            'filters':filters,'apply':False,'action':None}
    def reply(content, **extra):
        return {**result,'reply':content,**extra}
    # Vision commands are bounded actions, separate from the language classifier.
    if re.fullmatch(r'(analy[sz]e (the )?selected area|run (the )?(image ai|vision model|image detector)|detect factories)',text.strip(' .!?')):
        return reply('Running the GEE/PyTorch pipeline for the selected area. Outputs require review.',action='vision')
    if re.search(r'\b(detect|detections?)\b',text) and any(phrase(text,p) for p in ['Canada',*PROVINCES.values()]):
        return reply('Image analysis is bounded to 5 km per side. Select a pilot or draw a small box; province filtering uses the inventory.')
    if re.search(r'\b(count|how many)\b',text) and re.search(r'\b(proposals|detections)\b',text):
        return reply(f'{proposal_count} unreviewed proposals are displayed. This is not a verified factory count.')
    intent=prediction['intent']
    if intent=='reset':
        return reply('Filters cleared. Showing the national 2024 manufacturing-candidate inventory.',filters={},apply=True)
    if intent=='status':
        return reply('Python/Colab inventory exploration and pretrained GEE/PyTorch inference are integrated. Factory-specific training and held-out accuracy remain unestablished. The inventory is a fixed 2024 snapshot.')
    if intent=='selected':
        p=(selected or {}).get('properties')
        return reply(f"{p['company']}, {p['facility']}, {p['city']}, {p['province']}. NPRI {p['facility_id']}; {p['sector']}; reporting year {p['report_year']}. This is an inventory candidate, not a confirmed image boundary." if p else 'Choose a pilot facility first to inspect its source record.')
    if intent=='imagery':
        return reply('Choose a pilot or draw a box, then use Analyze selected area. GEE supplies summer-2024 Sentinel-2 imagery; Google sign-in is completed in the notebook.')
    if intent=='help':
        return reply('Try “Show factories in Ontario”, “How many pilot sites are there?”, “Summarize the current selection”, “Tell me about the selected facility”, “Clear all filters”, or “Analyze selected area”. I am a small intent model, not an LLM.')
    # Entities constrain an ordinary inventory query; ambiguous requests do not mutate state.
    provinces=[code for code,name in PROVINCES.items() if phrase(text,name) or re.search(r'\b'+code+r'\b',message)]
    sectors=[sector for sector,aliases in SECTOR_ALIASES.items() if any(phrase(text,a) for a in aliases)]
    if len(provinces)>1 or len(sectors)>1:
        return reply('Choose one province and one sector at a time, or summarize the current selection.')
    changed=False
    if provinces:
        for key in ['q','bbox','pilot']:filters.pop(key,None)
        filters['province']=provinces[0];changed=True
    if sectors:
        filters['sector']=sectors[0];changed=True
    pilot=phrase(text,'pilot') or phrase(text,'toronto hamilton')
    if pilot:
        for key in ['q','bbox']:filters.pop(key,None)
        filters['pilot']='1';changed=True
    elif not provinces:
        cities=sorted({f['properties']['city'] for f in service.features},key=len,reverse=True)
        city=next((c for c in cities if c and phrase(text,c)),None)
        if city:
            filters['q']=city;filters.pop('bbox',None);filters.pop('pilot',None);changed=True
    if intent=='unknown' and not changed:
        return reply('That question is outside my supported map tasks. Ask for help to see examples.')
    if intent=='filter' and not changed:
        return reply('Specify a province, sector, city or pilot area, or use the map controls.')
    data=query(service,filters)
    scope_parts=[PROVINCES.get(filters.get('province'),filters.get('province','')),
                 filters.get('q',''),filters.get('sector',''),
                 'pilot sites' if filters.get('pilot')=='1' else '',
                 'selected map area' if filters.get('bbox') else '']
    scope=', '.join(str(v) for v in scope_parts if v) or 'Canada'
    content=f"{data['total']:,} manufacturing candidates match {scope}. These are NPRI 2024 records, not AI detections."
    if intent=='summary':
        counts=Counter(f['properties']['sector'] for f in data['features'])
        content+=' Largest sectors: '+('; '.join(f'{k}: {n}' for k,n in counts.most_common(3)) or 'none')+'.'
    return reply(content,filters=filters,apply=changed,count=data['total'])


def drawing_bbox(drawing):
    """Accept a rectangle polygon from the map and validate a bounded WGS84 box."""
    from .detector import validate_bbox
    geometry=drawing.get('geometry',{})
    if geometry.get('type')!='Polygon':
        raise ValueError('Draw a rectangular polygon.')
    points=geometry['coordinates'][0]
    return validate_bbox([min(p[0] for p in points),min(p[1] for p in points),
                          max(p[0] for p in points),max(p[1] for p in points)])


def recorded_cases(root):
    """List only retained, completed image cases, with their acquisition-run date."""
    choices={'nov23':'November 23 — Hamilton pilot 109 (known localization failure)'}
    path=Path(root)/'results/final_live_cases/live_case_results.json'
    if path.is_file():
        for case in json.loads(path.read_text())['cases']:
            if case['status']=='complete':
                choices[case['folder']]=f"December 7 — {case['city']} pilot {case['facility_id']}"
    return choices


def recorded_result(root,case_id='nov23'):
    """Read actual saved pixels/output with an explicit recorded/live distinction."""
    choices=recorded_cases(root)
    if case_id not in choices:
        raise ValueError('Unknown retained satellite case.')
    folder=Path(root)/'results/vision_demo' if case_id=='nov23' else Path(root)/'results/final_live_cases'/case_id
    result=json.loads((folder/'proposals.geojson').read_text())
    return {'result':result,'source':(folder/'source.png').read_bytes(),
            'annotated':(folder/'annotated.png').read_bytes(),'recorded':True,
            'label':('Recorded November 23 GEE/PyTorch case; no new inference' if case_id=='nov23'
                     else 'Recorded '+choices[case_id]+' GEE/PyTorch case; no new inference')}


def analyze(root,bbox,project,threshold=.25,detector=None):
    """Authenticate in the server process, request actual pixels and run the model."""
    import ee
    from io import BytesIO
    from .detector import GroundedFactoryDetector,draw_proposals,feature_collection,validate_bbox
    from .earth_engine import inference_raster
    ee.Initialize(project=project)
    config=json.loads((Path(root)/'config.json').read_text())
    bbox=validate_bbox(bbox)
    image,source,provenance=inference_raster(config,bbox)
    detector=detector or GroundedFactoryDetector()
    proposals=detector.predict(image,threshold=threshold)
    result=feature_collection(proposals,image.size,bbox,provenance)
    output=BytesIO();draw_proposals(image,proposals).save(output,format='PNG')
    return {'result':result,'source':source,'annotated':output.getvalue(),
            'recorded':False,'label':'Live GEE retrieval and pretrained PyTorch inference'}


def save_evidence(bundle,destination):
    """Persist only source pixels, annotated pixels and provenance, never tokens."""
    destination=Path(destination);destination.mkdir(parents=True,exist_ok=True)
    (destination/'source.png').write_bytes(bundle['source'])
    (destination/'annotated.png').write_bytes(bundle['annotated'])
    (destination/'proposals.geojson').write_text(json.dumps(bundle['result'],indent=2)+'\n')
    return destination
