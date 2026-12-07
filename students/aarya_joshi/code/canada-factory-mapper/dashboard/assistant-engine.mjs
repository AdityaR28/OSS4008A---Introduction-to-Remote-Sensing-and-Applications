/* The small Python-trained intent model runs here without an API key or LLM.
   Model scores select an intent; all counts come from the real facility API. */
export const fold = text => String(text).normalize('NFKD').replace(/[\u0300-\u036f]/g,'').toLowerCase();
export function predictIntent(text, model) {
  const counts = new Map();
  for(const token of (fold(text).match(/[a-z0-9]+/g)||[])) {
    if(!model.stopwords.includes(token)&&token in model.idf)counts.set(token,(counts.get(token)||0)+1);
  }
  const vector=Object.fromEntries([...counts].map(([t,n])=>[t,(1+Math.log(n))*model.idf[t]]));
  const norm=Math.hypot(...Object.values(vector));
  if(norm)for(const t in vector)vector[t]/=norm;
  const scores=Object.entries(model.centroids).map(([intent,c])=>[intent,Object.entries(vector).reduce((s,[t,v])=>s+v*(c[t]||0),0)]).sort((a,b)=>b[1]-a[1]);
  return {intent:scores[0][1]>=model.similarity_threshold?scores[0][0]:'unknown',similarity:scores[0][1]};
}
const provinces={AB:'alberta',BC:'british columbia',MB:'manitoba',NB:'new brunswick',NL:'newfoundland and labrador',NS:'nova scotia',ON:'ontario',PE:'prince edward island',QC:'quebec',SK:'saskatchewan'};
const sectors={
  'Aluminum':['aluminum','aluminium'],
  'Cement, Lime and Other Non-Metallic Minerals':['cement','lime','non metallic minerals','glass'],
  'Chemicals':['chemicals','chemical'], 'Iron and Steel':['steel','iron'],
  'Metals (Except Aluminum and Iron and Steel)':['other metals','non ferrous'],
  'Other Manufacturing':['other manufacturing'], 'Plastics and Rubber':['plastics','plastic','rubber'],
  'Pulp and Paper':['paper','pulp'], 'Transportation Equipment Mfg.':['automotive','transportation','vehicles','vehicle'],
  'Wood Products':['wood','lumber','sawmill']
};
const phrase = (text, value) => (' '+text.replace(/[^a-z0-9]+/g,' ')+' ').includes(' '+value.replace(/[^a-z0-9]+/g,' ')+' ');
const values = params => Object.fromEntries(Object.entries(params||{}).filter(([k,v])=>['q','province','sector','pilot','bbox'].includes(k)&&typeof v==='string'&&v.length<=200));

export class MapAssistant {
  constructor(model, metadata, query) {this.model=model;this.metadata=metadata;this.query=query;}
  async respond(message, context={}) {
    if(typeof message!=='string'||!message.trim()||message.length>600)throw Error('Enter a map question of 1–600 characters.');
    const text=fold(message), prediction=predictIntent(message,this.model);
    let filters=values(context.filters), changed=false;
    const result=(reply,extra={})=>({reply,intent:prediction.intent,similarity:prediction.similarity,
      mode:'trained_intent_classifier',general_purpose_llm:false,ai_detections:false,...extra});
    const help='Ask me to show factories in Ontario, count the pilot sites, summarize the selection, explain a selected facility, clear filters, or “analyze selected area” after selecting a pilot or drawing a small box. I use a small trained intent model and API counts, not a general-purpose LLM.';
    // Explicit vision commands are bounded actions, not inventory-filter synonyms.
    if(/^(analy[sz]e (the )?selected area|detect factories( in (this|the selected) (area|box))?|run (the )?(vision model|image detector))\W*$/.test(text.trim()))
      return result('Starting the real GEE/PyTorch vision pipeline for your selected site or box. Results are unreviewed proposals, not confirmed factories.',{intent:'vision_command',action:'run_vision'});
    if(/\b(detect|detection|detections)\b/.test(text)&&/\b(ontario|quebec|canada|alberta|province|country)\b/.test(text))
      return result('A whole province/country is too large for live image inference. Zoom in and draw a box of at most 5 km per side, then ask “analyze selected area”. Inventory filtering is a separate task.');
    if(/\b(how many|count)\b/.test(text)&&/\b(proposals|detections)\b/.test(text))
      return result(`${context.vision?.proposalCount||0} unreviewed vision proposals are currently shown. This is not a verified factory count or accuracy measurement.`);
    if(prediction.intent==='reset')return result('Cleared the map filters. Showing the national manufacturing candidate inventory.',{filters:{},apply:true});
    if(prediction.intent==='status')return result('The inventory backend, map controls, and chatbot work. The Python/Colab version integrates real GEE imagery with a pretrained Grounding DINO vision model. A custom Canadian-factory detector is not trained, and Canadian detection accuracy is not measured. Inventory points and model proposals are separate. The class dashboard merge still needs access.');
    if(prediction.intent==='help')return result(help);
    if(prediction.intent==='selected') {
      const p=context.selected?.properties;
      return result(p?`${p.company}: ${p.facility}, ${p.city}, ${p.province}. NPRI ${p.facility_id}; ${p.sector}; reporting year ${p.report_year}. Coordinates: ${p.latitude}, ${p.longitude}. This is an inventory point awaiting image review; its NAICS field is ${p.naics}.`:'Select a facility marker or inspect a table row first, then ask about the selected facility.');
    }
    if(prediction.intent==='imagery')return result('GEE supplies the Sentinel-2 satellite layer in the Python/Colab version. Run the notebook authentication and preview check, then select a pilot site and use View satellite imagery. A satellite image is not a detector result. The private hosted snapshot demo does not authenticate GEE.');
    const provinceMatches=Object.entries(provinces).filter(([code,name])=>phrase(text,name)||new RegExp('\\b'+code+'\\b').test(message));
    if(provinceMatches.length>1)return result('Choose one province at a time, or clear filters to summarize the national dataset.');
    if(provinceMatches.length){filters.province=provinceMatches[0][0];delete filters.q;delete filters.bbox;delete filters.pilot;changed=true;}
    const sectorMatches=Object.entries(sectors).filter(([label,aliases])=>aliases.some(alias=>phrase(text,alias)));
    if(sectorMatches.length>1&&prediction.intent!=='summary')return result('I found more than one sector. Choose one sector button, or ask for a sector summary of the current selection.');
    if(sectorMatches.length===1){filters.sector=sectorMatches[0][0];changed=true;}
    const isPilot=/\bpilot\b/.test(text)||/toronto\W+hamilton/.test(text);
    if(isPilot){filters.pilot='1';delete filters.q;delete filters.bbox;changed=true;}
    if(!isPilot) {
      const cities=this.metadata.cities.filter(city=>{
        const name=fold(city);
        // Quebec can name a province and a city. Province takes precedence unless
        // the user explicitly requests the city; never silently narrow a province.
        const namesProvince=provinceMatches.some(([,province])=>name===province);
        return phrase(text,name)&&(!namesProvince||phrase(text,name+' city')||phrase(text,'city of '+name));
      }).sort((a,b)=>b.length-a.length);
      if(cities.length){filters.q=cities[0];delete filters.bbox;delete filters.pilot;changed=true;}
    }
    if(/\b(this|current|visible) (area|box|map area)\b/.test(text)) {
      const bbox=context.filters?.bbox||context.viewport?.join(',');
      if(!bbox)return result('Draw a box or use the Map area button first, then ask about that area.');
      filters.bbox=bbox;changed=true;
    }
    if(prediction.intent==='unknown'&&!changed)return result('I could not match that to a supported map task. '+help);
    if(prediction.intent==='filter'&&!changed)return result('Tell me a province, city, manufacturing sector, or pilot area to show. You can also select a box directly on the map.');
    const params=new URLSearchParams({...filters,limit:'5000'});
    const data=await this.query(params);
    if(data.returned!==data.total)throw Error('The selection is larger than the chatbot summary limit. Narrow the map filters.');
    const sectorCounts={},provinceCounts={};
    for(const {properties:p} of data.features){sectorCounts[p.sector]=(sectorCounts[p.sector]||0)+1;provinceCounts[p.province]=(provinceCounts[p.province]||0)+1;}
    const top=Object.entries(sectorCounts).sort((a,b)=>b[1]-a[1]);
    const scope=[filters.province,filters.q,filters.sector,filters.pilot==='1'?'pilot sites':'',filters.bbox?'selected map area':''].filter(Boolean).join(' · ')||'Canada';
    let reply=`${data.total.toLocaleString('en-CA')} manufacturing candidates match ${scope}. These are NPRI ${this.metadata.summary.report_year} reference records, not AI detections.`;
    if(prediction.intent==='summary')reply+=top.length?' Largest sectors: '+top.slice(0,3).map(([name,n])=>`${name}: ${n}`).join('; ')+'.':' No facilities match this selection.';
    return result(reply,{filters,apply:changed,count:data.total,breakdown:prediction.intent==='summary'?top.slice(0,5):[]});
  }
}
