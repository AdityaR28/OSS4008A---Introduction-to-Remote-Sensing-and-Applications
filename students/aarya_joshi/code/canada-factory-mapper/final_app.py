"""Final Python-authored map application. Run with `streamlit run final_app.py`.

Streamlit, Folium and streamlit-folium generate their standard browser assets.
No custom JavaScript or HTML application is used by this final entry point.
"""
from collections import Counter
from html import escape
from io import BytesIO
from pathlib import Path
import json
import hashlib
import os
from threading import Lock
from zipfile import ZipFile,ZIP_DEFLATED

import folium
from folium.plugins import Draw
import pandas as pd
import streamlit as st
from streamlit_folium import st_folium

from factory_mapper.service import FactoryService
from factory_mapper.final_workflow import (PROVINCES,query,respond,drawing_bbox,recorded_cases,
                                            recorded_result,analyze,save_evidence)

ROOT=Path(__file__).resolve().parent
st.set_page_config(page_title='Canada Factory Mapper',page_icon='🏭',layout='wide',initial_sidebar_state='expanded')


@st.cache_resource
def service():
    """Load the immutable prepared inventory once per server process."""
    return FactoryService(ROOT)


@st.cache_resource
def vision_resources():
    """Lazily cache one pretrained model and serialize CPU/GPU access."""
    from factory_mapper.detector import GroundedFactoryDetector
    return GroundedFactoryDetector(),Lock()


def reset_filters():
    """Callbacks run before widgets render, avoiding invalid state mutation."""
    for key,value in [('province',''),('sector',''),('search',''),('pilot',False)]:
        st.session_state[key]=value
    st.session_state['bbox']=None
    st.session_state['fit_selected']=False
    st.session_state['map_revision']+=1


def apply_filters(filters):
    """Stage chatbot filters for the next run, before widget construction."""
    st.session_state['pending_filters']=filters


def stable_map_ids(element,path='map'):
    """Make a fresh map deterministic without reusing objects mutated by Folium.

    The component derives its identity from generated map code. Stable IDs retain
    drawn shapes across reruns; fresh objects avoid stale GeoJSON references.
    """
    element._id=hashlib.sha256(path.encode()).hexdigest()[:32]
    for index,child in enumerate(element._children.values()):
        stable_map_ids(child,path+'/'+str(index))


def current_filters():
    """Translate Python UI state to the shared validated data-service contract."""
    return {'province':st.session_state['province'],'sector':st.session_state['sector'],
            'q':st.session_state['search'],'pilot':'1' if st.session_state['pilot'] else '',
            'bbox':','.join(map(str,st.session_state['bbox'])) if st.session_state['bbox'] else ''}


def run_analysis(tile):
    """A visible, user-triggered request; errors do not become fake detections."""
    bbox=st.session_state['bbox'] or tile['bbox_wgs84']
    try:
        with st.spinner('Retrieving GEE imagery and running PyTorch. The first model download can take several minutes…'):
            detector,lock=vision_resources()
            with lock:
                bundle=analyze(ROOT,bbox,st.session_state['project'],st.session_state['threshold'],detector)
        st.session_state['vision']=bundle
        # Session evidence is useful for download but excluded from the repository.
        save_evidence(bundle,ROOT/'results/final_session')
        st.session_state['analysis_error']=None
        st.session_state['map_revision']+=1
    except Exception as exc:
        # Library exceptions can contain signed URLs; display an actionable category only.
        st.session_state['analysis_error']=('Live analysis could not complete ('+type(exc).__name__+
            '). Check Earth Engine authentication/project access in the notebook, internet access and the 5 km area limit. No result was substituted.')


# Each browser session has independent filters, history and image results.
svc=service()
defaults={'province':'','sector':'','search':'','pilot':False,'bbox':None,'map_revision':0,
          'vision':None,'messages':[],'project':os.environ.get('EARTH_ENGINE_PROJECT','first-project-508720'),
          'threshold':.25,'analysis_error':None,'selected_id':'109','fit_selected':False}
for key,value in defaults.items():st.session_state.setdefault(key,value)
if 'pending_selected_id' in st.session_state:
    st.session_state['selected_id']=st.session_state.pop('pending_selected_id')
if 'pending_filters' in st.session_state:
    pending=st.session_state.pop('pending_filters')
    st.session_state.update(province=pending.get('province',''),sector=pending.get('sector',''),
                            search=pending.get('q',''),pilot=pending.get('pilot')=='1',
                            bbox=[float(v) for v in pending['bbox'].split(',')] if pending.get('bbox') else None)
    st.session_state['map_revision']+=1

# The sidebar keeps setup, provenance and help available without obscuring the map.
with st.sidebar:
    st.title('Factory Mapper')
    st.caption('Aarya Joshi · OSS4008A · Final delivery')
    st.subheader('Study area')
    st.toggle('Toronto–Hamilton pilot only',key='pilot')
    st.selectbox('Province',['']+sorted(svc.summary['by_province']),key='province',
                 format_func=lambda p:PROVINCES.get(p,p) if p else 'All provinces')
    st.selectbox('Manufacturing sector',['']+sorted(svc.summary['by_sector']),key='sector',
                 format_func=lambda s:s or 'All sectors')
    st.text_input('Company, city or NPRI ID',key='search',max_chars=200)
    st.button('Clear all filters',on_click=reset_filters,use_container_width=True)
    st.divider()
    st.caption('Inventory: ECCC NPRI, reporting year 2024. Fixed snapshot; not live monitoring.')
    with st.expander('Sources and interpretation'):
        st.write('NPRI reporting points identify candidates. They are not building outlines, a complete factory census, or proof of a “major” factory.')
        st.link_button('Official NPRI layer','https://maps-cartes.ec.gc.ca/arcgis/rest/services/STB_DGST/NPRI/MapServer/0')
        st.link_button('Sentinel-2 catalogue','https://developers.google.com/earth-engine/datasets/catalog/COPERNICUS_S2_SR_HARMONIZED')
    with st.expander('Google Earth Engine setup'):
        st.text_input('Google Cloud project ID',key='project')
        st.write('Complete sign-in in Colab first. This is a project ID, not an API key. Never paste credentials into this app.')

st.caption('REMOTE SENSING WORKSPACE / CANADA / 2024 SNAPSHOT')
st.title('Canada’s industrial footprint')
st.write('Explore manufacturing candidates, inspect satellite imagery and review AI proposals in one Python tool.')
st.info('Inventory points and image-model proposals are separate. The pretrained detector is not fine-tuned or accuracy-validated for Canadian factories.')

filters=current_filters()
data=query(svc,filters)
bundle=st.session_state['vision']
metrics=st.columns(4)
metrics[0].metric('Matching candidates',f"{data['total']:,}")
metrics[1].metric('Pilot sites in selection',sum(str(f['properties']['facility_id']) in svc.pilot_ids for f in data['features']))
metrics[2].metric('Provinces represented',len({f['properties']['province'] for f in data['features']}))
metrics[3].metric('Unreviewed AI proposals',bundle['result']['total'] if bundle else 0)

# Fast buttons supplement the province/sector controls and map drawing toolbar.
quick=st.columns([1,1,1,2])
if quick[0].button('All Canada',use_container_width=True):reset_filters();st.rerun()
if quick[1].button('Ontario',use_container_width=True):apply_filters({'province':'ON'});st.rerun()
if quick[2].button('30-site pilot',use_container_width=True):apply_filters({'pilot':'1'});st.rerun()
quick[3].caption('Map controls: zoom, draw rectangle, edit/delete selection and toggle layers.')

map_column,chat_column=st.columns([3,1.2],gap='large')
pilot_tiles=svc.tiles
pilot_ids=[str(t['facility_id']) for t in pilot_tiles]
if st.session_state['selected_id'] not in pilot_ids:st.session_state['selected_id']=pilot_ids[0]
with map_column:
    st.subheader('Explore the map')
    st.selectbox('Pilot facility for inspection / analysis',pilot_ids,key='selected_id',
                 help='This is the image-analysis target, independent of inventory filters. An applied rectangle takes precedence.',
                 format_func=lambda i:f"NPRI {i} — {svc.by_id[i]['properties']['company']} ({svc.by_id[i]['properties']['city']})")
    selected=svc.by_id[st.session_state['selected_id']]
    tile=next(t for t in pilot_tiles if str(t['facility_id'])==st.session_state['selected_id'])
    view=st.radio('Results view',['Map','Table'],horizontal=True,key='results_view')
    if view=='Map':
        # Folium creates the Leaflet map from Python; library code handles interaction.
        center=[56,-96];zoom=3
        if data['features'] and (any(filters.values()) or st.session_state['fit_selected']):
            points=[f['geometry']['coordinates'] for f in data['features']]
            center=[sum(p[1] for p in points)/len(points),sum(p[0] for p in points)/len(points)];zoom=6
        if st.session_state['fit_selected']:
            lon,lat=selected['geometry']['coordinates'];center=[lat,lon];zoom=14
        m=folium.Map(location=center,zoom_start=zoom,tiles='OpenStreetMap',control_scale=True,prefer_canvas=True)
        inventory=folium.FeatureGroup(name='NPRI manufacturing candidates',show=True).add_to(m)
        # One GeoJSON layer avoids thousands of Python marker templates on each rerun.
        # Circle-marker styling and popups are generated by Folium, not custom JS.
        display_features=[]
        for feature in data['features']:
            p=feature['properties']
            display_features.append({'type':'Feature','geometry':feature['geometry'],
                'properties':{**{k:escape(str(p[k])) for k in ['facility_id','company','city','province','sector']},
                              'pilot':str(p['facility_id']) in svc.pilot_ids,
                              'status':'Inventory candidate, not a model detection'}})
        if display_features:
            folium.GeoJson({'type':'FeatureCollection','features':display_features},
                marker=folium.CircleMarker(radius=4,weight=1,fill=True,fill_opacity=.85),
                style_function=lambda f:{'color':'#d18b16' if f['properties']['pilot'] else '#087f78',
                                         'fillColor':'#e5a72b' if f['properties']['pilot'] else '#087f78'},
                tooltip=folium.GeoJsonTooltip(fields=['company','city','facility_id'],aliases=['Company','City','NPRI']),
                popup=folium.GeoJsonPopup(fields=['company','city','province','sector','facility_id','status'],
                                          aliases=['Company','City','Province','Sector','NPRI','Interpretation'])).add_to(inventory)
        # Drawn areas are validated when the user explicitly applies them.
        Draw(export=False,draw_options={'polyline':False,'polygon':False,'circle':False,'marker':False,
             'circlemarker':False,'rectangle':True},edit_options={'edit':True,'remove':True}).add_to(m)
        if st.session_state['bbox']:
            w,s,e,n=st.session_state['bbox'];folium.Rectangle([[s,w],[n,e]],color='#16796e',fill=False,tooltip='Active spatial filter').add_to(m)
        if bundle:
            from PIL import Image
            import numpy as np
            w,s,e,n=bundle['result']['bbox']
            raster=Image.open(BytesIO(bundle['source'])).convert('RGB')
            folium.raster_layers.ImageOverlay(np.array(raster),bounds=[[s,w],[n,e]],name='GEE Sentinel-2 RGB',opacity=.9).add_to(m)
            folium.GeoJson(bundle['result'],name='Unreviewed AI proposals',style_function=lambda _: {'color':'#e55c35','weight':3,'fillOpacity':.05}).add_to(m)
            m.fit_bounds([[s,w],[n,e]])
        folium.LayerControl(collapsed=False).add_to(m)
        stable_map_ids(m)
        map_data=st_folium(m,height=530,use_container_width=True,key='factory_map_'+str(st.session_state['map_revision']),
                           returned_objects=['all_drawings','bounds']) or {}
        area_buttons=st.columns(3)
        if area_buttons[0].button('Use drawn box',use_container_width=True):
            drawings=map_data.get('all_drawings') or []
            if not drawings:st.warning('Use the rectangle tool on the map first.')
            else:
                try:st.session_state['bbox']=drawing_bbox(drawings[-1]);st.session_state['map_revision']+=1;st.rerun()
                except ValueError as exc:st.warning(str(exc))
        if area_buttons[1].button('Clear selected box',use_container_width=True):
            st.session_state['bbox']=None;st.session_state['map_revision']+=1;st.rerun()
        if area_buttons[2].button('Zoom to selected pilot',use_container_width=True):
            st.session_state['fit_selected']=True;st.session_state['map_revision']+=1;st.rerun()
    else:
        rows=[f['properties'] for f in data['features']]
        st.dataframe(pd.DataFrame(rows)[['facility_id','company','city','province','sector']] if rows else pd.DataFrame(),
                     hide_index=True,width='stretch',height=530)
    st.caption('Basemap: © OpenStreetMap contributors. Green markers: inventory candidates; orange markers: pilot sites. Orange polygons: unreviewed model proposals.')
    exports=st.columns(2)
    exports[0].download_button('Download selection CSV',svc.csv_export(data),'manufacturing_selection.csv','text/csv',use_container_width=True)
    exports[1].download_button('Download selection GeoJSON',json.dumps(data,indent=2),'manufacturing_selection.geojson','application/geo+json',use_container_width=True)

with chat_column:
    st.subheader('Map assistant')
    st.caption('Python TF-IDF intent model · no LLM/API key')
    with st.container(height=420,border=True):
        if not st.session_state['messages']:
            st.chat_message('assistant').write('Ask me to filter, count or summarize inventory candidates. “Analyze selected area” runs the separate satellite vision pipeline.')
        for message in st.session_state['messages'][-12:]:
            st.chat_message(message['role']).write(message['content'])
    # Small example buttons keep supported commands discoverable.
    example=st.selectbox('Example question',['Choose an example','Show factories in Ontario','How many pilot sites are there?',
                         'Summarize the current selection','Tell me about the selected facility','Analyze selected area','Clear all filters'])
    question=st.chat_input('Ask about the map…',max_chars=600)
    if st.button('Ask example',disabled=example=='Choose an example'):question=example
    if question:
        answer=respond(svc,question,filters,selected,bundle['result']['total'] if bundle else 0)
        st.session_state['messages'].append({'role':'user','content':question})
        if answer['action']=='vision':
            run_analysis(tile)
            answer['reply']=st.session_state['analysis_error'] or f"Analysis complete: {st.session_state['vision']['result']['total']} unreviewed proposals. Review the image and warnings below."
        st.session_state['messages'].append({'role':'assistant','content':answer['reply']})
        if answer['apply']:apply_filters(answer['filters'])
        st.rerun()
    with st.expander('Selected source record'):
        p=selected['properties'];st.write(p['company']);st.write(p['facility'])
        st.write(f"{p['city']}, {p['province']} · NPRI {p['facility_id']}")
        st.write(p['sector']);st.caption(f"Coordinates: {p['latitude']}, {p['longitude']} · 2024")

st.divider()
st.subheader('Satellite vision')
st.caption('GEE Sentinel-2 summer 2024 RGB · native 10 m · PyTorch Grounding DINO Tiny · zero-shot')
saved_choices=recorded_cases(ROOT)
st.selectbox('Saved satellite case',list(saved_choices),format_func=lambda key:saved_choices[key],key='saved_case')
vision_controls=st.columns([2,2,2,2])
with vision_controls[0]:
    if st.button('Analyze selected area',type='primary',use_container_width=True):run_analysis(tile);st.rerun()
with vision_controls[1]:st.slider('Minimum model score',min_value=.05,max_value=.9,step=.05,key='threshold',help='Applies to the next run. This is not a probability or accuracy estimate.')
with vision_controls[2]:
    if st.button('View recorded test (not live)',use_container_width=True):
        case_id=st.session_state['saved_case']
        st.session_state['vision']=recorded_result(ROOT,case_id)
        st.session_state['pending_selected_id']='109' if case_id=='nov23' else case_id.split('_')[-1]
        st.session_state['bbox']=None
        st.session_state['analysis_error']=None;st.session_state['map_revision']+=1;st.rerun()
with vision_controls[3]:
    if st.button('Clear image / proposals',use_container_width=True):
        st.session_state['vision']=None;st.session_state['analysis_error']=None;st.session_state['map_revision']+=1;st.rerun()
if st.session_state['analysis_error']:st.error(st.session_state['analysis_error'])
bundle=st.session_state['vision']
if bundle:
    if bundle['recorded']:
        st.info(bundle['label'])
    else:
        st.success(bundle['label'])
    for warning in bundle['result']['quality_warnings']:st.warning(warning)
    image_columns=st.columns(2)
    image_columns[0].image(bundle['source'],caption='Actual GEE RGB source image',width='stretch')
    image_columns[1].image(bundle['annotated'],caption='Pretrained proposals; not verified factory boundaries',width='stretch')
    provenance=bundle['result']['provenance']
    st.caption(f"{provenance['width']} × {provenance['height']} pixels · {provenance['scene_count']} scenes · {provenance['valid_pixel_fraction']:.0%} valid pixels · source SHA-256 {provenance['sha256'][:16]}…")
    download=BytesIO()
    with ZipFile(download,'w',ZIP_DEFLATED) as archive:
        archive.writestr('source.png',bundle['source']);archive.writestr('annotated.png',bundle['annotated'])
        archive.writestr('proposals.geojson',json.dumps(bundle['result'],indent=2))
    st.download_button('Download image analysis evidence ZIP',download.getvalue(),'factory_image_evidence.zip','application/zip')
    with st.expander('Provenance and model output'):st.json(bundle['result'])
else:st.write('Select a pilot or apply a small drawn box, then analyze. Live analysis needs Earth Engine sign-in in Colab. Recorded replay remains available without sign-in.')

# Explainable statistics and a short manual are part of the delivered tool.
with st.expander('Selection statistics'):
    counts=Counter(f['properties']['sector'] for f in data['features'])
    st.bar_chart(pd.DataFrame([{'Sector':k,'Candidates':v} for k,v in counts.items()]).set_index('Sector') if counts else pd.DataFrame())
with st.expander('How to use this tool / limitations'):
    st.write('1. Filter by province, sector, search or pilot area. 2. Inspect the map/table and export the selection. 3. Select a pilot or draw and apply a rectangle (maximum 5 km per side). 4. Analyze, review warnings and download the evidence.')
    st.write('The inventory is a fixed reporting-year snapshot. There is no time slider because this application has no multi-year inventory. A pretrained model can confuse industrial roofs, warehouses and entire scenes. No factory-specific training or independent detection accuracy is claimed.')
st.caption('Contains information licensed under the Open Government Licence – Canada. Contains modified Copernicus Sentinel data (2024). Educational project; not an official government product.')
