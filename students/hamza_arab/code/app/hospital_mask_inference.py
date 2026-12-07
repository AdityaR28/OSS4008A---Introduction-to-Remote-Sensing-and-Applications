"""Runtime-only RGB U-Net inference and reference-agreement evaluation. No training."""
from pathlib import Path
from typing import Any
from urllib.parse import urlparse
from io import BytesIO
import math,json,hashlib,tempfile
import numpy as np
import requests
from PIL import Image
import rasterio
from rasterio.transform import from_bounds
from rasterio.features import shapes
from shapely.geometry import shape,box,Point,mapping
from shapely.ops import transform,unary_union
from pyproj import Transformer
from scipy.optimize import linear_sum_assignment
SOURCE=ONTARIO_IMAGERY_SERVICE='https://ws.geoservices.lrc.gov.on.ca/arcgis5/rest/services/AerialImagery/GEO_Imagery_Data_Service_2023to2027/ImageServer'
LICENSE=IMAGERY_LICENSE_URL='https://data.ontario.ca/dataset/open-ontario-imagery'
NB_IMAGERY_SERVICE='https://geonb.snb.ca/image/rest/services/Imagery/HighResolution_Imagery/ImageServer'
NB_LICENSE_URL='https://www.gnb.ca/en/campaign/geonb/data-catalogue/orthoimagery.html'
RUN_PATH='official_mask_training/a7fa3201b9d4f658/run_0539c48a24c3'
EXPECTED_EXPORT='6e5c44b122ac396851db2b42c4b36bdd564ed43f25979caab370d6c3ff3067de'
EXPECTED_SPLIT='8625304bd6c806d31fd0673930390cac4ca8d5233fca9657392bbc2189502960'
PROJ=Transformer.from_crs(4326,3857,always_xy=True).transform
REV=Transformer.from_crs(3857,4326,always_xy=True).transform
MIN_AREA_M2=100.0
MATCH_IOU=.50

def sha(p):
    h=hashlib.sha256()
    with Path(p).open('rb') as f:
        for b in iter(lambda:f.read(1048576),b''):h.update(b)
    return h.hexdigest()

def _mercator_extent(lat: float, lon: float, ground_width_m: float) -> tuple[float, float, float, float]:
    if not (-85 < lat < 85 and -180 <= lon <= 180):
        raise ValueError("Invalid latitude/longitude")
    if not 60 <= ground_width_m <= 1500:
        raise ValueError("Requested ground width must be 60..1500 meters")
    center_x, center_y = Transformer.from_crs("EPSG:4326", "EPSG:3857", always_xy=True).transform(lon, lat)
    half = (ground_width_m / max(math.cos(math.radians(lat)), .01)) / 2
    return center_x - half, center_y - half, center_x + half, center_y + half

def download_ontario_chip(
    lat: float, lon: float, image_path: str | Path, geotiff_path: str | Path,
    ground_width_m: float = 320, image_size: int = 640,
    session: Any | None = None, service_url: str = ONTARIO_IMAGERY_SERVICE,
) -> dict[str, Any]:
    """Request one image from a registered official ArcGIS ImageServer and georeference.

    Uses REST exportImage f=json extent metadata. Fails rather than assuming an
    image's geolocation or silently accepting transparent/no-data pixels.
    """
    if not (256 <= image_size <= 1024):
        raise ValueError("Image size should be 256..1024 pixels")
    if service_url not in (SOURCE, NB_IMAGERY_SERVICE):
        raise ValueError("Must use an explicit trusted HTTPS ArcGIS ImageServer URL")
    http = session if session is not None else requests.Session()
    bbox = _mercator_extent(float(lat), float(lon), float(ground_width_m))
    result = http.get(service_url.rstrip("/") + "/exportImage", params={
        "f": "json", "bbox": ",".join(f"{v:.3f}" for v in bbox),
        "bboxSR": 3857, "imageSR": 3857, "size": f"{image_size},{image_size}",
        "format": "png32", "adjustAspectRatio": "false",
        "interpolation": "RSP_BilinearInterpolation",
    }, timeout=80, headers={"User-Agent": "OSS4008-HospitalDetector-Educational/1.0"})
    result.raise_for_status()
    info = result.json()
    if "error" in info:
        raise RuntimeError(f"ArcGIS imagery service error: {info['error']}")
    extent = info.get("extent") or {}
    sr = extent.get("spatialReference") or {}
    if sr.get("wkid", sr.get("latestWkid")) not in (3857, 102100, 102113):
        raise ValueError("Image service did not return the requested EPSG:3857 extent")
    bounds = [extent.get(k) for k in ("xmin", "ymin", "xmax", "ymax")]
    if any(not isinstance(v, (int, float)) or not math.isfinite(v) for v in bounds):
        raise ValueError("ArcGIS response has no trustworthy geographic image extent")
    url = info.get("href", "")
    parsed = urlparse(url)
    if parsed.scheme != "https" or not parsed.hostname:
        raise ValueError("Image service did not return a safe HTTPS image link")
    # An ArcGIS image export may use a temporary subdomain on the same provider.
    host=parsed.hostname.lower()
    allowed=(host=="gov.on.ca" or host.endswith(".gov.on.ca") or host=="arcgis.com" or host.endswith(".arcgis.com")) if service_url==SOURCE else (host=="geonb.snb.ca" or host.endswith(".snb.ca"))
    if not allowed:
        raise ValueError("Image export link host is outside the registered provider domains")
    if max(abs(a-b) for a,b in zip(bounds,bbox)) > max(5, (bbox[2]-bbox[0])*.01):
        raise ValueError("Image service returned an unexpected geographic extent")
    r = http.get(url, timeout=80, headers={"User-Agent": "OSS4008-HospitalDetector-Educational/1.0"})
    r.raise_for_status()
    if len(r.content) > 14_000_000:
        raise ValueError("Unexpectedly large image export")
    with Image.open(BytesIO(r.content)) as raw:
        if raw.size != (image_size, image_size):
            raise ValueError(f"ImageServer returned {raw.size}, expected {(image_size, image_size)}")
        if "A" in raw.getbands():
            alpha = np.asarray(raw.getchannel("A"))
            if np.mean(alpha > 0) < .97:
                raise ValueError("Imagery is mostly transparent: likely outside service coverage")
        img = raw.convert("RGB")
    rgb = np.asarray(img)
    if rgb.std() < 3:
        raise ValueError("Image export appears blank or nearly uniform")
    image_path, geotiff_path = Path(image_path), Path(geotiff_path)
    image_path.parent.mkdir(parents=True, exist_ok=True)
    geotiff_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(image_path)
    transform = from_bounds(*bounds, width=image_size, height=image_size)
    with rasterio.open(geotiff_path, "w", driver="GTiff", width=image_size, height=image_size,
                       count=3, dtype="uint8", crs="EPSG:3857", transform=transform,
                       compress="deflate") as dest:
        dest.write(rgb.transpose(2, 0, 1))
    return {"image": str(image_path), "geotiff": str(geotiff_path),
            "extent": bounds, "size": image_size, "ground_width_m": ground_width_m,
            "service": service_url, "license_url": IMAGERY_LICENSE_URL if service_url==SOURCE else NB_LICENSE_URL}


# Optional, explicitly authorized local RGB orthophotos for any Canadian region.
# No map screenshots or display-only basemap tiles are used as model inputs.
def local_imagery_catalog(project):
    from rasterio.warp import transform_bounds
    folder=Path(project)/'03_Data'/'analysis_imagery'
    assets=[]
    if not folder.is_dir():return assets
    for p in sorted(folder.glob('*.tif'))+sorted(folder.glob('*.tiff')):
        try:
            meta=json.loads(p.with_suffix(p.suffix+'.json').read_text())
            if meta.get('analysis_allowed') is not True or not str(meta.get('attribution','')).strip() or not str(meta.get('source_url','')).startswith('https://') or not str(meta.get('license_url','')).startswith('https://'):continue
            with rasterio.open(p) as ds:
                from rasterio.enums import ColorInterp
                if not ds.crs or ds.count<3 or any(x!='uint8' for x in ds.dtypes[:3]) or tuple(ds.colorinterp[:3])!=(ColorInterp.red,ColorInterp.green,ColorInterp.blue):continue
                bounds=transform_bounds(ds.crs,3857,*ds.bounds,densify_pts=21)
                # Estimate ground sampling at the image centre; reject coarse rasters.
                _,lat=REV((bounds[0]+bounds[2])/2,(bounds[1]+bounds[3])/2)
                gsd=max((bounds[2]-bounds[0])/ds.width,(bounds[3]-bounds[1])/ds.height)*math.cos(math.radians(lat))
                if not 0<gsd<=1:continue
            st=p.stat();key='local:'+hashlib.sha256(json.dumps([str(p.resolve()),st.st_size,st.st_mtime_ns,meta],sort_keys=True).encode()).hexdigest()
            assets.append(dict(key=key,path=p,bounds=box(*bounds),label=str(meta['attribution'])[:250],gsd=gsd,license_url=meta['license_url']))
        except (OSError,ValueError,TypeError,rasterio.errors.RasterioError):continue
    return sorted(assets,key=lambda x:x['gsd'])

def download_local_chip(asset,lat,lon,im,tif,width,size=1024):
    from rasterio.vrt import WarpedVRT
    from rasterio.enums import Resampling,ColorInterp
    bounds=_mercator_extent(lat,lon,width);aff=from_bounds(*bounds,size,size)
    with rasterio.open(asset['path']) as ds:
        with WarpedVRT(ds,crs='EPSG:3857',transform=aff,width=size,height=size,resampling=Resampling.bilinear,add_alpha=ColorInterp.alpha not in ds.colorinterp) as vrt:
            rgb=vrt.read([1,2,3]);valid=vrt.dataset_mask()>0
    if not valid.all() or rgb.std()<3:raise ValueError('Local imagery does not fully cover this chip or is blank.')
    Image.fromarray(rgb.transpose(1,2,0)).save(im)
    with rasterio.open(tif,'w',driver='GTiff',width=size,height=size,count=3,dtype='uint8',crs='EPSG:3857',transform=aff,compress='deflate') as dest:dest.write(rgb)

def imagery_options(lat,lon,width,province,assets):
    # Keep the existing Ontario source and cache first. Province-free image-only
    # scans choose candidate services by approximate extent, not hospital pins.
    # Actual provider coverage and geographic extent are checked at download.
    opts=[]
    if province=='ON' or (province is None and 41.5<=lat<=57 and -95.3<=lon<=-73.7):
        opts.append(dict(key=SOURCE,label='Geospatial Ontario',service=SOURCE,license_url=LICENSE))
    if province=='NB' or (province is None and 44.5<=lat<=48.2 and -69.2<=lon<=-63.5):
        opts.append(dict(key=NB_IMAGERY_SERVICE,label='Service New Brunswick / GeoNB',service=NB_IMAGERY_SERVICE,license_url=NB_LICENSE_URL))
    extent=box(*_mercator_extent(lat,lon,width))
    opts.extend(a for a in assets if a['bounds'].covers(extent))
    return opts

def model_report(root):
    run=Path(root)/RUN_PATH
    report=json.loads((run/'training_report.json').read_text())
    prep=json.loads((run.parent/'preparation.json').read_text())
    export=run/'mask_model_torchscript.pt';split=run.parent/'dataset'/'split_manifest.csv'
    if report.get('status')!='TRAINED_PSEUDO_MASKS_NOT_VERIFIED' or report.get('export_sha256')!=EXPECTED_EXPORT or report.get('split_sha256')!=EXPECTED_SPLIT or prep.get('split_sha256')!=EXPECTED_SPLIT or prep.get('source')!=SOURCE:
        raise ValueError('Saved segmentation report or imagery source differs from reviewed run.')
    if not export.is_file() or sha(export)!=EXPECTED_EXPORT or sha(split)!=EXPECTED_SPLIT:raise ValueError('Saved segmentation model or split failed checksum verification.')
    pp=report['preprocessing']
    if pp!={'rgb':True,'size':512,'scale':'divide by 255','mean':[.485,.456,.406],'std':[.229,.224,.225],'output':'logits; sigmoid then threshold at .5'}:raise ValueError('Unsupported model preprocessing.')
    return report,export

def pieces(g):
    if g.is_empty:return []
    if g.geom_type=='Polygon':return [g]
    if hasattr(g,'geoms'):return [x for c in g.geoms for x in pieces(c)]
    return []

def clean(g):
    if not g.is_valid:g=g.buffer(0)
    return unary_union(pieces(g))

def load_refs(project):
    d=Path(project)/'03_Data';r=d/'hospital_subsets_v2';inv=json.loads((r/'inventory.json').read_text());c=json.loads((r/'official_trace_cache.json').read_text())
    if not inv.get('run_complete') or c['inventory_sha256']!=sha(r/'inventory.json') or inv['reference_csv_sha256']!=sha(d/'odhf_facilities.csv') or set(c['sites'])!={s['site_key'] for s in inv['sites']}:raise ValueError('Reference cache/inventory mismatch.')
    byid={};unknown=[];all_sites=[]
    for key,s in sorted(c['sites'].items(),key=lambda kv:(kv[1]['status']!='CANDIDATE',kv[0])):
        pt=Point(*PROJ(s['longitude'],s['latitude']));g=clean(transform(PROJ,shape(s['geometry']))) if s.get('geometry') else None
        name=' / '.join(s['names']);all_sites.append(dict(key=key,pt=pt,g=g,name=name,province=s['province']))
        if g is None or g.is_empty or s['status']!='CANDIDATE':
            unknown.append((name,g if g is not None and not g.is_empty else pt.buffer(100/max(.1,math.cos(math.radians(s['latitude']))))));continue
        bid=s['province']+':'+str(s['selected'].get('building_id') or key)
        if bid not in byid:byid[bid]=dict(key=key,bid=bid,g=g,name=name)
    return list(byid.values()),unknown,all_sites

def score_reference_agreement(predictions,refs,unknown,coverage,scope):
    # Only complete standard reference objects inside successful image coverage are eligible.
    eligible=[];excluded=[]
    for r in refs:
        if not r['g'].intersects(scope):continue
        if not scope.covers(r['g']) or not coverage.covers(r['g']):excluded.append((r['name'],r['g']));continue
        eligible.append(r)
    uncertain=[(name,g) for name,g in unknown if g.intersects(scope)]+excluded
    # One-to-one matching: prioritize number of valid matches, then total IoU.
    n,m=len(predictions),len(eligible);pairs=[]
    if n and m:
        a=np.zeros((n,m),dtype=float)
        for i,p in enumerate(predictions):
            for j,r in enumerate(eligible):
                g=r['g'];inter=p.intersection(g).area
                if inter:a[i,j]=inter/(p.area+g.area-inter)
        ri,ci=linear_sum_assignment(-(a>=MATCH_IOU).astype(float)*(min(n,m)+1)-a)
        pairs=[(int(i),int(j),float(a[i,j])) for i,j in zip(ri,ci) if a[i,j]>=MATCH_IOU]
    matched_i={i:(j,v) for i,j,v in pairs};matched_j={j for _,j,_ in pairs}
    statuses=[];unmatched=0;not_scored=0
    for i,p in enumerate(predictions):
        if i in matched_i:
            j,v=matched_i[i];statuses.append(dict(kind='matched',name=eligible[j]['name'],iou=v));continue
        if any(p.intersects(g) for _,g in uncertain) or p.boundary.intersects(scope.boundary) or p.boundary.intersects(coverage.boundary):
            statuses.append(dict(kind='uncertain',name='Uncertain reference or scan boundary'));not_scored+=1
        else:statuses.append(dict(kind='unmatched',name='No matching standard hospital footprint'));unmatched+=1
    missed=[r for j,r in enumerate(eligible) if j not in matched_j];tp=len(pairs);fn=len(missed)
    # Proxy precision only, because background is not verified nonhospital.
    return dict(matched=tp,unmatched=unmatched,missed=fn,unscored_predictions=not_scored,eligible_references=len(eligible),excluded_reference_objects=len(excluded),uncertain_reference_records=len(uncertain)-len(excluded),precision_proxy=tp/(tp+unmatched) if tp+unmatched else None,recall_proxy=tp/(tp+fn) if tp+fn else None,f1_proxy=2*tp/(2*tp+unmatched+fn) if 2*tp+unmatched+fn else None,match_iou=MATCH_IOU,missed_names=[r['name'] for r in missed]),statuses,missed

def scan(root,project,request,model,report,downloader=download_ontario_chip):
    import torch
    mode=request.get('mode','circle');refs,unknown,sites=load_refs(project);assets=local_imagery_catalog(project)
    plans=[];scopes=[];skipped_sites=0
    if mode=='reference_sites':
        supplied=request.get('sites');
        if not isinstance(supplied,list) or not 1<=len(supplied)<=1000:raise ValueError('Invalid hospital reference selection.')
        seen=set();selection=request.get('selection');limit_scope=None
        if selection is not None:
            la,lo,r=map(float,(selection['lat'],selection['lon'],selection['radius_m']))
            if not all(map(math.isfinite,(la,lo,r))) or not (41<=la<=84 and -142<=lo<=-52 and 0<r<=5500000):raise ValueError('Invalid Canadian selection circle.')
            xx,yy=PROJ(lo,la);limit_scope=Point(xx,yy).buffer(r/max(.1,math.cos(math.radians(la))),resolution=64)
        for row in supplied:
            lat,lon=float(row['lat']),float(row['lon'])
            if not (41<=lat<=84 and -142<=lon<=-52):skipped_sites+=1;continue
            pt=Point(*PROJ(lon,lat));s=min(sites,key=lambda r:r['pt'].distance(pt))
            if s['pt'].distance(pt)>15:
                skipped_sites+=1;continue # only existing Canadian reference sites
            if s['key'] in seen:continue
            if limit_scope is not None and not limit_scope.buffer(25).covers(s['pt']):
                skipped_sites+=1;continue
            seen.add(s['key']);g=s['g'];center=g.centroid if g is not None and not g.is_empty else s['pt'];lo,la=REV(center.x,center.y)
            if g is not None and not g.is_empty:
                x1,y1,x2,y2=g.bounds;center=Point((x1+x2)/2,(y1+y2)/2);lo,la=REV(center.x,center.y);width=max(320,max(x2-x1,y2-y1)*math.cos(math.radians(la))*1.5)
            else:width=320
            width=min(width,1500);plans.append((la,lo,width,s['province']));scopes.append(box(*_mercator_extent(la,lo,width)))
        if not plans:raise ValueError('No recognized Canadian hospital reference sites in this selection.')
    else:
        lat,lon,radius=float(request['lat']),float(request['lon']),float(request['radius_m'])
        if not all(map(math.isfinite,(lat,lon,radius))) or not (41<=lat<=84 and -142<=lon<=-52 and 20<=radius<=500):raise ValueError('Draw a 20–500 m radius circle in Canada.')
        x,y=PROJ(lon,lat);scale=1/max(.1,math.cos(math.radians(lat)));scope=Point(x,y).buffer(radius*scale,quad_segs=64);scopes=[scope]
        # 320 m ground-width chips; overlapping where multiple chips are required.
        width=320*scale;step=width*.8;n=max(1,math.ceil(max(0,2*radius*scale-width)/step)+1)
        for i in range(n):
            for j in range(n):
                cx=x+(i-(n-1)/2)*step;cy=y+(j-(n-1)/2)*step
                if box(cx-width/2,cy-width/2,cx+width/2,cy+width/2).intersects(scope):
                    lo,la=REV(cx,cy);plans.append((la,lo,320,None))
    scope=unary_union(scopes)
    if mode=='reference_sites' and limit_scope is not None:scope=scope.intersection(limit_scope)
    if scope.is_empty or scope.area<=0:raise ValueError('No hospital imagery intersects the selected area.')
    cover=[];raw=[];errors=[];cache_hits=0;sources_used={}
    device=next(model.parameters(),torch.empty(0)).device
    mean=torch.tensor([.485,.456,.406],device=device)[None,:,None,None];std=torch.tensor([.229,.224,.225],device=device)[None,:,None,None]
    with requests.Session() as session, tempfile.TemporaryDirectory(prefix='hospital_scan_') as tmp:
        # No raw project archive changes, training imagery untouched.
        for k,(la,lo,width,province) in enumerate(plans):
            try:
                options=imagery_options(la,lo,width,province,assets)
                if not options:raise ValueError('No approved analysis imagery is configured for this location.')
                last_error=None;used=None
                for opt in options:
                    try:
                        source=opt['key']
                        cache=Path(root)/'mask_inference_imagery_v1'/hashlib.sha256(json.dumps([source,round(la,7),round(lo,7),round(width,2),1024]).encode()).hexdigest()[:24]
                        im=cache/'rgb.png';tif=cache/'rgb.tif';meta=cache/'meta.json';valid=False
                        if meta.is_file() and im.is_file() and tif.is_file():
                            try:
                                z=json.loads(meta.read_text());valid=z['source']==source and z['image_sha']==sha(im) and z['tif_sha']==sha(tif)
                            except (OSError,ValueError,KeyError):pass
                        if valid:cache_hits+=1
                        else:
                            cache.mkdir(parents=True,exist_ok=True)
                            if 'service' in opt:downloader(la,lo,im,tif,ground_width_m=width,image_size=1024,session=session,service_url=opt['service'])
                            else:download_local_chip(opt,la,lo,im,tif,width)
                            meta.write_text(json.dumps(dict(source=source,image_sha=sha(im),tif_sha=sha(tif))))
                        used=opt;break
                    except Exception as e:last_error=e
                if used is None:raise RuntimeError('No usable imagery from configured sources: '+str(last_error))
                with rasterio.open(tif) as ds:
                    if ds.crs.to_epsg()!=3857:raise ValueError('Unexpected image CRS')
                    footprint=box(*ds.bounds);aff=from_bounds(*ds.bounds,512,512)
                with Image.open(im) as a:arr=np.asarray(a.convert('RGB').resize((512,512),Image.Resampling.BILINEAR)).copy()
                x=torch.from_numpy(arr).permute(2,0,1).unsqueeze(0).to(device).float()/255
                with torch.inference_mode():logits=model((x-mean)/std)
                if tuple(logits.shape)!=(1,1,512,512) or not torch.isfinite(logits).all():raise ValueError('Invalid segmentation output')
                mask=(logits[0,0].sigmoid().cpu().numpy()>=.5).astype('uint8')
                raw.extend(shape(g) for g,v in shapes(mask,mask=mask.astype(bool),transform=aff) if int(v)==1)
                cover.append(footprint)
                label=used['label'];entry=sources_used.setdefault(label,dict(chips=0,license_url=used['license_url']));entry['chips']+=1
            except Exception as e:errors.append(dict(tile=k+1,error=f'{type(e).__name__}: {str(e)[:180]}'))
    if not cover:raise RuntimeError('No usable imagery acquired: '+(errors[0]['error'] if errors else 'no chips'))
    coverage=unary_union(cover).intersection(scope);g=clean(unary_union(raw).intersection(coverage));pred=[]
    for poly in pieces(g):
        _,la=REV(poly.centroid.x,poly.centroid.y);factor=math.cos(math.radians(la))**2
        if poly.area*factor>=MIN_AREA_M2:pred.append(poly)
    stats,statuses,missed=score_reference_agreement(pred,refs,unknown,coverage,scope)
    # Identify known training-centre overlap, not a guarantee of independent test geography.
    import csv
    split_file=Path(root)/RUN_PATH;split_file=split_file.parent/'dataset'/'split_manifest.csv'
    exposure={key:set() for key in ('train','val','test')}
    if split_file.is_file():
        lookup={r['key']:r for r in sites}
        with split_file.open(newline='') as f:
            for row in csv.DictReader(f):
                site=lookup.get(row.get('site_id'));part=row.get('split')
                if site and part in exposure:
                    g=site['g'] if site['g'] is not None and not site['g'].is_empty else site['pt']
                    if g.intersects(scope):exposure[part].add(row['site_id'])
    stats['known_split_site_overlap']={k:len(v) for k,v in exposure.items()}
    features=[]
    def feat(g,props):return dict(type='Feature',geometry=mapping(transform(REV,g)),properties=props)
    for poly,props in zip(pred,statuses):features.append(feat(poly,props))
    for r in missed:features.append(feat(r['g'],dict(kind='missed',name=r['name'])))
    return dict(ok=True,mode=mode,features=features,predictions=len(pred),image_chips=len(cover),tiles_attempted=len(plans),skipped_sites=skipped_sites,cached=cache_hits,coverage_fraction=min(1,coverage.area/scope.area),errors=errors,agreement=stats,imagery_sources=sources_used,training_proxy_metrics=report['test_proxy_metrics'],note='Reference agreement only; incomplete labels and possible training-site overlap. Unmatched predictions are not confirmed false positives. Missed references are not confirmed false negatives. Model trained in Ontario; transfer to other regions is experimental. No independent accuracy claim.',min_area_m2=MIN_AREA_M2)
