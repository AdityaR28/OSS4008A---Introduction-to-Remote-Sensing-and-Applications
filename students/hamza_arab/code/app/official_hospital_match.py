"""Reference-guided official building ranking, not image-model detections."""
import json, math, re, unicodedata
from pathlib import Path
from collections import Counter
import pandas as pd
import geopandas as gpd
import shapely as sh
from shapely.geometry import Point, mapping
VERSION='official_match_v2_geometry_fix'
def norm(v):
    return '' if v is None or pd.isna(v) else re.sub(r'[^a-z0-9]+',' ',unicodedata.normalize('NFKD',str(v)).encode('ascii','ignore').decode().lower()).strip()
MED=re.compile(r'\b(hospital|hopital|hospitalier|hospitaliere|medical|medicale|clinique|clinic|health care|health centre|health center|healthcare|cardiologie|cardiac|heart institute|chsld)\b')
RES=re.compile(r'\b(residential|residence|residentiel|residentielle|dwelling|house|maison|logement|condominium|apartment|garage|shed|remise|annexe|accessory|piscine|pool|detached)\b')
OTHER=re.compile(r'\b(restaurant|retail|commercial|commerciale|school|ecole|church|eglise|worship|hotel|industrial|industriel|entrepot|warehouse|museum|musee|parking|stationnement|theatre|library|bibliotheque|exposition|recreation|loisirs|municipal)\b')
STOP=set('the of de du des d l la le les a an and et hospital hopital hospitalier centre center health healthcare care campus site regional general university universitaire system services service medical clinique clinic institute institut for en sante'.split())
def tokens(v): return {t for t in norm(v).split() if len(t)>2 and t not in STOP}
def polygons(g):
    if g is None or g.is_empty: return None
    g=sh.make_valid(sh.force_2d(g))
    if g.geom_type in ('Polygon','MultiPolygon'): return g
    if hasattr(g,'geoms'):
        p=[polygons(x) for x in g.geoms]; p=[x for x in p if x is not None and not x.is_empty]
        return sh.union_all(p) if p else None
    return None

def project_2d(frame, crs):
    """Strip Z before reprojection: mixed/NaN elevation can break closed rings."""
    frame=frame.copy()
    frame=frame.set_geometry(gpd.GeoSeries(sh.force_2d(frame.geometry.array),index=frame.index,crs=frame.crs))
    return frame.to_crs(crs)

def road_mask(roads):
    buf=[]
    for r in roads.itertuples():
        geom=r.geometry
        if geom is None or geom.is_empty or geom.geom_type not in ('LineString','MultiLineString'): continue
        klass=norm(getattr(r,'ROADCLASS','')); struct=norm(getattr(r,'STRUCTTYPE',''))
        if 'bridge' in struct or 'tunnel' in struct: continue
        try: lanes=float(getattr(r,'NBRLANES',0)); lanes=lanes if math.isfinite(lanes) and 1<=lanes<=10 else 0
        except (TypeError,ValueError): lanes=0
        half=max(4,lanes*1.7+1) if lanes else (8 if 'highway' in klass or 'freeway' in klass else 4)
        buf.append(sh.force_2d(geom).buffer(half))
    return sh.union_all(buf) if buf else None

def rank_site_strict(site,buildings,roads):
    key=site['site_key']; lat=float(site['latitude']); lon=float(site['longitude']); names=site['names']
    result=dict(site_key=key,province=site['province'],names=names,latitude=lat,longitude=lon,status='NO_BUILDINGS',candidate_count=0,selected=None,alternatives=[])
    if buildings is None or buildings.empty: return result
    if roads is None or roads.empty: result['status']='NO_ROADS'; return result
    crs=f'EPSG:{32600+min(60,max(1,int((lon+180)//6)+1))}'
    pin=gpd.GeoSeries([Point(lon,lat)],crs=4326).to_crs(crs).iloc[0]
    b=project_2d(buildings,crs); mask=road_mask(project_2d(roads,crs))
    if mask is None: result['status']='NO_USABLE_ROADS'; return result
    ranked=[]; seen=set()
    for r in b.itertuples():
        typ=norm(getattr(r,'type','')); name=norm(getattr(r,'name','')); medical=bool(MED.search(typ+' '+name))
        if RES.search(typ) or OTHER.search(typ) or (not medical and (RES.search(name) or OTHER.search(name))): continue
        geom=polygons(r.geometry)
        if geom is None or geom.is_empty: continue
        bid=str(getattr(r,'id','')); ident=bid if bid and bid not in ('..','None','nan') else sh.normalize(geom).wkb_hex
        if ident in seen: continue
        seen.add(ident)
        area=geom.area; dist=geom.distance(pin)
        if area < (100 if medical else 350) or dist > (250 if medical else 180): continue
        overlap=geom.intersection(mask).area/area
        if overlap>0.25: continue
        contain=geom.covers(pin); n=tokens(name)
        common=max((len(n&tokens(x))/max(1,len(tokens(x))) for x in names),default=0)
        match=bool(medical and n and common>=0.75)
        size=min(1,max(0,math.log(max(area,350)/350)/math.log(6000/350)))
        score=.43*math.exp(-dist/75)+.30*size+.15*medical+.20*match+.13*contain-.45*overlap
        if not medical and not contain and (dist>120 or area<700): continue
        row=dict(building_id=bid,building_name=str(getattr(r,'name','')),building_type=str(getattr(r,'type','')),source=str(getattr(r,'source','')),area_m2=round(area,1),distance_m=round(dist,1),road_overlap=round(overlap,4),contains_pin=bool(contain),medical_tag=medical,name_match=match,score=round(score,4))
        ranked.append((score,row,geom))
    ranked.sort(key=lambda x:(-x[0],x[1]['distance_m'],x[1]['building_id']))
    result['candidate_count']=len(ranked); result['alternatives']=[x[1] for x in ranked[:3]]
    if not ranked: result['status']='NO_PLAUSIBLE_CANDIDATE'; return result
    score,row,geom=ranked[0]; margin=score-ranked[1][0] if len(ranked)>1 else None
    result['margin']=None if margin is None else round(margin,4)
    if score<.52 or (margin is not None and margin<.08 and not (row['contains_pin'] and row['name_match'])):
        result['status']='AMBIGUOUS'; return result
    result['status']='CANDIDATE'; result['selected']=row
    result['geometry']=mapping(gpd.GeoSeries([geom],crs=crs).to_crs(4326).iloc[0]); return result


# Conservative second pass: review candidates, never validated hospital labels.
# Retain all strict v1 selections and distinguish provisional footprints.
def rank_site(site,buildings,roads):
    result=rank_site_strict(site,buildings,roads)
    if result['status'] not in ('AMBIGUOUS','NO_PLAUSIBLE_CANDIDATE'):
        return result
    result['strict_status']=result['status']
    lat,lon=float(site['latitude']),float(site['longitude'])
    crs=f'EPSG:{32600+min(60,max(1,int((lon+180)//6)+1))}'
    pin=gpd.GeoSeries([Point(lon,lat)],crs=4326).to_crs(crs).iloc[0]
    mask=road_mask(project_2d(roads,crs))
    if mask is None: return result
    ranked=[]; seen=set()
    for r in project_2d(buildings,crs).itertuples():
        typ,name=norm(getattr(r,'type','')),norm(getattr(r,'name',''))
        geom=polygons(r.geometry)
        if geom is None or geom.is_empty: continue
        bid=str(getattr(r,'id','')); ident=sh.normalize(geom).wkb_hex
        if ident in seen: continue
        seen.add(ident)
        area,dist=geom.area,geom.distance(pin)
        medical=bool(MED.search(typ+' '+name))
        if RES.search(typ+' '+name): continue
        incompatible=bool(OTHER.search(typ) or (not medical and OTHER.search(name)))
        # Exception only for very large healthcare-context retail-labelled complexes.
        # This is a metadata conflict for visual review, not a reclassification.
        conflict=bool(incompatible and re.search(r'\b(retail|commercial|commerciale)\b',typ) and re.search(r'\b(health sciences|sciences de la sante|hospital|hopital|medical)\b',name) and area>=15000 and dist<=150 and not re.search(r'\b(restaurant|warehouse|industrial|parking|hotel|school)\b',typ+' '+name))
        if incompatible and not conflict: continue
        if area < (500 if medical else 1500) or dist>300: continue
        overlap=geom.intersection(mask).area/area
        if overlap>.25: continue
        nt=tokens(name); common=max((len(nt&tokens(x))/max(1,len(tokens(x))) for x in site['names']),default=0)
        match=bool(medical and nt and common>=.75)
        size=min(1,max(0,math.log(max(area,500)/500)/math.log(25000/500)))
        score=.55*math.exp(-dist/180)+.45*size+.15*medical+.15*match-.45*overlap-.12*conflict
        if medical and nt and common==0: score-=.13
        row=dict(building_id=bid,building_name=str(getattr(r,'name','')),building_type=str(getattr(r,'type','')),source=str(getattr(r,'source','')),area_m2=round(area,1),distance_m=round(dist,1),road_overlap=round(overlap,4),contains_pin=bool(geom.covers(pin)),medical_tag=medical,name_match=match,metadata_conflict=conflict,score=round(score,4),review_reason='Large healthcare-context polygon with conflicting metadata' if conflict else 'Expanded distance and large-building ranking; visual review required')
        ranked.append((score,row,geom))
    ranked.sort(key=lambda x:(-x[0],x[1]['distance_m'],x[1]['building_id']))
    # Collapse near-identical source outlines before comparing competing buildings.
    distinct=[]
    for item in ranked:
        g=item[2]
        if any(g.intersection(prev[2]).area/max(g.union(prev[2]).area,1)>.85 for prev in distinct): continue
        distinct.append(item)
        if len(distinct)>=3: break
    result['review_alternatives']=[x[1] for x in distinct]
    if not distinct: return result
    score,row,geom=distinct[0]
    margin=score-distinct[1][0] if len(distinct)>1 else None
    result['review_margin']=None if margin is None else round(margin,4)
    if score<.48 or (margin is not None and margin<.07): return result
    result['status']='REVIEW_CANDIDATE'; result['selected']=row
    result['geometry']=mapping(gpd.GeoSeries([geom],crs=crs).to_crs(4326).iloc[0])
    return result

def load_groups(root,manifest,kind):
    frames=[]; used=set()
    for archive in manifest['archives']:
        if archive['kind']!=kind or archive['status']!='PROCESSED': continue
        for layer in archive['layers']:
            name=layer.get('file')
            if not name or name in used: continue
            used.add(name); path=root/name
            if not path.is_file(): raise FileNotFoundError(path)
            cols=['oss_site_key','id','name','type','source'] if kind=='buildings' else ['oss_site_key','ROADCLASS','NBRLANES','STRUCTTYPE']
            frame=project_2d(gpd.read_file(path,layer='features',columns=cols),4326)
            if 'oss_site_key' not in frame or len(frame)!=layer['rows']: raise ValueError(f'Schema or row count differs from inventory: {path}')
            frames.append(frame)
    if not frames: return {}
    df=gpd.GeoDataFrame(pd.concat(frames,ignore_index=True),geometry='geometry',crs=4326)
    return {key:group.copy() for key,group in df.groupby('oss_site_key')}

def run(root,out):
    root=Path(root); out=Path(out); out.mkdir(parents=True,exist_ok=True)
    manifest=json.loads((root/'inventory.json').read_text())
    if not manifest.get('run_complete'): raise ValueError('Preparation incomplete')
    b=load_groups(root,manifest,'buildings'); r=load_groups(root,manifest,'roads')
    results=[]; features=[]
    for i,s in enumerate(manifest['sites'],1):
        res=rank_site(s,b.get(s['site_key']),r.get(s['site_key'])); geom=res.pop('geometry',None)
        if geom: features.append({'type':'Feature','geometry':geom,'properties':{**{k:res[k] for k in ('site_key','province','names','status')},**res['selected'],'method':VERSION,'verified':False}})
        results.append(res)
        if i%100==0: print(f'{i}/{len(manifest["sites"])} sites ranked')
    summary=dict(Counter(x['status'] for x in results)); data={'method':VERSION,'reference_csv_sha256':manifest.get('reference_csv_sha256'),'radius_m':manifest.get('radius_m'),'summary':summary,'sites':results,'note':'Heuristic reference-guided candidates, not verified hospital roofs or AI detections.'}
    for fn,obj in [('matches.json',data),('candidate_footprints.geojson',{'type':'FeatureCollection','features':features})]:
        temp=out/(fn+'.tmp'); temp.write_text(json.dumps(obj,ensure_ascii=False,allow_nan=False)); temp.replace(out/fn)
    print('RESULT:',json.dumps(summary)); return data
