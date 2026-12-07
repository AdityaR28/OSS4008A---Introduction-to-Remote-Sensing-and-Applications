"""Official ODHF/ODB/NRN footprint tracing, with no live OSM/Overture fallback.
The national data are reference-centred extracts, not full-province building coverage.
"""
import hashlib, json, math, re
from pathlib import Path
from functools import lru_cache
import official_hospital_match as matcher
import geopandas as gpd
import pandas as pd
import shapely as sh
from shapely.geometry import Point, shape
from pyproj import Geod

TRACE_VERSION='official_trace_v1'
GEOD=Geod(ellps='WGS84')
STATUSES={'NO_BUILDINGS':'No building footprint data at this location.', 'NO_ROADS':'No road data at this location.', 'NO_USABLE_ROADS':'No usable road geometry at this location.', 'AMBIGUOUS':'Several plausible buildings; no reliable outline selected.', 'NO_PLAUSIBLE_CANDIDATE':'No sufficiently plausible building outline.', 'NO_COVERAGE':'Outside the prepared building/road coverage.'}

def digest(path):
    h=hashlib.sha256()
    with Path(path).open('rb') as f:
        for b in iter(lambda:f.read(1024*1024),b''): h.update(b)
    return h.hexdigest()

class OfficialTracer:
    def __init__(self, root, reference_csv):
        self.root=Path(root)
        manifest_path=self.root/'inventory.json'
        self.manifest_digest=digest(manifest_path)
        self.manifest=json.loads(manifest_path.read_text())
        if not self.manifest.get('run_complete'):raise ValueError('Geographic data preparation incomplete')
        if self.manifest['reference_csv_sha256']!=digest(reference_csv):raise ValueError('Hospital reference dataset differs from the prepared geographic inventory')
        self.sites={s['site_key']:s for s in self.manifest['sites']}
        self.by_province={}
        for archive in self.manifest['archives']:
            if archive.get('status')!='PROCESSED':continue
            for layer in archive['layers']:
                name=layer.get('file')
                if not name:continue
                if Path(name).name!=name or not (self.root/name).is_file():raise ValueError('Missing or invalid processed layer: '+str(name))
                self.by_province.setdefault((archive['province'],archive['kind']),[]).append(name)
        self.precomputed={}
        path=self.root/'official_trace_cache.json'
        if path.is_file():
            try:
                cache=json.loads(path.read_text())
                if (cache['inventory_sha256']==self.manifest_digest and cache['matcher_sha256']==digest(matcher.__file__) and cache['method']==matcher.VERSION and set(cache['sites'])==set(self.sites)):
                    self.precomputed=cache['sites']
            except (OSError,ValueError,TypeError,KeyError):pass

    def nearest(self,lat,lon,maximum):
        found=[]
        for key,s in self.sites.items():
            d=abs(GEOD.inv(lon,lat,float(s['longitude']),float(s['latitude']))[2])
            if d<=maximum:found.append((d,key))
        return sorted(found)

    @lru_cache(maxsize=40)
    def rows(self,key,kind):
        if not re.fullmatch(r'[0-9a-f]{16,64}',key):raise ValueError('Invalid inventory site key')
        site=self.sites[key]
        cols=['oss_site_key','id','name','type','source'] if kind=='buildings' else ['oss_site_key','ROADCLASS','NBRLANES','STRUCTTYPE']
        frames=[]
        for name in self.by_province.get((site['province'],kind),[]):
            frame=gpd.read_file(self.root/name,layer='features',columns=cols,where=f"oss_site_key = '{key}'")
            if not frame.empty:frames.append(matcher.project_2d(frame,4326))
        if not frames:return None
        return gpd.GeoDataFrame(pd.concat(frames,ignore_index=True),geometry='geometry',crs=4326)

    def restricted(self,site,buildings,roads,radius,minimum):
        if buildings is None or buildings.empty:return matcher.rank_site(site,buildings,roads)
        lon,lat=site['longitude'],site['latitude'];crs=f'EPSG:{32600+min(60,max(1,int((lon+180)//6)+1))}'
        p=gpd.GeoSeries([Point(lon,lat)],crs=4326).to_crs(crs).iloc[0]
        b=matcher.project_2d(buildings,crs)
        clean=[matcher.polygons(g) for g in b.geometry]
        keep=[g is not None and not g.is_empty and g.area>=minimum and g.distance(p)<=radius for g in clean]
        if not any(keep):return {'status':'NO_PLAUSIBLE_CANDIDATE'}
        b=b.loc[keep].copy();b=b.set_geometry(gpd.GeoSeries([g for g,k in zip(clean,keep) if k],index=b.index,crs=crs))
        # Do not weaken the validated ranking or remove the road mask.
        return matcher.rank_site(site,matcher.project_2d(b,4326),roads)

    def response(self,result,scope):
        status=result.get('status','NO_PLAUSIBLE_CANDIDATE');geom=result.get('geometry');selected=result.get('selected')
        if status not in ('CANDIDATE','REVIEW_CANDIDATE') or not geom or not selected:
            return {'ok':True,'status':status,'features':[],'message':STATUSES.get(status,'No reliable outline selected.'),'scope':scope}
        g=shape(geom)
        if g.geom_type not in ('Polygon','MultiPolygon') or g.is_empty or not g.is_valid:
            return {'ok':True,'status':'NO_PLAUSIBLE_CANDIDATE','features':[],'message':'Invalid source boundary; no outline displayed.','scope':scope}
        return {'ok':True,'status':status,'scope':scope,'features':[{'type':'Feature','geometry':geom,'properties':{**selected,'status':status,'method':matcher.VERSION,'verified':False}}], 'source':'Statistics Canada ODB v3 + National Road Network','message':'Unverified reference-guided building candidate.'}

    @lru_cache(maxsize=256)
    def trace_reference(self,lat,lon,automatic,radius,minimum):
        # Coordinates come from the server-side ODHF record, not arbitrary browser data.
        near=self.nearest(lat,lon,2)
        if not near:return self.response({'status':'NO_COVERAGE'},'hospital')
        key=near[0][1];site=self.sites[key]
        if automatic and key in self.precomputed:return self.response(self.precomputed[key],'hospital')
        b,r=self.rows(key,'buildings'),self.rows(key,'roads')
        result=matcher.rank_site(site,b,r) if automatic else self.restricted(site,b,r,radius,minimum)
        return self.response(result,'hospital')

    def trace_circle(self,lat,lon,radius,minimum):
        # The prepared dataset contains only the 500m neighbourhoods of known hospitals.
        near=self.nearest(lat,lon,float(self.manifest['radius_m'])+radius)
        if not near:return self.response({'status':'NO_COVERAGE'},'area')
        b=[];r=[]
        for _,key in near:
            for kind,frames in [('buildings',b),('roads',r)]:
                frame=self.rows(key,kind)
                if frame is not None:frames.append(frame)
        def merge(frames):
            if not frames:return None
            f=gpd.GeoDataFrame(pd.concat(frames,ignore_index=True),geometry='geometry',crs=4326)
            # Collapse duplicate extracts of the very same source geometry.
            return f.loc[~f.geometry.to_wkb().duplicated()].copy()
        site=dict(site_key='drawn-area',province='',latitude=lat,longitude=lon,names=[])
        result=self.restricted(site,merge(b),merge(r),radius,minimum)
        return self.response(result,'area')
