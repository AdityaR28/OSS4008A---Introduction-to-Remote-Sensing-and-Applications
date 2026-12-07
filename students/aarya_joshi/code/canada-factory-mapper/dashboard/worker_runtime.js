/* Hosting adapter for Python-prepared snapshot artifacts. Never runs the model. */
/*__BUNDLE__*/
const headers = {'Cache-Control':'no-store','X-Content-Type-Options':'nosniff'};
const json = (body,status=200) => new Response(JSON.stringify(body),{status,headers:{...headers,'Content-Type':'application/json; charset=utf-8'}});
const fold = value => String(value).normalize('NFKD').replace(/[\u0300-\u036f]/g,'').toLowerCase();
const pilot = new Set(DATA.tiles.map(t=>String(t.facility_id)));
const byID = new Map(DATA.features.map(f=>[String(f.properties.facility_id),f]));
function query(params) {
  const allowed = new Set(['q','province','sector','pilot','bbox','limit','offset','format']);
  const value = (key,fallback='') => params.get(key) ?? fallback;
  for (const key of params.keys()) {
    if(!allowed.has(key))throw Error('Unsupported query parameter: '+key);
    if(params.getAll(key).length!==1)throw Error('Each parameter must occur once.');
  }
  const q=fold(value('q').trim()),province=value('province'),sector=value('sector');
  if(q.length>200)throw Error('Search must be at most 200 characters.');
  if(province&&!DATA.metadata.provinces.includes(province))throw Error('Unknown province code.');
  if(sector&&!DATA.metadata.sectors.includes(sector))throw Error('Unknown sector.');
  if(!['','0','1'].includes(value('pilot')))throw Error('pilot must be 0 or 1.');
  if(!['geojson','csv'].includes(value('format','geojson')))throw Error('format must be geojson or csv.');
  const limitRaw=value('limit','5000'),offsetRaw=value('offset','0');
  if(!/^[-+]?\d+$/.test(limitRaw)||!/^[-+]?\d+$/.test(offsetRaw))throw Error('limit and offset must be integers.');
  const limit=Number(limitRaw),offset=Number(offsetRaw);
  if(!Number.isSafeInteger(limit)||!Number.isSafeInteger(offset)||limit<1||limit>5000||offset<0)throw Error('limit must be 1-5000 and offset must be nonnegative.');
  let bbox=null;
  if(value('bbox')) {
    const raw=value('bbox').split(',');bbox=raw.map(Number);
    if(raw.some(s=>!s.trim())||bbox.length!==4||!bbox.every(Number.isFinite)||!(-180<=bbox[0]&&bbox[0]<bbox[2]&&bbox[2]<=180)||!(-90<=bbox[1]&&bbox[1]<bbox[3]&&bbox[3]<=90))throw Error('bbox must be west,south,east,north in valid WGS84 bounds.');
  }
  const matches=DATA.features.filter(f=>{
    const p=f.properties,[lon,lat]=f.geometry.coordinates;
    return (!province||p.province===province)&&(!sector||p.sector===sector)&&
      (value('pilot')!=='1'||pilot.has(String(p.facility_id)))&&
      (!q||fold(['facility_id','company','facility','city','province','sector'].map(k=>p[k]).join(' ')).includes(q))&&
      (!bbox||(bbox[0]<=lon&&lon<=bbox[2]&&bbox[1]<=lat&&lat<=bbox[3]));
  });
  return {type:'FeatureCollection',features:matches.slice(offset,offset+limit),total:matches.length,returned:matches.slice(offset,offset+limit).length,limit,offset,data_mode:'inventory_candidates',ai_detections:false};
}
function csv(result) {
  const fields=['facility_id','company','facility','city','province','sector','latitude','longitude','report_year','naics','source_naics_raw','label_status'];
  const escape = value => {
    let s=String(value??'');if(typeof value==='string'&&/^[=+@-]/.test(s))s="'"+s;
    return /[",\r\n]/.test(s)?'"'+s.replaceAll('"','""')+'"':s;
  };
  return [fields.join(','),...result.features.map(f=>fields.map(k=>escape(f.properties[k])).join(','))].join('\r\n')+'\r\n';
}
export default {async fetch(request) {
  if(request.method!=='GET')return json({error:'Read-only API. Use GET.'},405);
  const {pathname,searchParams}=new URL(request.url);
  if(pathname==='/'||pathname==='/index.html')return new Response(HTML,{headers:{...headers,'Content-Type':'text/html; charset=utf-8'}});
  if(pathname==='/app.js')return new Response(APP_JS,{headers:{...headers,'Content-Type':'application/javascript; charset=utf-8'}});
  if(pathname==='/styles.css')return new Response(CSS,{headers:{...headers,'Content-Type':'text/css; charset=utf-8'}});
  if(pathname==='/assistant.css')return new Response(ASSISTANT_CSS,{headers:{...headers,'Content-Type':'text/css; charset=utf-8'}});
  if(pathname==='/assistant-engine.mjs')return new Response(ASSISTANT_ENGINE,{headers:{...headers,'Content-Type':'application/javascript; charset=utf-8'}});
  if(pathname==='/vision-ui.mjs')return new Response(VISION_UI,{headers:{...headers,'Content-Type':'application/javascript; charset=utf-8'}});
  if(pathname==='/vision.css')return new Response(VISION_CSS,{headers:{...headers,'Content-Type':'text/css; charset=utf-8'}});
  if(pathname==='/api/vision/status')return json({ready:false,enabled:false,mode:'hosted_snapshot',notice:'Live PyTorch vision requires the authenticated Colab runtime.'});
  if(pathname==='/api/vision/demo')return DATA.vision_demo?json({...DATA.vision_demo,assets:undefined}):json({error:'No recorded case.'},404);
  if(['/api/vision/demo/source.png','/api/vision/demo/annotated.png'].includes(pathname)){
    const bytes=DATA.vision_demo?.assets[pathname.split('/').pop()];
    return bytes?new Response(Uint8Array.from(atob(bytes),c=>c.charCodeAt(0)),{headers:{...headers,'Content-Type':'image/png'}}):json({error:'No recorded asset.'},404);
  }
  if(pathname==='/api/vision/demo/proposals.geojson')return DATA.vision_demo?json(DATA.vision_demo.result):json({error:'No recorded case.'},404);
  if(pathname==='/api/health')return json({ok:true,api_version:'1'});
  if(pathname==='/api/status')return json(DATA.status);
  if(pathname==='/api/summary')return json(DATA.metadata);
  if(pathname==='/api/assistant')return json(DATA.assistant);
  if(pathname==='/api/tiles')return json({requests:DATA.tiles});
  if(pathname==='/api/imagery')return json({error:'Live imagery is available only in the authenticated Python/Colab server. This hosted demo serves the prepared reference snapshot.',code:'EARTH_ENGINE_NOT_READY'},503);
  if(pathname.startsWith('/api/facilities/')){const f=byID.get(pathname.split('/').pop());return json(f||{error:'Facility not found'},f?200:404);}
  if(pathname==='/api/facilities') {
    try {const result=query(searchParams);
      return searchParams.get('format')==='csv'?new Response(csv(result),{headers:{...headers,'Content-Type':'text/csv; charset=utf-8','Content-Disposition':'attachment; filename="factory_candidates.csv"'}}):json(result);
    } catch(error){return json({error:error.message,code:'INVALID_QUERY'},400);}
  }
  return json({error:'Route not found'},404);
}};
