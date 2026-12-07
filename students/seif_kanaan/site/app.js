/* Canada Explorer: dated public imagery, national disaster pins, timeline scrubber, bilingual UI, and synchronized map comparisons. */
'use strict';
const $ = id => document.getElementById(id === 'dataset' ? 'imagery-layer' : id);
const GIBS = 'https://gibs.earthdata.nasa.gov/wmts/epsg3857/best/';
const GIBS_WMS = 'https://gibs.earthdata.nasa.gov/wms/epsg3857/best/wms.cgi';

const DATASETS = {
 viirs:{
  id:'VIIRS_NOAA20_CorrectedReflectance_TrueColor',name:'VIIRS NOAA-20',min:'2018-01-05',zoom:9,ext:'jpeg',
  resolution:'500 m',frequency:'Daily',palette:'true',title:'True colour',swatch:'viirs',
  description:'Natural-colour NOAA-20 imagery for broad-area orientation. MODIS provides 250 m displays with some coarser native channels.',
  description_fr:'Imagerie NOAA-20 en couleurs naturelles pour l’orientation générale. MODIS offre un affichage à 250 m.'
 },
 terra:{
  id:'MODIS_Terra_CorrectedReflectance_TrueColor',name:'MODIS Terra',min:'2000-02-24',zoom:9,ext:'jpeg',
  resolution:'250 m',frequency:'Daily',palette:'true',title:'True colour',swatch:'natural',
  description:'Morning natural-colour view for land, water, snow, smoke and clouds. Visible channels include coarser native measurements.',
  description_fr:'Vue matinale en couleurs naturelles des terres, eaux, neiges, fumées et nuages.'
 },
 aqua:{
  id:'MODIS_Aqua_CorrectedReflectance_TrueColor',name:'MODIS Aqua',min:'2002-07-03',zoom:9,ext:'jpeg',
  resolution:'250 m',frequency:'Daily',palette:'true',title:'True colour',swatch:'aqua',
  description:'Afternoon natural-colour view. Compare with a Terra pass to see how cloud, smoke and shadows changed over the day.',
  description_fr:'Vue d’après-midi en couleurs naturelles. Comparez avec Terra pour observer l’évolution des nuages et de la fumée.'
 },
 falsecolor:{
  id:'MODIS_Terra_CorrectedReflectance_Bands721',name:'MODIS Terra · bands 7-2-1',min:'2000-02-24',zoom:9,ext:'jpeg',
  resolution:'250 m display',frequency:'Daily',palette:'false',title:'False colour · 7–2–1',swatch:'false-colour',
  description:'Shortwave infrared, near infrared and red distinguish water, vegetation and possible burn scars. The SWIR input is coarser.',
  description_fr:'L’infrarouge à ondes courtes (SWIR), le proche infrarouge et le rouge distinguent eau, végétation et cicatrices de feu.'
 },
 hotspots:{
  id:'VIIRS_NOAA20_Thermal_Anomalies_375m_All',name:'VIIRS NOAA-20 · thermal anomalies',min:'2020-01-01',
  zoom:8,ext:'png',wms:true,resolution:'375 m',frequency:'Daily',palette:'hotspots',title:'Active fire hotspots',swatch:'fire',
  description:'Day and night thermal detections appear as red points on a dark reference map. Other heat sources can also trigger detections.',
  description_fr:'Les détections thermiques de jour et de nuit apparaissent en rouge sur la carte de référence sombre.'
 },
 nbr:{
  name:'Sentinel-2 / Landsat',min:'2013-04-11',scene:true,resolution:'20–30 m',frequency:'Event scene',
  palette:'nbr',title:'Normalized Burn Ratio',swatch:'burn',
  description:'A and B show separate NBR images. Use Show dNBR in Period B to see where NBR changed between dates.',
  description_fr:'A et B affichent des images NBR distinctes. Activez dNBR en période B pour visualiser le changement.'
 },
 ndwi:{
  name:'Sentinel-2 / Landsat',min:'2013-04-11',scene:true,resolution:'10–30 m',frequency:'Event scene',
  palette:'ndwi',title:'Water index · NDWI',swatch:'water',
  description:'The green and near-infrared reflectance ratio highlights possible surface water. Compare matched optical scenes to assess change.',
  description_fr:'Le rapport vert / proche infrarouge met en évidence l’eau de surface probable.'
 },
 sar:{
  name:'Sentinel-1 · RTC',min:'2014-10-01',scene:true,resolution:'10 m grid',frequency:'Event scene',
  palette:'sar',title:'Radar backscatter',swatch:'radar',
  description:'C-band radar observes through clouds and darkness. Smooth open water often appears dark, and radar shadow can look similar.',
  description_fr:'Le radar en bande C observe à travers les nuages et l’obscurité. L’eau libre calme apparaît sombre.'
 },
 'sar-vh-difference':{
  name:'Sentinel-1 · VH',min:'2014-10-01',scene:true,radarDifference:true,resolution:'10 m grid',frequency:'Event scene',
  palette:'sar-change',title:'VH backscatter difference',swatch:'radar-change',
  description:'Subtracts baseline VH backscatter from the comparison on the same radar track. The colours show the change in dB.',
  description_fr:'Soustrait la rétrodiffusion VH de référence de la scène comparée sur la même orbite (en dB).'
 },
 'sar-vv-repeat':{
  name:'Sentinel-1 · VV',min:'2014-10-01',scene:true,radarDifference:true,resolution:'10 m grid',frequency:'Event scene',
  palette:'sar-change',title:'Pre-event VV repeat difference',swatch:'radar-change',
  description:'Uses two passes before the selected event to show how much VV backscatter varied ahead of it.',
  description_fr:'Compare deux passages avant l’événement pour mesurer la variation naturelle en polarisation VV.'
 },
 ndsi:{
  id:'MODIS_Terra_NDSI_Snow_Cover',name:'MODIS Terra · NDSI snow cover',min:'2000-02-24',zoom:8,ext:'png',
  resolution:'500 m',frequency:'Daily',palette:'ndsi',title:'Snow & ice cover · NDSI',swatch:'snow',
  description:'NASA’s optical snow-cover index helps track seasonal snow and ice. Cloud, darkness and no-decision pixels have separate classes.',
  description_fr:'L’indice optique NDSI de la NASA suit l’enneigement et la glace saisonnière.'
 },
 ndvi:{
  id:'MODIS_Terra_L3_NDVI_Monthly',name:'MODIS Terra · NDVI',min:'2000-03-01',zoom:7,ext:'png',
  resolution:'1 km',frequency:'Monthly',palette:'ndvi',title:'Vegetation index',swatch:'vegetation',
  description:'Monthly normalized difference vegetation index. Higher values generally indicate greener vegetation. Compare the same season for recovery.',
  description_fr:'Indice mensuel de végétation normalisé (NDVI). Les valeurs élevées indiquent une végétation plus dense.'
 },
 sentinel:{
  name:'Sentinel-2 true colour',min:'2015-06-23',scene:true,resolution:'10 m',frequency:'Event scene',
  palette:'true',title:'Sentinel-2 true colour',swatch:'optical',
  description:'Local 10 m optical imagery for event-scale detail under clear skies.',
  description_fr:'Imagerie optique locale à 10 m pour l’observation détaillée par temps clair.'
 }
};

/* Accurate coordinates & bounds from data/places.json and case-studies/maps/*.html */
const DISASTERS = {
 wildfire:{
  id:'wildfire',
  year:2023,
  accent:'#ff7849',
  center:[49.95,-119.64],
  bounds:[[49.78,-119.85],[50.12,-119.43]],
  layer:'falsecolor',
  before:'2023-08-10',
  after:'2023-09-12',
  timelineStart:'2023-08-05',
  timelineEnd:'2023-09-20',
  timelineStep:3,
  caseStudy:'case-studies/index.html',
  en:{
   name:'McDougall Creek Wildfire',
   location:'West Kelowna, British Columbia',
   sensor:'MODIS 7-2-1 · Sentinel-2 dNBR',
   method:'False Colour SWIR/NIR (7-2-1) & dNBR',
   takeaway:'Healthy forest appears vivid green before the August 15 ignition; deep red-brown patches after the fire mark charred canopy and exposed soil along Okanagan Lake.'
  },
  fr:{
   name:'Feu de forêt de McDougall Creek',
   location:'West Kelowna, Colombie-Britannique',
   sensor:'MODIS 7-2-1 · Sentinel-2 dNBR',
   method:'Fausses couleurs SWIR/PIR (7-2-1) et dNBR',
   takeaway:'La forêt saine apparaît vert vif avant le 15 août ; les zones brun-rouge après l’incendie révèlent la canopée brûlée et le sol exposé près du lac Okanagan.'
  }
 },
 flood:{
  id:'flood',
  year:2021,
  accent:'#38bdf8',
  center:[49.125,-122.15],
  bounds:[[49.0,-122.4],[49.25,-121.9]],
  layer:'falsecolor',
  before:'2021-10-25',
  after:'2021-11-18',
  timelineStart:'2021-10-25',
  timelineEnd:'2021-12-02',
  timelineStep:3,
  caseStudy:'case-studies/flood.html',
  en:{
   name:'Lower Fraser Flood',
   location:'Sumas Prairie & Abbotsford, British Columbia',
   sensor:'MODIS 7-2-1 · Sentinel-1 SAR',
   method:'False Colour SWIR/NIR & Sentinel-1 VV SAR',
   takeaway:'Following the November 2021 atmospheric river, dark navy/black water expands across low-lying farmland in Sumas Prairie—best tracked through cloud cover with Sentinel-1 radar.'
  },
  fr:{
   name:'Inondation du bas Fraser',
   location:'Prairie Sumas et Abbotsford, Colombie-Britannique',
   sensor:'MODIS 7-2-1 · Sentinel-1 SAR',
   method:'Fausses couleurs SWIR/PIR et SAR VV Sentinel-1',
   takeaway:'Après la rivière atmosphérique de novembre 2021, l’eau sombre s’étend sur les terres basses de la prairie Sumas ; le radar Sentinel-1 permet de la suivre sous les nuages.'
  }
 },
 earthquake:{
  id:'earthquake',
  year:2025,
  accent:'#c084fc',
  center:[60.55,-139.785],
  bounds:[[60.45,-139.97],[60.65,-139.6]],
  layer:'viirs',
  before:'2025-11-28',
  after:'2025-12-10',
  timelineStart:'2025-11-16',
  timelineEnd:'2025-12-22',
  timelineStep:3,
  caseStudy:'case-studies/earthquake.html',
  en:{
   name:'Hubbard Glacier Earthquake',
   location:'Mount King George, Yukon',
   sensor:'VIIRS True Colour · Sentinel-1 VV/VH',
   method:'Sentinel-1A VV/VH Radar Backscatter Change',
   takeaway:'Radar amplitude changes around Mount King George highlight rough surface deposits on low-slope glacier terrain after the December 2025 quake, while snow and melt remain competing factors.'
  },
  fr:{
   name:'Séisme du glacier Hubbard',
   location:'Mont King George, Yukon',
   sensor:'VIIRS couleurs réelles · Sentinel-1 VV/VH',
   method:'Changement de rétrodiffusion radar VV/VH Sentinel-1A',
   takeaway:'Les variations d’amplitude radar autour du mont King George mettent en évidence des dépôts rugueux sur les glaciers à faible pente après le séisme de décembre 2025.'
  }
 },
 tornado:{
  id:'tornado',
  year:2025,
  accent:'#2dd4bf',
  center:[48.795,-92.475],
  bounds:[[48.765,-92.55],[48.825,-92.4]],
  layer:'falsecolor',
  before:'2025-07-15',
  after:'2025-08-18',
  timelineStart:'2025-07-06',
  timelineEnd:'2025-08-25',
  timelineStep:4,
  caseStudy:'case-studies/tornado.html',
  en:{
   name:'Law Lake Tornado',
   location:'Law Lake, Northwestern Ontario',
   sensor:'MODIS 7-2-1 · Sentinel-2 NDVI/NBR',
   method:'False Colour SWIR/NIR & Dual-Index Canopy Change',
   takeaway:'Comparing pre- and post-event summer reflectance reveals candidate boreal canopy loss along the documented tornado corridor, analyzed at 20 m scale in the Sentinel-2 case study.'
  },
  fr:{
   name:'Tornade de Law Lake',
   location:'Law Lake, Nord-Ouest de l’Ontario',
   sensor:'MODIS 7-2-1 · Sentinel-2 NDVI/NBR',
   method:'Fausses couleurs SWIR/PIR et changement de canopée',
   takeaway:'La comparaison estivale avant/après met en évidence des pertes candidates de canopée boréale le long du corridor de la tornade, détaillées à 20 m dans l’étude Sentinel-2.'
  }
 }
};

const I18N = {
 en:{
  skip_map:'Skip to satellite map',
  toggle_controls:'Toggle map controls',
  app_title:'Canada Explorer',
  app_subtitle:'Canadian Disasters Monitor',
  hazard_canada:'Canada',
  hazard_wildfire:'Wildfire',
  hazard_flood:'Flood',
  hazard_earthquake:'Earthquake',
  hazard_tornado:'Tornado',
  assistant_btn:'Explorer assistant',
  assistant_title:'Explorer assistant',
  assistant_intro:'Ask about any Canadian disaster case study, satellite spectral index (dNBR, SAR backscatter, NDVI), or how to interpret the current map comparison.',
  try_asking:'TRY ASKING',
  prompt_wildfire:'How does dNBR reveal the 2023 McDougall Creek burn scar?',
  prompt_flood:'Why use Sentinel-1 radar for the 2021 Lower Fraser flood?',
  prompt_earthquake:'What changed on Mount King George after the 2025 Hubbard quake?',
  prompt_tornado:'How is the 2025 Law Lake tornado canopy loss detected?',
  assistant_placeholder:'Ask about layers, dates, or disasters…',
  map_controls:'Map controls',
  location_title:'Location',
  search_placeholder:'Search anywhere in Canada',
  all_canada:'All of Canada',
  select_area:'Select area',
  cancel_selection:'Cancel selection',
  area_hint:'Search a place, enter coordinates, or select an area.',
  imagery_layer_title:'Imagery layer',
  optgroup_general:'General View',
  optgroup_wildfire:'Wildfire',
  optgroup_flood:'Flood & Water',
  optgroup_veg:'Vegetation & Recovery',
  opt_viirs:'True Colour – Sharpest View (VIIRS NOAA-20)',
  opt_terra:'True Colour – Morning Pass (MODIS Terra)',
  opt_aqua:'True Colour – Afternoon Pass (MODIS Aqua)',
  opt_falsecolor:'Fire & Flood Detection – False Colour 7-2-1 (MODIS Terra)',
  opt_hotspots:'Active Fire Hotspots – Thermal Anomalies (VIIRS)',
  opt_ndsi:'Snow & Ice Cover – NDSI (MODIS Terra)',
  opt_ndvi:'Vegetation & Burn Recovery – Monthly NDVI (MODIS Terra)',
  optgroup_radar_change:'Radar Change',
  optgroup_highres:'High-Res Event View (10m)',
  opt_nbr:'Burn Severity – NBR / dNBR (Sentinel-2 / Landsat)',
  opt_ndwi:'Water Index – NDWI (Sentinel-2 / Landsat)',
  opt_sar:'Cloud-Penetrating Radar – SAR (Sentinel-1)',
  opt_sar_vh:'VH Backscatter Difference – Comparison − Baseline (Sentinel-1)',
  opt_sar_vv:'Pre-event VV Repeat Difference – Baseline Check (Sentinel-1)',
  opt_sentinel:'High-Res Optical – True Colour (Sentinel-2)',
  sar_pol:'Radar polarisation',
  comparison_title:'Comparison',
  period_a:'PERIOD A',
  period_b:'PERIOD B',
  date_hint:'Date and dataset changes apply automatically.',
  mode_swipe:'Swipe',
  mode_split:'Side by side',
  mode_single:'Single',
  retry_imagery:'Retry imagery',
  explore_case_studies:'Explore case studies',
  export_record:'Export comparison record',
  save_snapshot:'Save snapshot (PNG)',
  copy_link:'Copy shareable link',
  imagery_opacity:'Overlay opacity',
  recommended:'Recommended',
  ask_spot:'Ask AI about this spot',
  data_methods:'Data & methods',
  footer_sub:'Remote sensing & applications',
  badge_before:'Before',
  badge_after:'After',
  canada_wide:'CANADA-WIDE EXPLORATION',
  provinces_territories:'13 provinces & territories',
  imagery_layers:'Imagery layers',
  summary_kicker:'Change Summary',
  summary_method:'Detection method',
  summary_dates:'Acquisition dates',
  open_case_study:'Open full case study ↗',
  legend_btn:'Legend',
  imagery_legend:'Imagery legend',
  bar_swipe:'Swipe comparison',
  bar_split:'Linked maps · pan either view',
  bar_single:'Single view · Period A',
  bar_single_b:'Single view · Period B',
  timeline_label:'Progression',
  obs_note:'Dated observations · not a live feed',
  about_nat_title:'National imagery',
  about_nat_body:'NASA GIBS provides the dated MODIS and VIIRS observations. Optical visibility depends on clouds, smoke, snow, and coverage. Active Fire Hotspots marks detected heat sources. The NDSI and NDVI legends show snow cover and vegetation greenness on their respective product scales.',
  about_cs_title:'Case studies',
  about_cs_body:'Explore saved wildfire, flood, earthquake and tornado maps with their original satellite layers.',
  about_src_title:'Sources & attribution',
  about_edu:'For educational use. Online imagery and catalogues require an internet connection.',
  view_on_map:'Jump to map view →',
  filter_placeholder:'Place or year',
  newest_first:'newest first',
  events_suffix:'events',
  case_study_tag:'Case study',
  no_events_match:'No events match this filter.'
 },
 fr:{
  skip_map:'Aller à la carte satellite',
  toggle_controls:'Afficher ou masquer les contrôles',
  app_title:'Explorateur Canada',
  app_subtitle:'Moniteur des catastrophes canadiennes',
  hazard_canada:'Canada',
  hazard_wildfire:'Feu de forêt',
  hazard_flood:'Inondation',
  hazard_earthquake:'Séisme',
  hazard_tornado:'Tornade',
  assistant_btn:'Assistant',
  assistant_title:'Assistant Explorateur',
  assistant_intro:'Posez une question sur une étude de cas canadienne, un indice spectral (dNBR, rétrodiffusion SAR, NDVI) ou l’interprétation de la comparaison actuelle.',
  try_asking:'EXEMPLES DE QUESTIONS',
  prompt_wildfire:'Comment le dNBR révèle-t-il le feu de McDougall Creek (2023) ?',
  prompt_flood:'Pourquoi utiliser le radar Sentinel-1 pour l’inondation du bas Fraser (2021) ?',
  prompt_earthquake:'Qu’est-ce qui a changé au mont King George après le séisme de Hubbard (2025) ?',
  prompt_tornado:'Comment la perte de canopée de la tornade de Law Lake (2025) est-elle détectée ?',
  assistant_placeholder:'Questions sur les couches, dates ou événements…',
  map_controls:'Contrôles de la carte',
  location_title:'Lieu',
  search_placeholder:'Rechercher partout au Canada',
  all_canada:'Tout le Canada',
  select_area:'Sélectionner une zone',
  cancel_selection:'Annuler la sélection',
  area_hint:'Recherchez un lieu, entrez des coordonnées ou tracez une zone.',
  imagery_layer_title:'Couche d’imagerie',
  optgroup_general:'Vue générale',
  optgroup_wildfire:'Feux de forêt',
  optgroup_flood:'Inondations et eau',
  optgroup_veg:'Végétation et reprise',
  opt_viirs:'Couleurs réelles – Vue nette (VIIRS NOAA-20)',
  opt_terra:'Couleurs réelles – Passage matinal (MODIS Terra)',
  opt_aqua:'Couleurs réelles – Passage après-midi (MODIS Aqua)',
  opt_falsecolor:'Détection feu et eau – Fausses couleurs 7-2-1 (MODIS Terra)',
  opt_hotspots:'Points chauds actifs – Anomalies thermiques (VIIRS)',
  opt_ndsi:'Neige et glace – NDSI (MODIS Terra)',
  opt_ndvi:'Végétation et reprise – NDVI mensuel (MODIS Terra)',
  optgroup_radar_change:'Changement radar',
  optgroup_highres:'Vue haute résolution (10 m)',
  opt_nbr:'Sévérité de brûlage – NBR / dNBR (Sentinel-2 / Landsat)',
  opt_ndwi:'Indice d’eau – NDWI (Sentinel-2 / Landsat)',
  opt_sar:'Radar pénétrant les nuages – SAR (Sentinel-1)',
  opt_sar_vh:'Différence de rétrodiffusion VH – Comparaison − Référence (Sentinel-1)',
  opt_sar_vv:'Différence répétée VV pré-événement – Vérification (Sentinel-1)',
  opt_sentinel:'Optique haute résolution – Couleurs réelles (Sentinel-2)',
  sar_pol:'Polarisation radar',
  comparison_title:'Comparaison',
  period_a:'PÉRIODE A',
  period_b:'PÉRIODE B',
  date_hint:'Les changements de date et de couche s’appliquent automatiquement.',
  mode_swipe:'Rideau',
  mode_split:'Côte à côte',
  mode_single:'Unique',
  retry_imagery:'Réessayer l’imagerie',
  explore_case_studies:'Explorer les études de cas',
  export_record:'Exporter la comparaison',
  save_snapshot:'Enregistrer un aperçu (PNG)',
  copy_link:'Copier le lien de partage',
  imagery_opacity:'Opacité de la couche',
  recommended:'Recommandé',
  ask_spot:'Demander à l’IA sur ce point',
  data_methods:'Données et méthodes',
  footer_sub:'Télédétection et applications',
  badge_before:'Avant',
  badge_after:'Après',
  canada_wide:'EXPLORATION NATIONALE',
  provinces_territories:'13 provinces et territoires',
  imagery_layers:'Couches d’imagerie',
  summary_kicker:'Résumé des changements',
  summary_method:'Méthode de détection',
  summary_dates:'Dates d’acquisition',
  open_case_study:'Ouvrir l’étude de cas complète ↗',
  legend_btn:'Légende',
  imagery_legend:'Légende d’imagerie',
  bar_swipe:'Comparaison par rideau',
  bar_split:'Cartes liées · déplacez une vue',
  bar_single:'Vue unique · Période A',
  bar_single_b:'Vue unique · Période B',
  timeline_label:'Chronologie',
  obs_note:'Observations datées · pas de flux en direct',
  about_nat_title:'Imagerie nationale',
  about_nat_body:'NASA GIBS fournit les observations datées MODIS et VIIRS. La visibilité optique dépend des nuages, de la fumée et de la neige. Les anomalies thermiques signalent des sources de chaleur détectées.',
  about_cs_title:'Études de cas',
  about_cs_body:'Explorez les cartes sauvegardées de feux de forêt, inondations, séismes et tornades avec leurs couches satellites originales.',
  about_src_title:'Sources et attribution',
  about_edu:'À usage éducatif. L’imagerie en ligne nécessite une connexion Internet.',
  view_on_map:'Voir sur la carte →',
  filter_placeholder:'Lieu ou année',
  newest_first:'plus récents d’abord',
  events_suffix:'événements',
  case_study_tag:'Étude de cas',
  no_events_match:'Aucun événement ne correspond.'
 }
};

const RECOMMENDED_LAYERS = {
 wildfire:['nbr','falsecolor','sentinel'],
 flood:['sar','ndwi','sar-vh-difference'],
 earthquake:['sar-vh-difference','sar','sentinel'],
 tornado:['sentinel','nbr','falsecolor']
};

const CANADA_BOUNDS = [[41.67,-141.01],[83.12,-52.64]];
const state = {
 mode:'swipe',
 singlePeriod:'a',
 opacity:1,
 active:null,
 activeDisaster:null,
 activeEventId:null,
 eventsCatalog:{wildfire:[],flood:[],earthquake:[],tornado:[]},
 lang:'en',
 places:[],
 boundary:null,
 roi:null,
 roiName:'All of Canada',
 layers:{a:null,b:null},
 selections:[],
 pins:[],
 highres:{a:null,b:null},
 drawing:false,
 drawStart:null,
 drawPreview:null,
 applySequence:0,
 eventPair:null,
 eventRequestMode:null,
 timelineDates:[],
 timelineTimer:null
};
var maps = {};
let syncing = false;
let toastTimer;
let comparisonTimer;
let archiveRequest;
let dateTargets;
let automaticDates=false;
let retryChoice;
let referenceLand;
const archiveDates=new Map(), recommendedDates=new Map(), sceneManifests=new Map();

function t(key){
 return (I18N[state.lang] && I18N[state.lang][key]) || I18N.en[key] || key;
}

function cached(cache,key){
 const entry=cache.get(key);
 if(!entry)return;
 cache.delete(key);
 if(Date.now()>entry.expires)return;
 cache.set(key,entry);
 return entry.value;
}
function remember(cache,key,value,limit=24){
 cache.set(key,{value,expires:Date.now()+12*60*1000});
 if(cache.size>limit)cache.delete(cache.keys().next().value);
}
const dateLocale = () => state.lang==='fr'?'fr-CA':'en-CA';
const dateFormat = d => new Intl.DateTimeFormat(dateLocale(),{day:'2-digit',month:'short',year:'numeric',timeZone:'UTC'}).format(new Date(d+'T12:00:00Z'));
const monthFormat = d => new Intl.DateTimeFormat(dateLocale(),{month:'long',year:'numeric',timeZone:'UTC'}).format(new Date(d+'T12:00:00Z'));
const dateLabel = (date,dataset) => dataset==='ndvi'?monthFormat(date):dateFormat(date);
const addDays = (iso,days) => {const d = new Date(iso+'T12:00:00Z');d.setUTCDate(d.getUTCDate()+days);return d.toISOString().slice(0,10);};
const today = () => new Date().toISOString().slice(0,10);
const normalizeDate = (iso,key) => key==='ndvi'?iso.slice(0,7)+'-01':iso;

function status(message,error=false){
 $('status').textContent=message;$('status').classList.toggle('error',error);
 const banner=$('map-status-banner');
 const bText=$('map-status-text');
 const bClose=$('map-status-close');
 if(banner&&bText){
  const text=(message||'').trim();
  const loading=!error&&/(?:…|\.{3}|loading|finding|checking|connecting|preparing|chargement|v[eé]rification)/i.test(text);
  banner.hidden=!text;
  banner.classList.toggle('is-loading',loading);
  banner.classList.toggle('is-error',Boolean(error&&text));
  bText.textContent=text;
  if(bClose)bClose.hidden=!error;
 }
 if(error&&!state.active&&!state.highres.a&&!state.highres.b){
  $('legend-text').textContent=state.lang==='fr'?'Cartographie de référence non datée':'Undated reference cartography';
  for(const period of ['a','b']){
   const label=$('map-date-'+period);
   if(label.textContent==='Pending')label.textContent=state.lang==='fr'?'Indisponible':'Unavailable';
  }
 }
}
function toast(message){$('toast').textContent=message;$('toast').hidden=false;clearTimeout(toastTimer);toastTimer=setTimeout(()=>$('toast').hidden=true,6500);}
async function fetchTimed(url,timeout=20000,requestedSignal){
 const deadline=AbortSignal.timeout(timeout);
 const signal=requestedSignal&&AbortSignal.any?AbortSignal.any([requestedSignal,deadline]):deadline;
 const response=await fetch(url,{signal});
 if(!response.ok)throw new Error('The data provider returned '+response.status+'.');
 return response;
}
function referenceStyle(feature,light){
 const colours=light?{land:'#ecebe6',water:'#c5cbd2'}:{land:'#3b424c',water:'#272a2f'};
 return {stroke:false,fillColor:feature.properties.water?colours.water:colours.land,fillOpacity:1};
}
function studyOutline(light){
 return light?{color:'#6f6148',fillColor:'#867448'}:{color:'#d5e9a9',fillColor:'#d6edaf'};
}
function makeMap(id){
 const m=L.map('map-'+id,{zoomControl:false,attributionControl:true,minZoom:2,maxZoom:15,worldCopyJump:false,maxBounds:[[-85.04,-190],[85.04,190]],maxBoundsViscosity:.8,zoomSnap:.25,preferCanvas:true});
 const reference=m.createPane('reference');reference.style.zIndex=210;reference.style.pointerEvents='none';
 referenceLand??=fetchTimed('data/reference-land.geojson').then(response=>response.json());
 referenceLand.then(data=>{
  m.referenceLandLayer=L.geoJSON(data,{
   pane:'reference',interactive:false,attribution:'Reference: <a href="https://www.naturalearthdata.com/">Natural Earth</a>',
   style:feature=>referenceStyle(feature,m.getContainer().classList.contains('burn-context'))
  }).addTo(m);
 }).catch(()=>{/* The neutral map background remains available. */});
 m.createPane('satellite');m.getPane('satellite').style.zIndex=250;
 m.createPane('context');m.getPane('context').style.zIndex=450;m.getPane('context').style.pointerEvents='none';
 m.createPane('pins');m.getPane('pins').style.zIndex=470;
 L.tileLayer('https://services.arcgisonline.com/ArcGIS/rest/services/Reference/World_Boundaries_and_Places/MapServer/tile/{z}/{y}/{x}',{pane:'context',maxZoom:15,maxNativeZoom:13,opacity:.7,noWrap:true,attribution:'Labels: Esri, HERE, Garmin, USGS'}).addTo(m);
 m.on('move',()=>{if(syncing)return;syncing=true;const other=maps[id==='a'?'b':'a'];if(other)other.setView(m.getCenter(),m.getZoom(),{animate:false});syncing=false;});
 m.on('mousemove',e=>{$('map-coordinates').textContent=`${Math.abs(e.latlng.lat).toFixed(3)}°${e.latlng.lat>=0?'N':'S'}  ${Math.abs(e.latlng.lng).toFixed(3)}°${e.latlng.lng>=0?'E':'W'}`;if(state.drawing&&state.drawStart)previewArea(e.latlng);});
 m.on('click',e=>{if(!state.drawing)return;if(!state.drawStart){state.drawStart=e.latlng;$('area-hint').textContent=state.lang==='fr'?'Cliquez sur le coin opposé. Échap annule.':'Now click the opposite corner. Escape cancels.';}else finishArea(e.latlng);});
 return m;
}

function updateSwipeBadges(){
 const key=$('dataset')?.value||'viirs';
 const a=state.highres.a?.observation?.date||state.active?.a||$('date-a')?.value;
 const b=state.highres.b?.observation?.date||state.active?.b||$('date-b')?.value;
 if($('swipe-date-a')&&a)$('swipe-date-a').textContent=dateLabel(a,key).toUpperCase();
 if($('swipe-date-b')&&b)$('swipe-date-b').textContent=dateLabel(b,key).toUpperCase();
}

function showCanada(animate=false){
 cancelDrawing();
 if(animate)maps.a.flyToBounds(CANADA_BOUNDS,{padding:[25,80],duration:0.85});
 else maps.a.fitBounds(CANADA_BOUNDS,{padding:[25,80],animate:false});
 if(!state.roi)$('area-label').textContent=t('all_canada');
}

function updateMode(mode){
 const previous=state.mode;
 const center=maps.a.getCenter(),zoom=maps.a.getZoom();state.mode=mode;
 $('map-workspace').classList.toggle('split-mode',mode==='split');$('map-workspace').classList.toggle('single-mode',mode==='single');$('map-workspace').classList.toggle('single-b',mode==='single'&&state.singlePeriod==='b');
 document.querySelectorAll('[data-mode]').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.mode===mode)));
 $('bar-title').textContent=mode==='swipe'?t('bar_swipe'):mode==='split'?t('bar_split'):(state.singlePeriod==='b'?t('bar_single_b'):t('bar_single'));
 $('swipe-control').hidden=mode!=='swipe';
 syncing=true;Object.values(maps).forEach(m=>{m.invalidateSize({pan:false});m.setView(center,zoom,{animate:false});});syncing=false;
 for(const p of ['a','b'])if(p==='a'||mode!=='single')state.highres[p]?.layer.redraw?.();
 updateImageryLegend();
 updateSwipe();
 updateSwipeBadges();
 updateEventControls();
 if(previous!==mode&&DATASETS[$('dataset').value]?.scene){
  const pendingPair=state.eventRequestMode&&state.eventRequestMode!=='single';
  const paired=state.eventPair?.periods.b;
  const useDifference=DATASETS[$('dataset').value].radarDifference;
  if((useDifference&&(previous==='single'||mode==='single'))||
     (previous==='single'&&!paired&&!pendingPair)||(mode==='single'&&pendingPair))queueComparison();
 }
}
function updateSwipe(){if(state.mode!=='swipe')return;const v=$('swipe').value;$('map-b').style.clipPath=`inset(0 0 0 ${v}%)`;$('swipe-line').style.left=v+'%';}
function updateDataset(){
 const key=$('dataset').value,d=DATASETS[key];
 $('dataset-resolution').textContent=d.resolution;
 $('dataset-frequency').textContent=d.frequency;
 $('dataset-description').textContent=(state.lang==='fr'&&d.description_fr)?d.description_fr:d.description;
 for(const p of ['a','b']){$('date-'+p).min=d.min;$('date-'+p).max=today();}
 $('date-hint').textContent=key==='ndvi'
  ?(state.lang==='fr'?'Cette couche compare des mois complets.':'This layer compares full months. You can change either month.')
  :t('date_hint');
 updateSwipeBadges();
}
function tileUrl(d,date){
 if(d.wms){
  const params=new URLSearchParams({service:'WMS',request:'GetMap',version:'1.1.1',srs:'EPSG:3857',
   layers:d.id,styles:'',format:'image/png',transparent:'true',width:'256',height:'256',time:date});
  return GIBS_WMS+'?'+params+'&bbox={bbox}';
 }
 return `${GIBS}${d.id}/default/${date}/GoogleMapsCompatible_Level${d.zoom}/{z}/{y}/{x}.${d.ext}`;
}
async function dateAvailable(d,date,signal){
 const monthly=d.frequency==='Monthly';
 const key=d.id+':'+date;
 const known=cached(archiveDates,key);
 if(known!==undefined)return known;
 const params=new URLSearchParams({SERVICE:'WMTS',REQUEST:'DescribeDomains',VERSION:'1.0.0',LAYER:d.id,TILEMATRIXSET:'GoogleMapsCompatible_Level'+d.zoom,TIME:monthly?'all':date+'/'+date});
 const xml=await(await fetchTimed(GIBS+'wmts.cgi?'+params.toString().replace(/%2F/gi,'/'),20000,signal)).text();
 const doc=new DOMParser().parseFromString(xml,'application/xml');
 if(doc.querySelector('parsererror')||doc.getElementsByTagNameNS('*','Exception').length)throw new Error('NASA could not verify this product date. Please retry.');
 const size=doc.getElementsByTagNameNS('*','Size')[0];
 if(!size)throw new Error('NASA returned an unexpected availability response. Please retry.');
 let available;
 if(monthly){
  const domains=Array.from(doc.getElementsByTagNameNS('*','Domain')).flatMap(n=>n.textContent.trim().split(','));
  available=domains.some(part=>{const [start,end,interval]=part.trim().split('/');if(!end)return start===date;return interval==='P1M'&&date>=start&&date<=end&&date.endsWith('-01');});
 }else available=Number(size.textContent)>0;
 if(available)remember(archiveDates,key,true,48);
 return available;
}
function createNationalLayer(dataset,date){
 const options={
  pane:'satellite',maxNativeZoom:dataset.zoom,maxZoom:15,minZoom:0,noWrap:true,tileSize:256,
  bounds:[[-85,-180],[85,180]],crossOrigin:'anonymous',
  attribution:'Imagery: <a href="https://nasa-gibs.github.io/gibs-api-docs/">NASA GIBS</a>'
 };
 if(dataset.wms){
  return L.tileLayer.wms(GIBS_WMS,{
   ...options,layers:dataset.id,format:'image/png',transparent:true,version:'1.1.1',time:date
  });
 }
 return L.tileLayer(tileUrl(dataset,date),options);
}
function activeHazardCategory(){
 if(state.activeDisaster&&RECOMMENDED_LAYERS[state.activeDisaster])return state.activeDisaster;
 const cat=$('comparison-settings')?.dataset?.category;
 return cat&&RECOMMENDED_LAYERS[cat]?cat:null;
}
function buildLayerButtons(dataset,container,onSelect){
 if(!container)return;
 container.replaceChildren();
 const cat=activeHazardCategory();
 const recs=new Set(cat?RECOMMENDED_LAYERS[cat]:[]);
 for(const group of dataset.querySelectorAll('optgroup')){
  const section=document.createElement('div');
  section.className='layer-category';
  const heading=document.createElement('h3');
  heading.textContent=group.label;
  section.appendChild(heading);
  for(const option of group.querySelectorAll('option')){
   const button=document.createElement('button');
   button.type='button';
   button.dataset.layer=option.value;
   button.setAttribute('aria-pressed',String(dataset.value===option.value));
   const swatch=document.createElement('i');
   swatch.className='layer-key '+(DATASETS[option.value]?.swatch||'natural');
   swatch.setAttribute('aria-hidden','true');
   const title=document.createElement('span');
   const [purpose,detail]=option.textContent.split(' – ');
   title.append(document.createTextNode(purpose));
   if(recs.has(option.value)){
    const badge=document.createElement('em');
    badge.className='rec-badge';
    badge.textContent=t('recommended');
    title.appendChild(badge);
   }
   const name=document.createElement('small');
   name.textContent=detail||'';
   title.appendChild(name);
   button.append(swatch,title);
   button.addEventListener('click',()=>{
    if(dataset.value!==option.value){
     dataset.value=option.value;
     dataset.dispatchEvent(new Event('change'));
    }
    if(onSelect)onSelect();
   });
   section.appendChild(button);
  }
  container.appendChild(section);
 }
}
function setupQuickLayers(dataset,layers){
 const toggle=layers.querySelector('summary');
 buildLayerButtons(dataset,layers.querySelector('.layer-choices'),()=>{
  layers.open=false;
  toggle.focus();
 });
 buildLayerButtons(dataset,$('sidebar-layer-choices'),null);
}
function displayedProduct(period){
 const highres=state.highres[period];
 if(highres){
  const product=highres.product;
  const metadata=DATASETS[product.key]||DATASETS.nbr;
  return {period,palette:product.key==='dnbr'?'dnbr':metadata.palette,title:metadata.title,...product};
 }
 if(!state.active||DATASETS[state.active.key]?.scene)return {period,key:'reference',palette:null,title:'Reference map',source:'Reference cartography'};
 const key=state.active.key,dataset=DATASETS[key];
 return {period,key,palette:dataset.palette,title:dataset.title,source:'NASA GIBS / '+dataset.name};
}
function updateBurnBackdrop(product){
 const map=maps[product.period];
 const container=map.getContainer();
 const light=product.key==='nbr'||product.key==='dnbr';
 if(container.classList.contains('burn-context')===light)return;
 container.classList.toggle('burn-context',light);
 map.referenceLandLayer?.setStyle(feature=>referenceStyle(feature,light));
 state.selections.find(selection=>selection.map===map)?.layer.setStyle(studyOutline(light));
}
function updateImageryLegend(){
 const periods=state.mode==='single'?['a']:['a','b'];
 const products=periods.map(displayedProduct);
 const first=products[0];
 const map=$('map-workspace');
 map.dataset.layerA=first.key;
 map.dataset.layerB=products[1]?.key||'';
 products.forEach(updateBurnBackdrop);
 for(const button of document.querySelectorAll('[data-layer]')){
  const key=button.dataset.layer;
  button.setAttribute('aria-pressed',String(products.some(product=>product.key===key||(product.key==='dnbr'&&key==='nbr'))&&
   !(key==='sar'&&DATASETS[state.eventPair?.layer]?.radarDifference)));
 }
 const mixed=products.some(product=>product.source!==first.source||product.key!==first.key);
 const change=products.some(product=>product.key==='dnbr');
 const radarChange=products.find(product=>DATASETS[product.key]?.radarDifference);
 $('legend-title').textContent=change?'BURN CHANGE · dNBR':radarChange?radarChange.title.toUpperCase():mixed?'MIXED DATASETS':first.title.toUpperCase();
 $('source-label').textContent=products.every(product=>product.source===first.source)?first.source:
  products.map(product=>product.period.toUpperCase()+': '+product.source).join(' · ');
 const colours=$('legend-colours');
 colours.replaceChildren();
 const sharedPalette=products.every(product=>product.palette===first.palette);
 const palettes=sharedPalette?[first]:(change||radarChange)?[...products].reverse():products;
 for(const product of palettes){
  if(!sharedPalette){
   const heading=document.createElement('p');
   heading.className='legend-period';
   heading.textContent=product.period.toUpperCase()+' · '+product.title;
   colours.appendChild(heading);
  }
  if(product.palette)colours.appendChild($('legend-'+product.palette).content.cloneNode(true));
 }
 const note=$('legend-text');
 if(change){
  note.textContent='A shows NBR. B shows A minus the later NBR where both dates have usable pixels. Pale gaps show the reference map.';
 }else if(radarChange){
  note.textContent='Comparison minus baseline in decibels over the valid overlap. The display scale is clipped at ±7 dB.';
 }else if(mixed){
  note.textContent=sharedPalette?'Both products use true colour. Sentinel-2 is limited to its scene footprint.':'Read each period using its product palette.';
 }else if(!first.palette){
  note.textContent=state.lang==='fr'?'Cartographie de référence non datée':'Undated reference cartography';
 }else if(first.note){
  note.textContent=first.note+(first.key==='sar'&&state.eventPair?.same_orbit===false?' The dates use different viewing geometry.':'');
 }else if(first.palette==='hotspots'){
  note.textContent='The dark basemap supplies geographic context. An empty area can also reflect observation gaps.';
 }else if(first.palette==='ndsi'){
  note.textContent='Snow-cover index on NASA’s 0–100 scale. Cloud and night classes show limited visibility.';
 }else if(first.key==='sentinel'){
  note.textContent='10 m RGB inside the scene footprint.';
 }else if(first.palette==='ndvi'){
  note.textContent='Monthly greenness · transparent areas have no displayed value.';
 }else{
  note.textContent=state.lang==='fr'?'Les couleurs varient selon la surface et l’atmosphère.':'Colours vary with surface and atmosphere.';
 }
}
function showCloud(period,value,kind){
 const label=$('map-cloud-'+period);
 const present=value!==null&&value!==undefined&&value!==''&&Number.isFinite(Number(value));
 label.hidden=!present;
 const qualifier=kind==='confidence'?'low confidence':'cloud';
 label.textContent=present?`${Number(value).toLocaleString(dateLocale(),{maximumFractionDigits:1})}% ${qualifier}`:'';
 label.title=kind==='confidence'?'Share of the area below high clear-sky confidence':
  kind==='scene'?'Estimated cloud cover across the full satellite scene':
  kind==='local'?'Estimated cloud or cloud shadow over sampled pixels':'Estimated daytime cloud cover over the sampled area';
}
function updateActiveLabels(){
 updateImageryLegend();
 updateEventControls();
 updateSwipeBadges();
 const cloud=state.active?.cloud;
 for(const period of ['a','b']){
  showCloud(period,cloud?.[period],cloud?.kind);
  if(!state.active)continue;
  const dateNode=$('map-date-'+period);
  dateNode.textContent=dateLabel(state.active[period],state.active.key).toUpperCase();
  dateNode.removeAttribute('title');
 }
 if(!state.active)return;
 const {key}=state.active;
 $('observation-note').textContent=key==='ndvi'
  ?(state.lang==='fr'?'Composites mensuels · pas de flux en direct':'Monthly composites · not a live feed')
  :t('obs_note');
}
function updateDisplayedLabels(){
 updateActiveLabels();const count=['a','b'].filter(p=>state.highres[p]).length;if(!count)return;
 for(const p of ['a','b']){
  const displayed=state.highres[p];
  if(!displayed)continue;
  const dateNode=$('map-date-'+p);
  const info=displayed.observation;
  const key=displayed.product.key;
  const radarChange=DATASETS[key]?.radarDifference;
  const title=key==='dnbr'?'dNBR':radarChange?`${info.polarization} change`:info.sensor||info.collection;
  dateNode.textContent=(radarChange&&state.mode==='single'?info.baseline_date+' → ':'')+info.date+' · '+title;
  dateNode.title=displayed.product.key==='dnbr'?'Period A NBR minus Period B NBR':
   [info.id,info.local_cloud_percent!=null?`${info.local_cloud_percent}% estimated local cloud or shadow`:null].filter(Boolean).join(' · ');
  showCloud(p,info.local_cloud_percent,'local');
 }
 $('observation-note').textContent=count===2||state.mode==='single'?'Selected acquisitions · gaps are unknown':'Mixed products · check source labels';
}
function clearHighres(){
 for(const p of ['a','b']){
  if(state.highres[p]){maps[p].removeLayer(state.highres[p].layer);state.highres[p]=null;}
  state.layers[p]?.setOpacity(1);
 }
 state.eventPair=null;
}
function cancelArchiveCheck(){
 clearTimeout(comparisonTimer);
 state.applySequence++;
 archiveRequest?.abort();
 archiveRequest=null;
 state.eventRequestMode=null;
}
function showImageryAction(label){
 const button=$('apply');
 button.hidden=!label;
 if(label)$('imagery-action-label').textContent=label;
}
function choiceLabel(key){
 const option=Array.from($('dataset').options).find(option=>option.value===key);
 return option?.textContent.split(' – ')[0]||'imagery';
}
function imageryChoice(){
 return {key:$('dataset').value,dates:currentDateTargets(),targets:dateTargets,
  auto:automaticDates,polarization:$('sar-polarization')?.value||''};
}
function restoreImageryChoice(choice){
 $('dataset').value=choice.key;
 $('date-a').value=choice.dates.a;
 $('date-b').value=choice.dates.b;
 $('sar-polarization').value=choice.polarization;
 automaticDates=choice.auto;
 dateTargets=choice.targets;
 updateDataset();
 updateEventControls();
}
function imageryFailed(message){
 retryChoice=imageryChoice();
 const shownChoice=state.eventPair?.choice||state.active?.choice;
 if(shownChoice){
  restoreImageryChoice(shownChoice);
  message+=` Showing ${choiceLabel(shownChoice.key)}.`;
 }
 status(message,true);
 showImageryAction(`Retry ${choiceLabel(retryChoice.key)}`);
}
function queueComparison(delay=220){
 cancelArchiveCheck();
 retryChoice=null;
 showImageryAction('');
 updateEventControls();
 updateSwipeBadges();
 status((state.lang==='fr'?'Chargement de ':'Loading ')+`${choiceLabel($('dataset').value)}…`);
 if(delay)comparisonTimer=setTimeout(applyComparison,delay);
 else applyComparison();
}

function currentDateTargets(){
 return {a:$('date-a').value,b:$('date-b').value};
}

function applyManualDates(){
 automaticDates=false;
 dateTargets=currentDateTargets();
 syncTimelineToPeriodB();
 updateSwipeBadges();
 if(state.activeDisaster)renderChangeSummary(DISASTERS[state.activeDisaster]);
 queueComparison();
}

function activeEvent(){
 const event=$('comparison-settings')?.dataset;
 return event?.eventDate&&state.roi?.contains([Number(event.lat),Number(event.lon)])?event:null;
}

function moveMonth(iso,offset){
 const month=new Date(iso.slice(0,7)+'-01T12:00:00Z');
 month.setUTCMonth(month.getUTCMonth()+offset);
 return month.toISOString().slice(0,10);
}

function localLayerDates(key,dates,event){
 let {a,b}=dates;
 if(key==='ndvi'&&a&&b){
  a=normalizeDate(a,key);b=normalizeDate(b,key);
  const swapped=dates.a>dates.b;
  let [before,after]=swapped?[b,a]:[a,b];
  if(event){
   const previous=moveMonth(event.eventDate,-1),next=moveMonth(event.eventDate,1);
   if(before>previous)before=previous;
   if(after<next)after=next;
  }else if(before===after){
   if(moveMonth(after,1)<=today())after=moveMonth(after,1);
   else before=moveMonth(before,-1);
  }
  [a,b]=swapped?[after,before]:[before,after];
 }
 return {a,b,note:['terra','aqua','falsecolor','viirs','ndsi'].includes(key)?'Local cloud coverage could not be checked.':''};
}

function cloudScreeningBounds(){
 const bounds=state.roi||maps.a.getBounds();
 const limits=state.roi?[[-85,-180],[85,180]]:CANADA_BOUNDS;
 const west=Math.max(limits[0][1],bounds.getWest()), east=Math.min(limits[1][1],bounds.getEast());
 const south=Math.max(limits[0][0],bounds.getSouth()), north=Math.min(limits[1][0],bounds.getNorth());
 if(east<=west||north<=south)return null;
 return [west,south,east,north];
}

async function autoNationalDates(key,dates,signal){
 const event=activeEvent();
 const fallback=localLayerDates(key,dates,event);
 if(!document.querySelector('meta[name="explorer-runtime"][content="python"]'))return fallback;
 const params=new URLSearchParams({layer:key,...dates});
 const bounds=cloudScreeningBounds();
 if(bounds)params.set('bbox',bounds.map(n=>n.toFixed(5)).join(','));
 if(event){
  params.set('event',event.eventDate);
  if(event.category)params.set('category',event.category);
 }
 const cacheKey=params.toString();
 const previous=cached(recommendedDates,cacheKey);
 if(previous)return previous;
 const timeout=AbortSignal.timeout(20000);
 let result,response;
 try{
  response=await fetch('api/imagery-dates?'+params,{
   signal:AbortSignal.any?AbortSignal.any([signal,timeout]):signal,
   cache:'no-store',headers:{Accept:'application/json'}
  });
  result=await response.json();
 }catch(error){
  if(signal.aborted)throw error;
  return fallback;
 }
 if(!response.ok){
  if(response.status===400&&result.error)throw new Error(result.error);
  return fallback;
 }
 if(result.verified&&(!result.cloud||(result.cloud.a!=null&&result.cloud.b!=null)))
  remember(recommendedDates,cacheKey,result);
 return result;
}

async function applyComparison(){
 cancelArchiveCheck();
 retryChoice=null;
 showImageryAction('');
 $('apply').disabled=false;
 const key=$('dataset').value,d=DATASETS[key];
 const useAuto=automaticDates;
 const targets=useAuto?dateTargets:currentDateTargets();
 let {a,b}=targets;
 const singleScene=d.scene&&!d.radarDifference&&state.mode==='single';
 if(!/^\d{4}-\d{2}-\d{2}$/.test(a)||(!singleScene&&!/^\d{4}-\d{2}-\d{2}$/.test(b))){
  status(singleScene?'Choose a valid date for period A.':'Choose a valid date for both periods.',true);return;
 }
 if(d.scene){
  const event=activeEvent();
  if(key==='sar-vv-repeat'&&!event){imageryFailed('Open a dated event to view a pre-event VV repeat.');return;}
  if(key==='sar-vv-repeat'&&!useAuto&&!(a<b&&b<event.eventDate)){
   status('Choose two dates in order before the event for the VV repeat.',true);return;
  }
  if(useAuto&&event&&!singleScene&&!d.radarDifference){
   const reversed=a>b;
   let [before,after]=reversed?[b,a]:[a,b];
   if(before>=event.eventDate)before=addDays(event.eventDate,-1);
   if(after<event.eventDate)after=event.eventDate;
   if(before<d.min&&event.eventDate>d.min)before=d.min;
   [a,b]=reversed?[after,before]:[before,after];
  }
  const automaticRadar=d.radarDifference&&useAuto&&event&&event.eventDate>d.min;
  if(!automaticRadar&&(a<d.min||(!singleScene&&b<d.min))||a>today()||(!singleScene&&b>today())){
   imageryFailed(`${choiceLabel(key)} is available from ${dateFormat(d.min)}.`);return;
  }
  if(!singleScene&&a===b){status('Choose two different dates to compare.',true);return;}
  return applyEventComparison(key,a,b,useAuto);
 }
 const sequence=state.applySequence;
 archiveRequest=new AbortController();
 $('apply').disabled=true;status(useAuto?(state.lang==='fr'?'Vérification des dates disponibles…':'Checking nearby imagery dates…'):(state.lang==='fr'?'Vérification des archives NASA…':'Checking both dates in NASA’s archive…'));
 try{
  const signal=archiveRequest.signal;
  const event=activeEvent();
  const planned=event?.dataset===key&&event.before===normalizeDate(a,key)&&event.after===normalizeDate(b,key);
  const chosen=useAuto?await autoNationalDates(key,targets,signal):{
   a:normalizeDate(a,key),b:normalizeDate(b,key),verified:planned&&event.datesVerified==='1',
   cloud:planned&&event.cloudKind?{a:event.cloudA,b:event.cloudB,kind:event.cloudKind}:null,
   timing_note:planned?event.timingNote:''
  };
  if(sequence!==state.applySequence)return;
  ({a,b}=chosen);
  if(a<d.min||b<d.min||a>today()||b>today())throw new Error(`This layer is available from ${dateFormat(d.min)}.`);
  if(a===b)throw new Error(key==='ndvi'?'Choose two different calendar months.':'Choose two different dates to compare.');
  const available=chosen.verified?[true,true]:await Promise.all([dateAvailable(d,a,signal),dateAvailable(d,b,signal)]);
  if(sequence!==state.applySequence)return;
  if(available.some(v=>!v)){const missing=available.map((v,i)=>v?null:dateLabel(i?b:a,key)).filter(Boolean).join(' and ');throw new Error(`No published imagery for ${missing}.`);}
  $('date-a').value=a;$('date-b').value=b;
  clearHighres();
  for(const p of ['a','b']){
   if(state.layers[p])maps[p].removeLayer(state.layers[p]);
   const layer=createNationalLayer(d,p==='a'?a:b);
   let failures=0;
   layer.on('tileerror',()=>{
    if(++failures<=1||sequence!==state.applySequence)return;
    status('Some imagery tiles are unavailable. Gaps do not indicate no change.',true);
    showImageryAction('Retry imagery');
   });
   layer.addTo(maps[p]);layer.setOpacity(state.opacity);state.layers[p]=layer;
  }
  state.active={key,a,b,cloud:chosen.cloud,choice:imageryChoice(),verifiedAt:new Date().toISOString(),
   availability:chosen.note||'Dates published globally; local clear coverage not verified'};
  updateActiveLabels();
  status(chosen.timing_note||'');
  if(key==='ndvi')toast('NDVI uses whole calendar months. Map labels show the actual composite months.');
 }catch(error){
  if(sequence!==state.applySequence)return;
  imageryFailed(error.message||`${choiceLabel(key)} couldn’t load.`);
 }finally{
  if(sequence===state.applySequence){archiveRequest=null;$('apply').disabled=false;}
 }
}
function eventBounds(bounds){
 if(!bounds)return null;
 const [west,south,east,north]=[bounds.getWest(),bounds.getSouth(),bounds.getEast(),bounds.getNorth()];
 const width=111.32*(east-west)*Math.cos((north+south)*Math.PI/360);
 const height=111.32*(north-south);
 return width>0&&height>0&&width<=75&&height<=75 ? [west,south,east,north] : null;
}

function updateEventControls(){
 const help=$('event-layer-help');
 if(!help)return;
 const key=$('dataset').value;
 const hasBounds=Boolean(eventBounds(state.roi));
 const pair=state.eventPair?.layer===key?state.eventPair:null;
 help.hidden=!DATASETS[key]?.scene||hasBounds;
 const sar=$('sar-polarization-control');
 if(sar)sar.hidden=key!=='sar';
 const delta=$('dnbr-preview');
 if(delta){
  const showingDelta=state.highres.b?.product?.key==='dnbr';
  delta.hidden=key!=='nbr'||state.mode==='single'||!pair?.periods.delta;
  delta.setAttribute('aria-pressed',String(showingDelta));
  delta.textContent=showingDelta?'Show Period B NBR':'Show dNBR in Period B';
 }
 if(help.hidden)return;
 help.textContent=state.roi
  ? 'Use Select area to draw a box up to 75 km wide and high.'
  : 'Search for a place or use Select area to load regional imagery.';
}

function sceneRecord(observation,layer,key){
 const titles={sentinel:'Sentinel-2 true colour',nbr:'Normalized Burn Ratio',dnbr:'Change in NBR (dNBR)',ndwi:'Normalized Difference Water Index',sar:'Sentinel-1 backscatter'};
 const notes={
  sentinel:'Clouds can obscure the ground. No data outside the acquisition footprint.',
  nbr:'Lower values can indicate burned or exposed ground. Pale gaps show the reference map where pixels were masked or outside coverage.',
  dnbr:'Period A minus Period B where both observations have valid pixels.',
  ndwi:'Higher values can indicate open water.',
  sar:'Low backscatter can indicate smooth water or radar shadow.'
 };
 const source=(observation.sensor||observation.collection)+(observation.polarization?' '+observation.polarization.toUpperCase():'');
 return {layer,observation,product:{key,title:titles[key]||DATASETS[key].title,source,note:notes[key]}};
}

async function requestEventScenes(params,signal){
 const deadline=Date.now()+150000;
 let pause=650;
 let retries=0;
 do{
  const timeout=AbortSignal.timeout(Math.max(1,Math.min(8000,deadline-Date.now())));
  let response;
  try{
   response=await fetch('api/scenes?'+params,{
    signal:AbortSignal.any?AbortSignal.any([signal,timeout]):signal,
    cache:'no-store',headers:{Accept:'application/json'}
   });
  }catch(error){
   if(signal.aborted||retries>=5||!['TimeoutError','TypeError'].includes(error.name))throw error;
  }
  const contentType=response?.headers.get('content-type')||'';
  const nonJsonServerError=Boolean(response&&response.status>=500&&!contentType.includes('application/json'));
  const temporary=!response||(([429,500,502,503,504].includes(response.status)||nonJsonServerError)&&retries<5);
  if(temporary)retries++;
  else if(response.status===202)retries=0;
  else{
   const json=await response.json().catch(()=>null);
   if(!json)throw new Error('The image server was temporarily busy or restarted. Please click Retry.');
   if(!response.ok){
    const detail=typeof json.error==='string'?json.error:typeof json.message==='string'?json.message:'Scene processing failed. Try another date or a smaller area.';
    throw new Error(detail);
   }
   return json;
  }
  await new Promise((resolve,reject)=>{
   const stop=()=>{
    clearTimeout(timer);
    reject(signal.reason||new Error('Scene request cancelled.'));
   };
   const retryAfter=Number(response?.headers.get('Retry-After'));
   const delay=temporary?Math.max(pause,Math.min(retryAfter*1000,4000)||1600):pause;
   const timer=setTimeout(()=>{signal.removeEventListener('abort',stop);resolve();},delay);
   if(signal.aborted)stop();else signal.addEventListener('abort',stop,{once:true});
  });
  pause=Math.min(pause+300,1700);
 }while(Date.now()<deadline);
 throw new Error('The scene is still processing. Use Retry scene to check again.');
}

async function applyEventComparison(key,a,b,useAuto){
 const bounds=eventBounds(state.roi);
 if(!bounds){
  $('controls').classList.add('open');
  updateEventControls();
  status(`Choose a study area to load ${choiceLabel(key)}.`);
  return;
 }
 const sequence=state.applySequence;
 const mode=state.mode;
 const controller=new AbortController();
 archiveRequest=controller;
 state.eventRequestMode=mode;
 const params=new URLSearchParams({layer:key,a,b,bbox:bounds.map(n=>n.toFixed(5)).join(','),
  mode:mode==='single'?'single':'split'});
 const event=activeEvent();
 if(event)params.set('event',event.eventDate);
 if(useAuto)params.set('auto','1');
 const polarization=$('sar-polarization')?.value;
 if(key==='sar'&&polarization)params.set('polarization',polarization);
 $('apply').disabled=true;
 status(useAuto&&key!=='sar'&&!DATASETS[key].radarDifference?
  `Finding clear images for ${choiceLabel(key)}…`:`Loading ${choiceLabel(key)}…`);
 const staged=[];
 const cacheKey=params.toString();
 try{
  const periods=mode==='single'?['a']:['a','b'];
  const prepare=manifest=>Promise.all(periods.map(async period=>{
   const observation=manifest.periods?.[period];
   if(!observation)throw new Error('No usable scene was returned for period '+period.toUpperCase()+'.');
   const layer=await window.HighResComparison.prepareEvent(observation,{signal:controller.signal,bounds:manifest.bounds});
   return {period,item:sceneRecord(observation,layer,observation.product||key)};
  }));
  let manifest=cached(sceneManifests,cacheKey),entries;
  if(!manifest&&mode==='single'){
   const pairedParams=new URLSearchParams(params);
   pairedParams.set('mode','split');
   const paired=cached(sceneManifests,pairedParams.toString());
   const image=paired?.periods[DATASETS[key].radarDifference?'b':'a'];
   if(image)manifest={...paired,periods:{a:image}};
  }
  if(manifest){
   try{entries=await prepare(manifest);}
   catch(error){
    if(controller.signal.aborted)throw error;
    sceneManifests.delete(cacheKey);
   }
  }
  if(!entries){
   manifest=await requestEventScenes(params,controller.signal);
   if(sequence!==state.applySequence)return;
   entries=await prepare(manifest);
   remember(sceneManifests,cacheKey,manifest,12);
  }
  if(sequence!==state.applySequence)return;
  for(const {period,item} of entries){
   item.layer.addTo(maps[period]);
   staged.push({period,layer:item.layer});
  }
  clearHighres();
  for(const {period,item} of entries){
   state.highres[period]=item;
   state.layers[period]?.setOpacity(0);
  }
  state.eventPair={...manifest,requested:{a,b},name:state.roiName};
  if(useAuto||DATASETS[key].radarDifference){
   const difference=entries.find(({item})=>DATASETS[item.product.key]?.radarDifference)?.item.observation;
   if(difference){
    $('date-a').value=difference.baseline_date;
    $('date-b').value=difference.comparison_date;
   }else for(const {period,item} of entries)$('date-'+period).value=item.observation.date;
  }
  state.eventPair.choice=imageryChoice();
  applyLayerOpacity(state.opacity*100);
  updateDisplayedLabels();
  if(manifest.periods.delta?.preview_url){
   const warmChange=()=>{
    if(sequence===state.applySequence)window.HighResComparison.prepareEvent(manifest.periods.delta,
     {bounds:manifest.bounds,signal:controller.signal}).catch(()=>{});
   };
   if(window.requestIdleCallback)window.requestIdleCallback(warmChange,{timeout:1500});
   else setTimeout(warmChange,100);
  }
  const latest=entries.map(({item})=>item.observation.date).sort().at(-1);
  const daysAfter=event?(Date.parse(latest)-Date.parse(event.eventDate))/86400000:0;
  const timing=key==='ndwi'&&event?.category==='flood'&&daysAfter>5
   ? `The later image was acquired ${daysAfter} days after the flood.`:'';
  status(timing);
 }catch(error){
  controller.abort();
  for(const {period,layer} of staged)maps[period].removeLayer(layer);
  if(sequence!==state.applySequence)return;
  const reason=error.name==='TimeoutError'?'The image service timed out. Try a smaller area or retry.':
   /busy/.test(error.message)?'The image service is busy. Please retry in a few seconds.':
   /No (?:usable|overlapping)/i.test(error.message)?`No satellite pass found for ${choiceLabel(key)} near these dates. Try widening the date range.`:
   (error.message && error.message.length < 140 ? error.message : `${choiceLabel(key)} couldn’t load.`);
  imageryFailed(reason);
 }finally{
  if(sequence===state.applySequence){
   archiveRequest=null;
   state.eventRequestMode=null;
   $('apply').disabled=false;
  }
 }
}

async function toggleDelta(){
 const pair=state.eventPair;
 const button=$('dnbr-preview');
 const active=state.highres.b;
 if(!pair?.periods.delta||!active||state.mode==='single')return;
 const useDelta=active.product.key!=='dnbr';
 const observation=pair.periods[useDelta?'delta':'b'];
 button.disabled=true;
 try{
  const layer=await window.HighResComparison.prepareEvent(observation,{bounds:pair.bounds});
  if(state.eventPair!==pair||state.highres.b!==active||$('dataset').value!=='nbr')return;
  layer.addTo(maps.b);
  maps.b.removeLayer(active.layer);
  state.highres.b=sceneRecord(observation,layer,useDelta?'dnbr':'nbr');
  updateDisplayedLabels();
  status(useDelta?'Period B shows dNBR: before NBR minus after NBR.':'Period B shows the after-scene NBR.');
 }catch{
  if(state.eventPair===pair)status('The change layer could not load.',true);
 }finally{button.disabled=false;}
}

/* ========== NATIONAL DISASTER PINS, SELECTION & CHANGE SUMMARY ========== */
function pinTooltipHtml(d){
 const meta=d[state.lang]||d.en;
 return `<div class="pin-tooltip"><strong>${meta.name} (${d.year})</strong><span>${meta.sensor}</span></div>`;
}

function createDisasterPins(){
 state.pins.forEach(({map,marker})=>map.removeLayer(marker));
 state.pins=[];
 for(const d of Object.values(DISASTERS)){
  for(const p of ['a','b']){
   const icon=L.divIcon({
    className:'disaster-pin-icon',
    iconSize:[28,28],
    iconAnchor:[14,14],
    html:`<div class="disaster-pin" data-pin="${d.id}" style="--pin-color:${d.accent}"><span class="disaster-pin-pulse"></span><span class="disaster-pin-core"></span></div>`
   });
   const marker=L.marker(d.center,{pane:'pins',icon,keyboard:true,title:`${d.en.name} (${d.year})`}).addTo(maps[p]);
   marker.bindTooltip(pinTooltipHtml(d),{direction:'top',offset:[0,-12],opacity:0.96});
   marker.on('click',()=>selectDisaster(d.id));
   state.pins.push({id:d.id,map:maps[p],marker});
  }
 }
}

function refreshPinTooltips(){
 for(const item of state.pins){
  const d=DISASTERS[item.id];
  if(d)item.marker.setTooltipContent(pinTooltipHtml(d));
 }
}

function triggerButtonSheen(btn){
 if(!btn)return;
 btn.classList.remove('sheen-play');
 void btn.offsetWidth;
 btn.classList.add('sheen-play');
}

function setActiveHazardButton(hazardId){
 document.querySelectorAll('.hazard-btn').forEach(btn=>{
  const match=btn.dataset.hazard===hazardId;
  btn.classList.toggle('is-active',match);
  btn.setAttribute('aria-pressed',String(match));
  if(match)triggerButtonSheen(btn);
 });
 document.querySelectorAll('.disaster-pin').forEach(el=>{
  el.classList.toggle('active',el.dataset.pin===hazardId);
 });
}

function renderChangeSummary(d){
 const card=$('change-summary');
 if(!card||!d){if(card)card.hidden=true;return;}
 const meta=d[state.lang]||d.en;
 card.style.setProperty('--summary-accent',d.accent);
 $('summary-event-name').textContent=`${meta.name} (${d.year})`;
 $('summary-location').textContent=meta.location;
 $('summary-method-val').textContent=meta.method;
 const dateA=$('date-a').value||d.before;
 const dateB=$('date-b').value||d.after;
 $('summary-dates-val').textContent=`${dateFormat(dateA)} → ${dateFormat(dateB)}`;
 $('summary-takeaway').textContent=meta.takeaway;
 $('summary-case-link').href=d.caseStudy;
 $('summary-case-link').hidden=false;
 card.hidden=false;
}


const HAZARD_ACCENTS = { wildfire:'#ff7849', flood:'#38bdf8', earthquake:'#c084fc', tornado:'#2dd4bf' };

function renderEventPicker(hazardId){
 const picker=$('event-picker');
 const grid=$('event-picker-grid');
 if(!picker||!grid)return;
 if(!hazardId||hazardId==='canada'||!HAZARD_ACCENTS[hazardId]){
  picker.hidden=true;
  return;
 }
 const list=state.eventsCatalog[hazardId]||[];
 const q=($('event-filter-input')?.value||'').trim().toLowerCase();
 const filtered=q?list.filter(ev=>`${ev.name} ${ev.name_fr||''} ${ev.location} ${ev.year} ${ev.date}`.toLowerCase().includes(q)):list;
 const accent=HAZARD_ACCENTS[hazardId];
 picker.style.setProperty('--picker-accent',accent);
 const label=t('hazard_'+hazardId);
 $('event-picker-heading').textContent=state.lang==='fr'?`${t('events_suffix')[0].toUpperCase()+t('events_suffix').slice(1)} · ${label}`:`${label} ${t('events_suffix')}`;
 $('event-picker-meta').textContent=`${filtered.length} · ${t('newest_first')}`;
 grid.replaceChildren();
 if(!filtered.length){
  const empty=document.createElement('p');
  empty.className='micro';
  empty.textContent=t('no_events_match');
  grid.appendChild(empty);
 }else{
  for(const ev of filtered){
   const btn=document.createElement('button');
   btn.type='button';
   btn.className='event-card'+(state.activeEventId===ev.id?' is-selected':'');
   btn.setAttribute('role','listitem');
   const evName=state.lang==='fr'&&ev.name_fr?ev.name_fr:ev.name;
   btn.innerHTML=`<span class="event-card-date">${dateFormat(ev.date)}</span><span class="event-card-info"><strong>${evName}</strong><small>${ev.location}</small></span>`+(ev.caseStudy?`<span class="event-card-badge">${t('case_study_tag')}</span>`:'');
   btn.addEventListener('click',()=>selectCatalogEvent(hazardId,ev));
   grid.appendChild(btn);
  }
 }
 picker.hidden=false;
}

function selectCatalogEvent(hazardId,ev){
 stopTimelinePlayback();
 state.activeDisaster=hazardId;
 state.activeEventId=ev.id;
 setActiveHazardButton(hazardId);
 const accent=HAZARD_ACCENTS[hazardId]||'#8fc4ff';
 const evName=state.lang==='fr'&&ev.name_fr?ev.name_fr:ev.name;
 $('heading-scope').textContent=`${evName.toUpperCase()} · ${ev.year}`;

 $('dataset').value=ev.layer||'falsecolor';
 $('date-a').value=ev.before;
 $('date-b').value=ev.after;
 automaticDates=false;
 dateTargets={a:ev.before,b:ev.after};
 updateDataset();

 $('swipe').value=50;
 updateMode('swipe');

 const bounds=L.latLngBounds(ev.bounds);
 selectArea(bounds,evName,false);
 maps.a.flyToBounds(bounds,{padding:[70,70],maxZoom:10,duration:0.9});

 const tlStart=addDays(ev.before,-5);
 const tlEnd=addDays(ev.after,10);
 configureTimelineRange(tlStart,tlEnd,3,ev.after);

 // Update Change Summary card
 const card=$('change-summary');
 if(card){
  card.style.setProperty('--summary-accent',accent);
  $('summary-event-name').textContent=evName;
  $('summary-location').textContent=ev.location;
  $('summary-method-val').textContent=(state.lang==='fr'&&ev.method_fr)?ev.method_fr:ev.method;
  $('summary-dates-val').textContent=`${dateFormat(ev.before)} → ${dateFormat(ev.after)}`;
  $('summary-takeaway').textContent=(state.lang==='fr'&&ev.takeaway_fr)?ev.takeaway_fr:ev.takeaway;
  const link=$('summary-case-link');
  if(ev.caseStudy){link.href=ev.caseStudy;link.hidden=false;}
  else{link.hidden=true;}
  card.hidden=false;
 }
 renderEventPicker(hazardId);
 updateSwipeBadges();
 queueComparison(0);
}

function selectDisaster(id){
 stopTimelinePlayback();
 if(id==='canada'||!DISASTERS[id]){
  state.activeDisaster=null;
  state.activeEventId=null;
  setActiveHazardButton('canada');
  setupQuickLayers($('dataset'),$('quick-layers'));
  $('change-summary').hidden=true;
  renderEventPicker(null);
  clearArea();
  $('heading-scope').textContent=t('canada_wide');
  showCanada(true);
  configureTimelineRange($('date-a').value||'2023-07-15',$('date-b').value||'2023-08-15',3);
  return;
 }
 const d=DISASTERS[id];
 state.activeDisaster=id;
 const csEv=(state.eventsCatalog[id]||[]).find(e=>e.caseStudyKey===id);
 state.activeEventId=csEv?csEv.id:null;
 if($('event-filter-input'))$('event-filter-input').value='';
 renderEventPicker(id);
 setActiveHazardButton(id);
 setupQuickLayers($('dataset'),$('quick-layers'));
 const meta=d[state.lang]||d.en;
 $('heading-scope').textContent=`${meta.name.toUpperCase()} · ${d.year}`;

 // Set best spectral layer & before/after dates
 $('dataset').value=d.layer;
 $('date-a').value=d.before;
 $('date-b').value=d.after;
 automaticDates=false;
 dateTargets={a:d.before,b:d.after};
 updateDataset();

 // Auto-switch to Swipe mode with centered divider & Before/After badges
 $('swipe').value=50;
 updateMode('swipe');

 // Smoothly fly to AOI and draw study box
 const bounds=L.latLngBounds(d.bounds);
 selectArea(bounds,meta.name,false);
 maps.a.flyToBounds(bounds,{padding:[70,70],maxZoom:10,duration:0.9});

 // Configure timeline scrubber & show Change Summary card
 configureTimelineRange(d.timelineStart,d.timelineEnd,d.timelineStep,d.after);
 renderChangeSummary(d);
 updateSwipeBadges();
 queueComparison(0);
}

/* ========== INTERACTIVE TIMELINE SCRUBBER ========== */
function buildDateSeries(startIso,endIso,stepDays=3){
 const list=[];
 let cur=startIso;
 const cap=today();
 const end=endIso>cap?cap:endIso;
 let guard=0;
 while(cur<=end&&guard<60){
  list.push(cur);
  cur=addDays(cur,stepDays);
  guard++;
 }
 if(list[list.length-1]!==end&&end>=startIso)list.push(end);
 return list.length?list:[startIso];
}

function configureTimelineRange(startIso,endIso,stepDays=3,activeDate){
 const a=startIso<=endIso?startIso:endIso;
 const b=startIso<=endIso?endIso:startIso;
 state.timelineDates=buildDateSeries(a,b,stepDays);
 const slider=$('timeline-slider');
 slider.min=0;
 slider.max=Math.max(0,state.timelineDates.length-1);
 const target=activeDate||$('date-b').value||b;
 let idx=state.timelineDates.findIndex(d=>d>=target);
 if(idx<0)idx=state.timelineDates.length-1;
 slider.value=idx;
 updateTimelineDisplay();
}

function syncTimelineToPeriodB(){
 const b=$('date-b').value;
 if(!b||!state.timelineDates.length)return;
 if(b<state.timelineDates[0]||b>state.timelineDates[state.timelineDates.length-1]){
  const a=$('date-a').value||addDays(b,-30);
  configureTimelineRange(a<b?a:addDays(b,-30),b,3,b);
  return;
 }
 let best=0,diff=Infinity;
 const tB=Date.parse(b);
 state.timelineDates.forEach((d,i)=>{
  const delta=Math.abs(Date.parse(d)-tB);
  if(delta<diff){diff=delta;best=i;}
 });
 $('timeline-slider').value=best;
 updateTimelineDisplay();
}

function updateTimelineDisplay(){
 const list=state.timelineDates;
 if(!list.length)return;
 const idx=Math.max(0,Math.min(list.length-1,Number($('timeline-slider').value)));
 const key=$('dataset').value;
 $('timeline-start').textContent=dateLabel(list[0],key).toUpperCase();
 $('timeline-end').textContent=dateLabel(list[list.length-1],key).toUpperCase();
 $('timeline-current').textContent=dateLabel(list[idx],key).toUpperCase();
}

function applyTimelineIndex(idx,triggerLoad=true){
 const list=state.timelineDates;
 if(!list.length)return;
 const clamped=Math.max(0,Math.min(list.length-1,idx));
 $('timeline-slider').value=clamped;
 const chosen=list[clamped];
 updateTimelineDisplay();
 if(chosen===$('date-a').value){
  // Avoid Period A === Period B conflict when scrubbing
  const alt=clamped>0?list[clamped-1]:addDays(chosen,-1);
  if($('date-b').value!==chosen)$('date-b').value=chosen;
  if(alt!==chosen&&$('date-a').value===chosen)$('date-a').value=alt;
 }else{
  $('date-b').value=chosen;
 }
 updateSwipeBadges();
 if(state.activeDisaster)renderChangeSummary(DISASTERS[state.activeDisaster]);
 if(triggerLoad){
  automaticDates=false;
  dateTargets=currentDateTargets();
  queueComparison(280);
 }
}

function stopTimelinePlayback(){
 if(state.timelineTimer){
  clearInterval(state.timelineTimer);
  state.timelineTimer=null;
 }
 const btn=$('timeline-play');
 if(btn){
  btn.classList.remove('is-playing');
  btn.innerHTML='<svg aria-hidden="true"><use href="#i-play"/></svg>';
 }
}

function toggleTimelinePlayback(){
 if(state.timelineTimer){
  stopTimelinePlayback();
  return;
 }
 const btn=$('timeline-play');
 btn.classList.add('is-playing');
 btn.innerHTML='<svg aria-hidden="true"><use href="#i-pause"/></svg>';
 state.timelineTimer=setInterval(()=>{
  const slider=$('timeline-slider');
  const next=Number(slider.value)+1;
  if(next>Number(slider.max)){
   applyTimelineIndex(0,true);
  }else{
   applyTimelineIndex(next,true);
  }
 },2400);
}

/* ========== BILINGUAL EN / FR ENGINE ========== */
function setLanguage(lang){
 const next=lang==='fr'?'fr':'en';
 state.lang=next;
 document.documentElement.lang=next;
 try{localStorage.setItem('canada_explorer_lang',next);}catch{}

 document.querySelectorAll('[data-i18n]').forEach(el=>{
  const key=el.dataset.i18n;
  if(I18N[next][key]!==undefined)el.textContent=I18N[next][key];
 });
 document.querySelectorAll('[data-i18n-placeholder]').forEach(el=>{
  const key=el.dataset.i18nPlaceholder;
  if(I18N[next][key]!==undefined)el.placeholder=I18N[next][key];
 });
 document.querySelectorAll('[data-i18n-aria]').forEach(el=>{
  const key=el.dataset.i18nAria;
  if(I18N[next][key]!==undefined)el.setAttribute('aria-label',I18N[next][key]);
 });
 document.querySelectorAll('[data-i18n-label]').forEach(el=>{
  const key=el.dataset.i18nLabel;
  if(I18N[next][key]!==undefined)el.label=I18N[next][key];
 });

 document.querySelectorAll('[data-lang-opt]').forEach(el=>{
  el.classList.toggle('active',el.dataset.langOpt===next);
 });
 const langBtn=$('lang-toggle');
 if(langBtn){
  langBtn.setAttribute('aria-label',next==='en'?'Switch language to French':'Passer en anglais');
 }

 // Rebuild quick-layers labels without breaking select listeners
 setupQuickLayers($('dataset'),$('quick-layers'));
 updateDataset();
 if(state.activeDisaster){
  const d=DISASTERS[state.activeDisaster];
  const meta=d[next]||d.en;
  $('heading-scope').textContent=`${meta.name.toUpperCase()} · ${d.year}`;
  $('area-label').textContent=meta.name;
  renderChangeSummary(d);
 }else if(!state.roi){
  $('area-label').textContent=t('all_canada');
 }
 $('bar-title').textContent=state.mode==='swipe'?t('bar_swipe'):state.mode==='split'?t('bar_split'):(state.singlePeriod==='b'?t('bar_single_b'):t('bar_single'));
 updateActiveLabels();
 updateTimelineDisplay();
 if(state.activeDisaster&&!$('event-picker')?.hidden)renderEventPicker(state.activeDisaster);
 refreshPinTooltips();
}

/* ========== EXPLORER ASSISTANT DRAWER ========== */
function localAssistantReply(question,hazardHint){
 const q=question.toLowerCase();
 const fr=state.lang==='fr';
 const matchId=hazardHint||
  (/wildfire|mcdougall|burn|dnbr|feu|incendie|kelowna/.test(q)?'wildfire':
   /flood|fraser|sumas|inondation|sar|radar|water|eau/.test(q)?'flood':
   /quake|earthquake|hubbard|king george|s[eé]isme|tremblement/.test(q)?'earthquake':
   /tornado|law lake|canopy|tornade|canop[eé]e/.test(q)?'tornado':null);

 if(matchId&&DISASTERS[matchId]){
  const d=DISASTERS[matchId];
  const meta=d[state.lang]||d.en;
  const text=fr
   ? `${meta.name} (${d.year}, ${meta.location}) utilise ${meta.method}. ${meta.takeaway}`
   : `${meta.name} (${d.year}, ${meta.location}) uses ${meta.method}. ${meta.takeaway}`;
  return {text,hazard:matchId};
 }
 return {
  text:fr
   ? 'Canada Explorer compare des observations satellites NASA GIBS datées (MODIS et VIIRS) sur tout le Canada, ainsi que quatre études de cas haute résolution Sentinel-1/Sentinel-2. Sélectionnez un bouton de catastrophe ou un marqueur sur la carte pour comparer avant/après en mode rideau.'
   : 'Canada Explorer compares dated NASA GIBS satellite observations (MODIS & VIIRS) across Canada alongside four high-resolution Sentinel-1/Sentinel-2 case studies. Click any disaster pill above or pulsing map pin to fly to the AOI in Swipe mode.',
  hazard:null
 };
}

function appendChatMessage(role,text,hazardId){
 const log=$('assistant-messages');
 const div=document.createElement('div');
 div.className='chat-msg '+role;
 const p=document.createElement('p');
 p.textContent=text;
 div.appendChild(p);
 if(hazardId&&DISASTERS[hazardId]){
  const btn=document.createElement('button');
  btn.type='button';
  btn.className='chat-jump-btn';
  btn.textContent=t('view_on_map');
  btn.addEventListener('click',()=>{
   selectDisaster(hazardId);
   if(window.innerWidth<=1100)setDrawerState('assistant',false);
  });
  div.appendChild(btn);
 }
 log.appendChild(div);
 log.parentElement.scrollTop=log.parentElement.scrollHeight;
}

async function handleAssistantQuery(question,hazardHint){
 const clean=question.trim();
 if(!clean)return;
 appendChatMessage('user',clean);
 const hasBackend=Boolean(document.querySelector('meta[name="explorer-runtime"][content="python"]'));
 if(hasBackend){
  try{
   const res=await fetch('api/chat',{
    method:'POST',
    headers:{'Content-Type':'application/json',Accept:'application/json'},
    body:JSON.stringify({message:clean,lang:state.lang,hazard:state.activeDisaster,layer:$('dataset').value})
   });
   if(res.ok){
    const data=await res.json();
    if(data&&data.reply){
     appendChatMessage('bot',data.reply,data.hazard||hazardHint);
     return;
    }
   }
  }catch{/* Fall back cleanly to grounded local response */}
 }
 const fallback=localAssistantReply(clean,hazardHint);
 appendChatMessage('bot',fallback.text,fallback.hazard);
}

/* ========== DRAWERS & COLLAPSIBLE LEGEND ========== */
function setDrawerState(which,open){
 const isNarrow=window.innerWidth<=1100;
 if(which==='controls'){
  $('controls').classList.toggle('open',open);
  $('controls-toggle')?.setAttribute('aria-expanded',String(open));
  $('mobile-open')?.setAttribute('aria-expanded',String(open));
  if(open&&isNarrow)setDrawerState('assistant',false);
 }else if(which==='assistant'){
  $('assistant-drawer').classList.toggle('open',open);
  $('assistant-toggle')?.setAttribute('aria-expanded',String(open));
  if(open&&isNarrow)setDrawerState('controls',false);
 }
}

function setLegendOpen(open){
 const toggle=$('legend-toggle');
 const panel=$('legend-panel');
 if(!toggle||!panel)return;
 toggle.setAttribute('aria-expanded',String(open));
 panel.hidden=!open;
}

function applyResponsiveDrawerDefaults(){
 const narrow=window.innerWidth<=1100;
 if(narrow){
  setDrawerState('controls',false);
  setDrawerState('assistant',false);
  setLegendOpen(false);
 }else{
  setDrawerState('controls',true);
  setLegendOpen(false);
 }
}

/* ========== AREA SELECTION, SEARCH & EXPORT ========== */
function selectArea(bounds,name,fit=true){
 state.roi=bounds;state.roiName=name;state.selections.forEach(({map,layer})=>map.removeLayer(layer));state.selections=[];
 for(const p of ['a','b']){
  const map=maps[p];
  const layer=L.rectangle(bounds,{pane:'overlayPane',weight:1.5,dashArray:'5 5',fillOpacity:.035,interactive:false,
   ...studyOutline(map.getContainer().classList.contains('burn-context'))}).addTo(map);
  state.selections.push({map,layer});
 }
 $('area-label').textContent=name;
 $('area-hint').textContent=`Selected bounds: ${bounds.getSouth().toFixed(2)}° to ${bounds.getNorth().toFixed(2)}° N · ${bounds.getWest().toFixed(2)}° to ${bounds.getEast().toFixed(2)}° E`;
 if($('heading-scope')&&name&&name!==t('all_canada'))$('heading-scope').textContent=name.toUpperCase();
 const wKm=111.32*(bounds.getEast()-bounds.getWest())*Math.cos((bounds.getNorth()+bounds.getSouth())*Math.PI/360);
 const hKm=111.132*(bounds.getNorth()-bounds.getSouth());
 const areaKm2=wKm*hKm;
 if($('area-metrics')){
  $('area-metrics').textContent=`${wKm.toFixed(1)} × ${hKm.toFixed(1)} km · ~${Math.round(areaKm2).toLocaleString(dateLocale())} km²`;
  $('area-metrics').hidden=false;
 }
 if(fit)maps.a.fitBounds(bounds,{padding:[60,70],maxZoom:11});
 if(DATASETS[$('dataset').value]?.scene||automaticDates)queueComparison();
}
function clearArea(){
 cancelDrawing();
 state.roi=null;state.roiName=t('all_canada');
 state.selections.forEach(({map,layer})=>map.removeLayer(layer));state.selections=[];
 $('area-label').textContent=t('all_canada');
 $('area-hint').textContent=t('area_hint');
 if($('area-metrics'))$('area-metrics').hidden=true;
 if($('heading-scope'))$('heading-scope').textContent=t('canada_wide');
 if(DATASETS[$('dataset').value]?.scene){
  if(state.eventPair){
   clearHighres();
   for(const p of ['a','b'])$('map-date-'+p).textContent='Unavailable';
   updateDisplayedLabels();
  }
  queueComparison();
 }
}
function selectPlace(place){
 const lat=Number(place.lat),lon=Number(place.lon);
 const latDelta=.17,lonDelta=.22/Math.max(.15,Math.cos(lat*Math.PI/180));
 selectArea(L.latLngBounds([lat-latDelta,lon-lonDelta],[lat+latDelta,lon+lonDelta]),place.name||place.label);
 $('search-input').value=place.name||place.label;$('search-results').replaceChildren();
 if(window.innerWidth<=1100&&!DATASETS[$('dataset').value]?.scene)setDrawerState('controls',false);
}
const normalized = s=>s.toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g,'');
let searchSequence=0;
function renderSearchResults(places){const node=$('search-results');node.replaceChildren();places.slice(0,7).forEach(place=>{const button=document.createElement('button');button.type='button';button.textContent=place.name||place.label;const detail=document.createElement('small');detail.textContent=place.province||place.label||'Canada';button.append(detail);button.addEventListener('click',()=>selectPlace(place));node.append(button);});}
async function searchPlaces(query){
 const sequence=++searchSequence;query=query.trim();if(query.length<2){$('search-results').textContent='Enter a place name or latitude, longitude.';return;}
 const coord=query.match(/^(-?\d+(?:\.\d+)?)\s*,\s*(-?\d+(?:\.\d+)?)$/);
 if(coord){const lat=Number(coord[1]),lon=Number(coord[2]);if(lat<41.6||lat>83.2||lon< -141.1||lon> -52.5){$('search-results').textContent='Use coordinates within Canada’s geographic extent (latitude, longitude).';return;}selectPlace({lat,lon,name:lat.toFixed(3)+'°, '+lon.toFixed(3)+'°'});toast('Coordinates selected. The Canada outline is generalized; check that your area lies in Canada.');return;}
 const q=normalized(query),local=state.places.filter(p=>normalized([p.name,p.label,...(p.aliases||[])].join(' ')).includes(q));
 if(local.length){renderSearchResults(local);return;}
 $('search-results').textContent='Searching Canadian places…';
 try{
  const params=new URLSearchParams({f:'json',SingleLine:query,sourceCountry:'CAN',outFields:'City,Region,Country',maxLocations:'6'});
  const data=await(await fetchTimed('https://geocode.arcgis.com/arcgis/rest/services/World/GeocodeServer/findAddressCandidates?'+params,12000)).json();
  if(sequence!==searchSequence)return;
  const results=(data.candidates||[]).filter(c=>c.attributes?.Country==='CAN'||c.attributes?.Country==='Canada').map(c=>({name:c.address,label:c.address,province:c.attributes.Region,lat:c.location.y,lon:c.location.x}));
  if(!results.length){$('search-results').textContent='No Canadian match found. Try a nearby town or latitude, longitude.';return;}renderSearchResults(results);
 }catch{$('search-results').textContent='Online search is unavailable. Try one of the built-in cities, or enter latitude, longitude.';}
}
function cancelDrawing(){state.drawing=false;state.drawStart=null;$('map-workspace').classList.remove('draw-mode');if($('draw-area-label'))$('draw-area-label').textContent=t('select_area');state.drawPreview?.forEach(({map,layer})=>map.removeLayer(layer));state.drawPreview=null;}
function previewArea(end){state.drawPreview?.forEach(({map,layer})=>map.removeLayer(layer));state.drawPreview=[];for(const p of ['a','b']){const layer=L.rectangle(L.latLngBounds(state.drawStart,end),{color:'#d8efaa',weight:1,dashArray:'4 4',fillOpacity:.1,interactive:false}).addTo(maps[p]);state.drawPreview.push({map:maps[p],layer});}}
function finishArea(end){const bounds=L.latLngBounds(state.drawStart,end);cancelDrawing();if(bounds.getNorth()-bounds.getSouth()<.001||bounds.getEast()-bounds.getWest()<.001){toast('Select two corners farther apart.');return;}if(bounds.getNorth()<41.6||bounds.getSouth()>83.2||bounds.getEast()< -141.1||bounds.getWest()> -52.5){toast('Choose an area within Canada.');return;}selectArea(bounds,'Custom study area',false);toast('Study area selected.');}
function drawArea(){if(state.drawing){cancelDrawing();return;}state.drawing=true;state.drawStart=null;$('map-workspace').classList.add('draw-mode');if($('draw-area-label'))$('draw-area-label').textContent=t('cancel_selection');$('area-hint').textContent='Click two opposite corners on the map. Escape cancels.';if(window.innerWidth<=1100)setDrawerState('controls',false);toast('Click the first corner, then the opposite corner of your study area.');}
function exportRecord(){
 const {active,eventPair,highres,roi}=state;
 if(!active&&!highres.a&&!highres.b){toast('Load a comparison before exporting a record.');return;}
 const overview={};
 if(active){
  const config=DATASETS[active.key];
  for(const p of ['a','b']){
   overview[p]={source:'NASA GIBS / '+config.name,date:active[p],label:dateLabel(active[p],active.key)};
   if(!config.wms)overview[p].tileUrl=tileUrl(config,active[p]);
  }
 }
 const selected={};
 const periods={};
 const panels=state.mode==='single'?['a']:['a','b'];
 for(const p of panels){
  const info=highres[p];
  if(!info){
   if(overview[p])periods[p]=overview[p];
   continue;
  }
  const item=info.observation;
  selected[p]={id:item.id,acquired:item.date,metadata:item.source};
  periods[p]={...selected[p],source:info.product.source,product:info.product.key,gsd:item.gsd,display_m:item.display_m,
   polarization:item.polarization,orbit:item.orbit,local_cloud_percent:item.local_cloud_percent,
   observed_percent:item.observed_percent,baseline_date:item.baseline_date,baseline_source:item.baseline_source,
   comparison_date:item.comparison_date,overlap_percent:item.overlap_percent,coverage:'Processed study area; no-data outside'};
 }
 const key=eventPair?.layer||active?.key||'sentinel';
 const bbox=eventPair?.bounds||(roi?[roi.getWest(),roi.getSouth(),roi.getEast(),roi.getNorth()]:[-141.01,41.67,-52.64,83.12]);
 const record={
  title:'Canadian Disasters Monitor · comparison record',
  exportedAt:new Date().toISOString(),
  area:{name:eventPair?.name||state.roiName,bbox,note:'Study bounding box'},
  dataset:{...DATASETS[key],key},
  periods,
  requestedDates:eventPair?.requested||null,
  availability:eventPair?'Scene acquisitions selected near requested dates':active?.availability,
  verifiedAt:active?.verifiedAt,
  view:{mode:state.mode,swipePercent:Number($('swipe').value),center:maps.a.getCenter(),zoom:maps.a.getZoom()},
  imagery:Object.fromEntries(Object.entries(overview).filter(([,value])=>value.tileUrl).map(([p,value])=>[p,value.tileUrl])),
  nationalOverviewPeriods:overview,
  highResolutionSelections:selected,
  limitations:['Clouds, shadows, snow, darkness and no-data can obscure land.',
   'Map labels and reference cartography are undated.',
   'Spectral indices and radar backscatter support interpretation. Confirm impacts with independent evidence.'],
  sources:['https://nasa-gibs.github.io/gibs-api-docs/','https://earth-search.aws.element84.com/v1','data/sources.json']
 };
 const dates=Object.values(periods).map(period=>(period.date||period.acquired||'').slice(0,10)).join('_');
 const blob=new Blob([JSON.stringify(record,null,2)],{type:'application/json'});
 const url=URL.createObjectURL(blob);
 const link=document.createElement('a');
 link.href=url;link.download='canada-comparison-'+dates+'.json';link.click();
 setTimeout(()=>URL.revokeObjectURL(url),1000);
 toast('Comparison record exported with dates, sources, area and limitations.');
}


/* ========== OVERLAY OPACITY (#3) ========== */
function applyLayerOpacity(val){
 const op=Math.max(0,Math.min(1,Number(val)/100));
 state.opacity=op;
 if($('opacity-val'))$('opacity-val').textContent=Math.round(op*100)+'%';
 for(const p of ['a','b']){
  if(state.highres[p]?.layer){
   const lyr=state.highres[p].layer;
   if(typeof lyr.setOpacity==='function')lyr.setOpacity(op);
   else if(lyr.getContainer?.())lyr.getContainer().style.opacity=String(op);
   if(lyr._image)lyr._image.style.opacity=String(op);
  }else if(state.layers[p]){
   state.layers[p].setOpacity(op);
  }
 }
}

/* ========== CLICK-TO-ASK SPOT PIN (#5) ========== */
function askAssistantAboutSpot(lat,lon){
 const coordText=`${Math.abs(lat).toFixed(4)}°${lat>=0?'N':'S'}, ${Math.abs(lon).toFixed(4)}°${lon>=0?'E':'W'}`;
 const layerName=choiceLabel($('dataset').value);
 const q=state.lang==='fr'
  ? `Que voit-on exactement aux coordonnées ${coordText} sur la couche ${layerName}, et qu’est-ce qui a changé physiquement entre la période A et la période B ?`
  : `What is visible at ${coordText} in the ${layerName} view, and what physically changed in the terrain between Period A and Period B there?`;
 // Try parent Render/Colab chat iframe first
 try{
  const chatFrame=window.top?.document?.getElementById('assistant-chat');
  const chatDoc=chatFrame?.contentDocument;
  const inp=chatDoc?.getElementById('question');
  const form=chatDoc?.querySelector('.composer');
  if(inp&&form){
   const toggle=window.top.document.getElementById('toggle-assistant');
   if(toggle&&!toggle.checked)toggle.checked=true;
   inp.value=q;
   form.requestSubmit();
   toast(state.lang==='fr'?'Question envoyée à l’assistant…':'Sent spot question to Explorer assistant…');
   return;
  }
 }catch{}
 // Fallback to standalone assistant drawer
 setDrawerState('assistant',true);
 handleAssistantQuery(q,state.activeDisaster);
}

function attachSpotInspect(m){
 m.on('click',e=>{
  if(state.drawing)return;
  const {lat,lng}=e.latlng;
  const coordText=`${Math.abs(lat).toFixed(4)}°${lat>=0?'N':'S'}, ${Math.abs(lng).toFixed(4)}°${lng>=0?'E':'W'}`;
  const wrap=document.createElement('div');
  wrap.className='spot-popup';
  const title=document.createElement('strong');
  title.textContent=state.roiName||t('all_canada');
  const coords=document.createElement('span');
  coords.textContent=coordText;
  const btn=document.createElement('button');
  btn.type='button';
  btn.className='spot-ask-btn';
  btn.textContent=t('ask_spot');
  btn.addEventListener('click',()=>{
   m.closePopup();
   askAssistantAboutSpot(lat,lng);
  });
  wrap.append(title,coords,btn);
  L.popup({closeButton:true,maxWidth:230}).setLatLng(e.latlng).setContent(wrap).openOn(m);
 });
}

/* ========== SAVE SNAPSHOT PNG (#2) ========== */
function saveSnapshotPng(){
 const stage=$('map-stage');
 const rect=stage.getBoundingClientRect();
 if(!rect.width||!rect.height){toast('Map is not ready yet.');return;}
 const headerH=44, footerH=28;
 const w=Math.min(1400,Math.round(rect.width)), h=Math.round(rect.height*(w/rect.width));
 const scale=w/rect.width;
 const canvas=document.createElement('canvas');
 canvas.width=w;
 canvas.height=h+headerH+footerH;
 const ctx=canvas.getContext('2d');
 ctx.fillStyle='#14171d';
 ctx.fillRect(0,0,canvas.width,canvas.height);

 // Draw map panes (A & B)
 const mode=state.mode;
 const sides=mode==='single'?[state.singlePeriod==='b'?'b':'a']:['a','b'];
 const divider=rect.left+rect.width*(Number($('swipe').value)||50)/100;
 for(const side of sides){
  const area=$('map-'+side);
  if(!area)continue;
  const box=area.getBoundingClientRect();
  let left=Math.max(rect.left,box.left), right=Math.min(rect.right,box.right);
  const top=Math.max(rect.top,box.top), bottom=Math.min(rect.bottom,box.bottom);
  if(mode==='swipe'){
   if(side==='a')right=Math.min(right,divider);
   else left=Math.max(left,divider);
  }
  if(right<=left||bottom<=top)continue;
  ctx.save();
  ctx.beginPath();
  ctx.rect((left-rect.left)*scale, headerH+(top-rect.top)*scale, (right-left)*scale, (bottom-top)*scale);
  ctx.clip();
  ctx.fillStyle=getComputedStyle(area).backgroundColor||'#272a2f';
  ctx.fillRect(0,headerH,w,h);
  const nodes=[
   ...area.querySelectorAll('.leaflet-reference-pane canvas'),
   ...area.querySelectorAll('.leaflet-satellite-pane img.leaflet-tile-loaded'),
   ...area.querySelectorAll('.leaflet-overlay-pane img.leaflet-image-layer, .leaflet-overlay-pane canvas.leaflet-tile-loaded')
  ];
  for(const node of nodes){
   const tb=node.getBoundingClientRect();
   if(tb.right<=left||tb.left>=right||tb.bottom<=top||tb.top>=bottom)continue;
   if(node.tagName==='IMG'&&(!node.complete||!node.naturalWidth))continue;
   try{
    ctx.drawImage(node,(tb.left-rect.left)*scale, headerH+(tb.top-rect.top)*scale, tb.width*scale, tb.height*scale);
   }catch{}
  }
  ctx.restore();
 }
 if(mode!=='single'){
  const dx=mode==='swipe'?(divider-rect.left)*scale:w/2;
  ctx.fillStyle='#f3f6ffcc';
  ctx.fillRect(dx-1,headerH,2,h);
 }
 // Stamp header & footer metadata
 const titleText=($('heading-scope')?.textContent||'CANADA EXPLORER')+' · '+choiceLabel($('dataset').value);
 const dateA=$('swipe-date-a')?.textContent||$('date-a').value;
 const dateB=$('swipe-date-b')?.textContent||$('date-b').value;
 ctx.fillStyle='#151921';
 ctx.fillRect(0,0,w,headerH);
 ctx.fillStyle='#f0f4fa';
 ctx.font='700 15px "DM Sans", system-ui, sans-serif';
 ctx.fillText(titleText.slice(0,95),14,27);
 ctx.fillStyle='#8fc4ff';
 ctx.font='600 12px "DM Sans", system-ui, sans-serif';
 const dateSummary=mode==='single'?`${state.singlePeriod==='b'?'B: '+dateB:'A: '+dateA}`:`A: ${dateA}   |   B: ${dateB}`;
 ctx.textAlign='right';
 ctx.fillText(dateSummary,w-14,27);
 ctx.textAlign='left';
 ctx.fillStyle='#12151b';
 ctx.fillRect(0,headerH+h,w,footerH);
 ctx.fillStyle='#9ca7b8';
 ctx.font='500 11px "DM Sans", system-ui, sans-serif';
 ctx.fillText('Canada Explorer · Canadian Disasters Monitor · NASA GIBS / Copernicus Sentinel / USGS Landsat',14,headerH+h+18);

 try{
  canvas.toBlob(blob=>{
   if(!blob){toast('Could not render snapshot.');return;}
   const url=URL.createObjectURL(blob);
   const a=document.createElement('a');
   a.href=url;
   a.download=`canada-explorer-${$('date-a').value}_${$('date-b').value}.png`;
   a.click();
   setTimeout(()=>URL.revokeObjectURL(url),1200);
   toast(state.lang==='fr'?'Aperçu PNG enregistré.':'Comparison snapshot (PNG) saved.');
  },'image/png');
 }catch{
  toast('Snapshot export was blocked by cross-origin imagery tiles.');
 }
}

/* ========== SHAREABLE LINK (#4) ========== */
function copyShareableLink(){
 const params=new URLSearchParams();
 params.set('layer',$('dataset').value);
 params.set('a',$('date-a').value);
 params.set('b',$('date-b').value);
 params.set('mode',state.mode);
 if(state.opacity<1)params.set('opacity',String(Math.round(state.opacity*100)));
 if(state.activeDisaster)params.set('hazard',state.activeDisaster);
 if(state.roi){
  params.set('bbox',[state.roi.getWest(),state.roi.getSouth(),state.roi.getEast(),state.roi.getNorth()].map(n=>n.toFixed(4)).join(','));
  if(state.roiName)params.set('place',state.roiName);
 }
 const shareUrl=window.location.origin+window.location.pathname+'?'+params.toString();
 if(navigator.clipboard?.writeText){
  navigator.clipboard.writeText(shareUrl).then(()=>{
   toast(state.lang==='fr'?'Lien de comparaison copié !':'Shareable comparison link copied to clipboard.');
  }).catch(()=>toast(shareUrl));
 }else{
  toast(shareUrl);
 }
}

/* ========== INITIALIZATION ========== */
async function init(){
 if(!window.L){status('The map library could not load. Please refresh.',true);return;}
 maps.a=makeMap('a');maps.b=makeMap('b');
 attachSpotInspect(maps.a);attachSpotInspect(maps.b);
 L.control.scale({imperial:false,position:'bottomleft'}).addTo(maps.a);
 showCanada();
 createDisasterPins();
 applyResponsiveDrawerDefaults();

 // Trigger single staggered sheen sweep ~0.8s after load (CSS handles exact stagger & reduced-motion)
 const hazardBtns=document.querySelectorAll('.hazard-btn');
 hazardBtns.forEach(btn=>btn.classList.add('sheen-intro'));
 setTimeout(()=>hazardBtns.forEach(btn=>btn.classList.remove('sheen-intro')),2600);

 hazardBtns.forEach(btn=>{
  btn.addEventListener('click',()=>selectDisaster(btn.dataset.hazard));
 });

 // Bilingual EN | FR toggle
 $('lang-toggle')?.addEventListener('click',()=>setLanguage(state.lang==='en'?'fr':'en'));
 window.addEventListener('storage',e=>{if(e.key==='canada_explorer_lang'&&(e.newValue==='en'||e.newValue==='fr'))setLanguage(e.newValue);});
 const savedLang=(()=>{try{return localStorage.getItem('canada_explorer_lang');}catch{return null;}})();
 setLanguage(savedLang==='fr'?'fr':'en');

 // Timeline scrubber wiring
 configureTimelineRange($('date-a').value||'2023-07-15',$('date-b').value||'2023-08-15',3);
 $('timeline-slider')?.addEventListener('input',()=>{
  stopTimelinePlayback();
  applyTimelineIndex(Number($('timeline-slider').value),true);
 });
 $('timeline-prev')?.addEventListener('click',()=>{
  stopTimelinePlayback();
  applyTimelineIndex(Number($('timeline-slider').value)-1,true);
 });
 $('timeline-next')?.addEventListener('click',()=>{
  stopTimelinePlayback();
  applyTimelineIndex(Number($('timeline-slider').value)+1,true);
 });
 $('timeline-play')?.addEventListener('click',toggleTimelinePlayback);
 $('timeline-collapse')?.addEventListener('click',()=>{
  const dock=$('timeline-dock');
  const collapsed=dock.classList.toggle('is-collapsed');
  $('timeline-collapse').setAttribute('aria-expanded',String(!collapsed));
 });

 // Change Summary dismiss & Collapsible Legend toggle
 $('close-summary')?.addEventListener('click',()=>{$('change-summary').hidden=true;});
 $('map-status-close')?.addEventListener('click',()=>{$('map-status-banner').hidden=true;});
 $('event-filter-input')?.addEventListener('input',()=>renderEventPicker(state.activeDisaster));
 $('event-picker-close')?.addEventListener('click',()=>{$('event-picker').hidden=true;});
 $('legend-toggle')?.addEventListener('click',()=>{
  const expanded=$('legend-toggle').getAttribute('aria-expanded')==='true';
  setLegendOpen(!expanded);
 });

 // Drawers: Map controls & Explorer assistant
 $('controls-toggle')?.addEventListener('click',()=>setDrawerState('controls',!$('controls').classList.contains('open')));
 $('mobile-open')?.addEventListener('click',()=>setDrawerState('controls',true));
 $('mobile-close')?.addEventListener('click',()=>setDrawerState('controls',false));
 $('assistant-toggle')?.addEventListener('click',()=>setDrawerState('assistant',!$('assistant-drawer').classList.contains('open')));
 $('assistant-close')?.addEventListener('click',()=>setDrawerState('assistant',false));

 // Explorer assistant prompts & form
 document.querySelectorAll('.prompt-chip').forEach(btn=>{
  btn.addEventListener('click',()=>{
   const text=btn.querySelector('span')?.textContent||btn.textContent;
   handleAssistantQuery(text,btn.dataset.promptHazard);
  });
 });
 $('assistant-form')?.addEventListener('submit',e=>{
  e.preventDefault();
  const input=$('assistant-input');
  const val=input.value;
  input.value='';
  handleAssistantQuery(val,null);
 });

 // Existing controls
 $('swipe').addEventListener('input',updateSwipe);
 document.querySelectorAll('[data-mode]').forEach(b=>b.addEventListener('click',()=>updateMode(b.dataset.mode)));
 const dataset=$('dataset');
 dataset.addEventListener('change',()=>{
  automaticDates=true;
  updateDataset();
  queueComparison(0);
 });
 const layers=$('quick-layers');
 const layersToggle=layers.querySelector('summary');
 $('apply').addEventListener('click',()=>{
  if(retryChoice)restoreImageryChoice(retryChoice);
  applyComparison();
 });
 for(const period of ['a','b']){
  const field=$('date-'+period);
  field.addEventListener('input',applyManualDates);
  field.addEventListener('change',applyManualDates);
 }
 $('dnbr-preview')?.addEventListener('click',toggleDelta);
 $('sar-polarization')?.addEventListener('change',()=>queueComparison(0));
 $('search-form').addEventListener('submit',e=>{e.preventDefault();searchPlaces($('search-input').value);});
 document.querySelectorAll('[data-place]').forEach(b=>b.addEventListener('click',()=>{const p=state.places.find(p=>p.name===b.dataset.place);if(p)selectPlace(p);else searchPlaces(b.dataset.place);}));
 $('draw-area').addEventListener('click',drawArea);
 $('clear-area').addEventListener('click',()=>{clearArea();toast('Study area cleared.');});
 $('home').addEventListener('click',()=>selectDisaster('canada'));
 $('zoom-in').addEventListener('click',()=>maps.a.zoomIn());
 $('zoom-out').addEventListener('click',()=>maps.a.zoomOut());
 $('swap').addEventListener('click',()=>{
  if(state.mode==='single'){
   state.singlePeriod=state.singlePeriod==='a'?'b':'a';
   updateMode('single');
   return;
  }
  const a=$('date-a').value;$('date-a').value=$('date-b').value;$('date-b').value=a;
  applyManualDates();
 });
 $('export').addEventListener('click',exportRecord);
 $('snapshot-btn')?.addEventListener('click',saveSnapshotPng);
 $('copy-link-btn')?.addEventListener('click',copyShareableLink);
 $('layer-opacity')?.addEventListener('input',e=>applyLayerOpacity(e.target.value));
 $('about').addEventListener('click',()=>$('about-dialog').showModal());
 $('close-about').addEventListener('click',()=>$('about-dialog').close());

 // Auto-collapse drawers cleanly when crossing 1100px breakpoint
 let wasNarrow=window.innerWidth<=1100;
 window.addEventListener('resize',()=>{
  const nowNarrow=window.innerWidth<=1100;
  if(nowNarrow&&!wasNarrow){
   setDrawerState('controls',false);
   setDrawerState('assistant',false);
   setLegendOpen(false);
  }
  wasNarrow=nowNarrow;
 });

 document.addEventListener('keydown',event=>{
  if(event.key!=='Escape')return;
  if(layers.open){layers.open=false;layersToggle.focus();return;}
  cancelDrawing();
  if(window.innerWidth<=1100){
   setDrawerState('controls',false);
   setDrawerState('assistant',false);
  }
 });

 new ResizeObserver(()=>{
  const c=maps.a.getCenter(),z=maps.a.getZoom();
  syncing=true;
  Object.values(maps).forEach(m=>{m.invalidateSize({pan:false});m.setView(c,z,{animate:false});});
  syncing=false;
 }).observe($('map-stage'));

 updateSwipe();
 updateSwipeBadges();

 const qp=new URLSearchParams(window.location.search);
 const urlHazard=qp.get('hazard');
 if(qp.get('opacity')&&$('layer-opacity')){$('layer-opacity').value=qp.get('opacity');applyLayerOpacity(qp.get('opacity'));}
 let initialComparison;
 if(qp.get('layer')&&DATASETS[qp.get('layer')]&&qp.get('a')&&qp.get('b')){
  $('dataset').value=qp.get('layer');
  $('date-a').value=qp.get('a');
  $('date-b').value=qp.get('b');
  if(['swipe','split','single'].includes(qp.get('mode')))updateMode(qp.get('mode'));
  if(qp.get('bbox')){
   const parts=qp.get('bbox').split(',').map(Number);
   if(parts.length===4&&parts.every(Number.isFinite)){
    selectArea(L.latLngBounds([parts[1],parts[0]],[parts[3],parts[2]]),qp.get('place')||'Shared area',true);
   }
  }
  updateDataset();
  initialComparison=applyComparison();
 }else if(urlHazard&&DISASTERS[urlHazard]){
  initialComparison=Promise.resolve(selectDisaster(urlHazard));
 }else{
  initialComparison=initializeImagery();
 }

 const dataResults=await Promise.allSettled([fetch('data/places.json').then(r=>r.json()),fetch('data/canada.geojson').then(r=>r.json()),fetch('data/events.json').then(r=>r.json())]);
 if(dataResults[0].status==='fulfilled')state.places=Array.isArray(dataResults[0].value)?dataResults[0].value:dataResults[0].value.places||[];
 if(dataResults[1].status==='fulfilled'){state.boundary=dataResults[1].value;for(const m of Object.values(maps))L.geoJSON(state.boundary,{pane:'context',style:{color:'#bfcbdc',weight:1,opacity:.7,fill:false},interactive:false}).addTo(m);}
 if(dataResults[2].status==='fulfilled'&&dataResults[2].value){state.eventsCatalog=dataResults[2].value;if(state.activeDisaster)renderEventPicker(state.activeDisaster);}
 await initialComparison;
}

async function initializeImagery(){
 dateTargets=currentDateTargets();
 const settings=$('comparison-settings')?.dataset;
 if(!settings)return applyComparison();
 setupQuickLayers($('dataset'),$('quick-layers'));
 if(settings.targetBefore&&settings.targetAfter){
  dateTargets={a:settings.targetBefore,b:settings.targetAfter};
 }

 const dataset=$('dataset');
 const fallback=settings.sceneA&&settings.sceneB&&!DATASETS[dataset.value].scene ? dataset.value:null;
 if(['swipe','split','single'].includes(settings.mode))updateMode(settings.mode);
 const lat=Number(settings.lat),lon=Number(settings.lon);
 if(settings.lat&&settings.lon&&Number.isFinite(lat)&&Number.isFinite(lon)){
  selectPlace({name:settings.place,lat,lon});
 }
 if(window.innerWidth>1100)setDrawerState('controls',true);
 if(fallback){
  dataset.value='sentinel';
  updateDataset();
 }
 const key=dataset.value;
 automaticDates=!settings.lockedDates&&
  (DATASETS[key].scene||['ndvi','ndsi','hotspots'].includes(key));
 const applied=applyComparison();
 const sequence=state.applySequence;
 await applied;
 if(!fallback||state.applySequence!==sequence||state.highres.a)return;

 dataset.value=fallback;
 automaticDates=!settings.lockedDates;
 updateDataset();
 const overview=applyComparison();
 const overviewSequence=state.applySequence;
 status('Sentinel-2 is unavailable. Checking NASA imagery…');
 await overview;
 if(state.applySequence===overviewSequence&&state.active?.key===fallback&&!$('status').classList.contains('error')){
  if(!$('status').textContent)status('Showing NASA imagery.');
 }
}
document.addEventListener('DOMContentLoaded',init);
