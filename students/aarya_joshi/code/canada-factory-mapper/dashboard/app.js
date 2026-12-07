import { MapAssistant } from './assistant-engine.mjs';
import { installVision } from './vision-ui.mjs';
/* Inventory reference data and real pretrained vision proposals stay separate. */
(() => {
  'use strict';
  const $ = id => document.getElementById(id);
  const esc = value => String(value ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const state = { features: [], pilotIDs: new Set(), pilot: false, bbox: null, page: 0, pageSize: 20,
    metadata: null, status: null, selected: null, sequence: 0, markers: new Map(), map: null, layer: null, imagery: null,
    targetsVisible: true, drawing: false, firstCorner: null, areaRectangle: null, assistant: null, chatBusy: false };
  let searchTimer;

  async function api(route, params) {
    const url = new URL('./api/' + route, window.location.href);
    if (params) url.search = params.toString();
    const response = await fetch(url, { cache: 'no-store', credentials: 'same-origin' });
    let data;
    try { data = await response.json(); } catch { throw new Error('The backend did not return JSON. Check the server connection.'); }
    if (!response.ok) throw new Error(data.error || 'Backend request failed.');
    return data;
  }

  function queryParams() {
    const p = new URLSearchParams({ limit: '5000' });
    if ($('search').value.trim()) p.set('q', $('search').value.trim());
    if ($('province').value) p.set('province', $('province').value);
    if ($('sector').value) p.set('sector', $('sector').value);
    if (state.pilot) p.set('pilot', '1');
    if (state.bbox) p.set('bbox', state.bbox.join(','));
    return p;
  }

  function showError(message) {
    $('error-banner').textContent = message || '';
    $('error-banner').hidden = !message;
  }

  function initMap() {
    if (!window.L) {
      $('map-fallback').hidden = false;
      $('viewport-filter').disabled = true;
      $('fit-map').disabled = true;
      return;
    }
    state.map = L.map('map', { preferCanvas: true, minZoom: 2 }).setView([54.8, -96], 4);
    state.map.zoomControl.setPosition('bottomleft');
    document.querySelectorAll('.map-controls,.map-filter-panel,.map-fit').forEach(element=>{
      L.DomEvent.disableClickPropagation(element);L.DomEvent.disableScrollPropagation(element);
    });
    L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
      attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap contributors</a>',
      maxZoom: 19
    }).addTo(state.map);
    state.layer = L.layerGroup().addTo(state.map);
    state.map.on('click', event => {
      if(!state.drawing)return;
      if(!state.firstCorner){state.firstCorner=event.latlng;$('draw-hint').textContent='Now click the opposite corner. Escape cancels.';return;}
      const a=state.firstCorner,b=event.latlng;
      if(Math.abs(a.lat-b.lat)<0.00001||Math.abs(a.lng-b.lng)<0.00001){showError('Select two different corners with a visible area.');return;}
      state.bbox=[Math.min(a.lng,b.lng),Math.min(a.lat,b.lat),Math.max(a.lng,b.lng),Math.max(a.lat,b.lat)].map(v=>Number(v.toFixed(6)));
      cancelDrawing();refresh();
    });
    state.map.on('mousemove',event=>{
      if(!state.drawing||!state.firstCorner)return;
      if(state.areaRectangle)state.map.removeLayer(state.areaRectangle);
      state.areaRectangle=L.rectangle([state.firstCorner,event.latlng],{color:'#147a70',weight:2,fillOpacity:.08,interactive:false}).addTo(state.map);
    });
  }

  function clearSelection() {
    state.selected = null;
    $('facility-profile').open=false;
    $('facility-detail').innerHTML = '<div class="empty-profile">◎</div><h2>Start with a location</h2><p>Select a marker to explore the company, industrial sector, and source record.</p><div class="profile-note">Each location is a lead for image review. A point does not define a factory boundary.</div>';
    if (state.imagery && state.map) { state.map.removeLayer(state.imagery); state.imagery = null; }
  }

  function renderMap() {
    if (!state.map) return;
    state.layer.clearLayers(); state.markers.clear();
    if(state.areaRectangle)state.map.removeLayer(state.areaRectangle);
    state.areaRectangle=null;
    if(state.bbox){const b=state.bbox;state.areaRectangle=L.rectangle([[b[1],b[0]],[b[3],b[2]]],{color:'#147a70',weight:2,fillOpacity:.05,interactive:false}).addTo(state.map);}
    if(!state.targetsVisible)return;
    for (const f of state.features) {
      const p = f.properties, pilot = state.pilotIDs.has(String(p.facility_id));
      const marker = L.circleMarker([p.latitude, p.longitude], {
        radius: pilot ? 5 : 3.5, color: pilot ? '#b7802d' : '#47756a',
        fillColor: pilot ? '#dbac62' : '#6d9989', fillOpacity: pilot ? .9 : .65,
        opacity: .8, weight: pilot ? 1.3 : .6
      }).bindTooltip(esc(p.company || p.facility)).on('click', () => selectFacility(p.facility_id));
      marker.addTo(state.layer); state.markers.set(String(p.facility_id), marker);
    }
    if (state.pilot) {
      const b = state.metadata.pilot_bbox;
      L.rectangle([[b[1], b[0]], [b[3], b[2]]], { color:'#bba572', weight:1, fill:false, dashArray:'5,5' }).addTo(state.layer);
    }
  }

  function fitResults() {
    if (!state.map || !state.features.length) return;
    const bounds = L.latLngBounds(state.features.map(f => [f.properties.latitude, f.properties.longitude]));
    state.map.fitBounds(bounds, { padding:[25, 25], maxZoom:12 });
  }

  function renderTable() {
    const start = state.page * state.pageSize;
    const rows = state.features.slice(start, start + state.pageSize);
    $('table-body').innerHTML = rows.length ? rows.map(({properties:p}) => '<tr><td>' + esc(p.company) + '<small>' + esc(p.facility) + '</small></td><td>' + esc(p.city) + '</td><td>' + esc(p.province) + '</td><td>' + esc(p.sector) + '</td><td>' + esc(p.facility_id) + '</td><td><button class="text-button inspect-row" data-id="' + esc(p.facility_id) + '">Inspect ↗</button></td></tr>').join('') : '<tr><td colspan="6">No candidates match this selection. Reset filters or change your search.</td></tr>';
    $('page-description').textContent = rows.length ? `${start + 1}–${start + rows.length} of ${state.features.length.toLocaleString()} facilities` : '0 facilities';
    $('prev-page').disabled = state.page === 0;
    $('next-page').disabled = start + state.pageSize >= state.features.length;
    for (const button of document.querySelectorAll('.inspect-row')) button.addEventListener('click', () => {
      switchTab('map'); selectFacility(button.dataset.id, true);
    });
  }

  async function selectFacility(identity, zoom=false) {
    try {
      const f = await api('facilities/' + encodeURIComponent(identity));
      const p = f.properties;
      state.selected = String(identity);
      $('facility-profile').open=true;
      const pilot = state.pilotIDs.has(String(identity));
      const ready = state.status.earth_engine.ready;
      $('facility-detail').innerHTML = '<span class="profile-id">NPRI ' + esc(identity) + (pilot ? ' · PILOT SITE' : '') + '</span><h2 class="profile-title">' + esc(p.company) + '</h2><p>' + esc(p.facility) + '</p><dl class="profile-dl"><dt>Location</dt><dd>' + esc(p.city) + ', ' + esc(p.province) + '</dd><dt>Manufacturing sector</dt><dd>' + esc(p.sector) + '</dd><dt>Coordinates · WGS84</dt><dd>' + p.latitude.toFixed(5) + ', ' + p.longitude.toFixed(5) + '</dd><dt>Classification</dt><dd>Source sector label<br>NAICS: ' + esc(p.naics) + ' <small>(raw: ' + esc(p.source_naics_raw) + ')</small></dd><dt>Reference year</dt><dd>' + esc(p.report_year) + '</dd></dl>' +
        (pilot ? '<button class="button subtle" id="tile-plan">View image request ↗</button><button class="button primary" id="load-imagery"' + (!ready ? ' disabled title="Enable and verify Earth Engine in the Python/Colab session"' : '') + '>View satellite imagery</button><div class="imagery-message" id="imagery-message">' + (ready ? 'Loads a bounded Sentinel-2 composite. No detection is performed.' : 'Satellite imagery requires an authenticated Python/Colab session.') + '</div>' : '') + '<div class="profile-note">Reference candidate. Factory boundary, size, and current operation still need image review.</div>';
      if (state.map && zoom) { state.map.setView([p.latitude, p.longitude], 12); }
      if (pilot) {
        $('tile-plan').addEventListener('click', async () => {
          const result = await api('tiles');
          showStatus(result.requests.find(t => String(t.facility_id) === String(identity)), 'Pilot image acquisition plan');
        });
        $('load-imagery').addEventListener('click', async () => {
          $('load-imagery').disabled = true;
          $('imagery-message').textContent = 'Retrieving cloud-masked satellite imagery…';
          try {
            const image = await api('imagery', new URLSearchParams({facility_id: identity}));
            if (state.imagery) state.map.removeLayer(state.imagery);
            state.imagery = L.tileLayer(image.tile_url, {attribution: image.attribution, opacity:.9}).addTo(state.map);
            const b = image.bbox; state.map.fitBounds([[b[1],b[0]],[b[3],b[2]]]);
            $('imagery-message').textContent = `${image.scene_count} scenes used before pixel masking. Sentinel-2 composite; no AI detections.`;
            state.status = await api('status');
          } catch (error) { $('imagery-message').textContent = error.message; }
          finally { if ($('load-imagery')) $('load-imagery').disabled = false; }
        });
      }
    } catch (error) { showError(error.message); }
  }

  async function refresh(fit=false) {
    const sequence = ++state.sequence;
    $('connection').innerHTML = '<i></i> Updating selection…';
    $('download').disabled = true;
    try {
      const result = await api('facilities', queryParams());
      if (sequence !== state.sequence) return;
      state.features = result.features; state.page = 0;
      clearSelection(); renderMap(); renderTable();
      $('matching-count').textContent = result.total.toLocaleString();
      $('pilot-count').textContent = state.features.filter(f => state.pilotIDs.has(String(f.properties.facility_id))).length;
      $('province-count').textContent = new Set(state.features.map(f => f.properties.province)).size;
      $('filter-caption').textContent = state.pilot ? 'Pilot study area' : 'Across the current selection';
      $('results-description').textContent = `${result.total.toLocaleString()} inventory candidates${state.bbox ? ' · map bounds applied' : ''}${state.pilot ? ' · pilot only' : ''}`;
      $('connection').innerHTML = '<i></i> Backend connected';
      $('clear-bbox').hidden = !state.bbox;
      $('pilot-button').classList.toggle('selected', state.pilot);
      $('canada-button').classList.toggle('selected', !state.pilot);
      $('pilot-toggle').checked = state.pilot;
      syncMapButtons();
      showError(''); if (fit) fitResults();
    } catch (error) {
      if (sequence !== state.sequence) return;
      state.features = []; renderMap(); renderTable(); clearSelection();
      $('matching-count').textContent = '—'; $('pilot-count').textContent = '—'; $('province-count').textContent = '—';
      $('results-description').textContent = 'Data request failed. Results cleared to prevent showing a stale selection.';
      $('connection').textContent = 'Backend unavailable'; showError(error.message);
    } finally { if (sequence === state.sequence) $('download').disabled = !state.features.length; }
  }

  function switchTab(name) {
    for (const type of ['map','table']) {
      $(type + '-panel').hidden = type !== name;
      $(type + '-tab').classList.toggle('active', type === name);
      $(type + '-tab').setAttribute('aria-selected', String(type === name));
    }
    if (name === 'map' && state.map) setTimeout(() => state.map.invalidateSize(), 0);
  }

  function showStatus(value, title) {
    $('status-dialog').querySelector('h2').textContent = title || 'What the prototype demonstrates';
    $('status-json').textContent = JSON.stringify(value || state.status, null, 2);
    $('status-dialog').showModal();
  }

  function cancelDrawing(){
    state.drawing=false;state.firstCorner=null;
    $('draw-box').setAttribute('aria-pressed','false');$('draw-hint').hidden=true;
    if(state.map){state.map.getContainer().style.cursor='';renderMap();}
  }
  function closeMapPanels(){
    for(const name of ['region','sector']){$('map-'+name+'-panel').hidden=true;$('map-'+name+'-toggle').setAttribute('aria-expanded','false');}
  }
  function clearFilters(){
    $('search').value='';$('province').value='';$('sector').value='';state.bbox=null;state.pilot=false;state.targetsVisible=true;
    cancelDrawing();closeMapPanels();refresh(true);
  }
  function syncMapButtons(){
    $('target-layer').setAttribute('aria-pressed',String(state.targetsVisible));
    $('target-layer').textContent=state.targetsVisible?'Factories ●':'Factories ○';
    $('map-pilot').setAttribute('aria-pressed',String(state.pilot));
    for(const button of document.querySelectorAll('.map-filter-panel button')){
      const selected=button.dataset.filter==='province'?$('province').value:$('sector').value;
      button.setAttribute('aria-pressed',String(selected===button.dataset.value));
    }
  }
  function installMapFilters(){
    for(const type of ['region','sector']){
      const field=type==='region'?'province':'sector', options=type==='region'?state.metadata.provinces:state.metadata.sectors;
      for(const value of ['',...options]){
        const button=document.createElement('button');button.type='button';button.dataset.filter=field;button.dataset.value=value;
        button.textContent=value||('All '+(type==='region'?'Canada':'sectors'));
        button.addEventListener('click',()=>{$(field).value=value;state.bbox=null;state.pilot=false;closeMapPanels();refresh(true);});
        $('map-'+type+'-options').appendChild(button);
      }
    }
  }
  function bubble(text,role){
    const div=document.createElement('div');div.className='chat-bubble '+role;div.textContent=text;
    $('chat-messages').appendChild(div);
    while($('chat-messages').children.length>40)$('chat-messages').firstElementChild.remove();
    $('chat-messages').scrollTop=$('chat-messages').scrollHeight;
    return div;
  }
  async function sendChat(message){
    if(!state.assistant||state.chatBusy||!message.trim())return;
    state.chatBusy=true;$('chat-send').disabled=true;$('chat-input').value='';bubble(message,'user');
    $('chat-status').textContent='Understanding your request and checking the dataset…';
    try{
      const b=state.map?.getBounds();
      const viewport=b?[Math.max(-180,b.getWest()),Math.max(-90,b.getSouth()),Math.min(180,b.getEast()),Math.min(90,b.getNorth())]:null;
      const selected=state.features.find(f=>String(f.properties.facility_id)===state.selected);
      const answer=await state.assistant.respond(message,{filters:Object.fromEntries(queryParams()),viewport,selected,
        vision:{proposalCount:Number($('proposal-count').textContent)||0}});
      if(answer.action==='run_vision'){
        if(!state.vision)throw Error('Vision controls are unavailable. Check the Colab setup.');
        bubble(answer.reply,'assistant');
        const outcome=await state.vision.run();
        bubble(outcome?.message||$('vision-status').textContent,'assistant');
        $('chat-status').textContent='Vision command completed · proposals require review';
        return;
      }
      if(answer.apply){
        $('search').value=answer.filters.q||'';$('province').value=answer.filters.province||'';$('sector').value=answer.filters.sector||'';
        state.pilot=answer.filters.pilot==='1';state.bbox=answer.filters.bbox?answer.filters.bbox.split(',').map(Number):null;state.targetsVisible=true;
        closeMapPanels();await refresh(true);
        if(!$('error-banner').hidden)throw Error('The map update failed. Please retry after reconnecting the backend.');
      }
      const element=bubble(answer.reply,'assistant');
      if(answer.breakdown?.length){
        const list=document.createElement('ul');list.className='chat-breakdown';
        for(const [name,count] of answer.breakdown){const item=document.createElement('li');item.textContent=name+': '+count;list.appendChild(item);}
        element.appendChild(list);
      }
      $('chat-status').textContent='Intent AI + verified inventory counts · no image detections';
    }catch(error){bubble(error.message,'assistant');$('chat-status').textContent='Request could not be completed.';}
    finally{state.chatBusy=false;$('chat-send').disabled=false;$('chat-messages').scrollTop=$('chat-messages').scrollHeight;}
  }

  async function start() {
    initMap();
    for(const button of document.querySelectorAll('[data-question]'))button.disabled=true;
    $('map-tab').addEventListener('click', () => switchTab('map'));
    $('table-tab').addEventListener('click', () => switchTab('table'));
    $('search').addEventListener('input', () => { clearTimeout(searchTimer); searchTimer = setTimeout(() => refresh(), 250); });
    for (const id of ['province','sector']) $(id).addEventListener('change', () => refresh(true));
    $('reset').addEventListener('click',clearFilters);
    $('map-clear').addEventListener('click',clearFilters);
    $('target-layer').addEventListener('click',()=>{state.targetsVisible=!state.targetsVisible;renderMap();syncMapButtons();});
    $('map-pilot').addEventListener('click',()=>{state.pilot=!state.pilot;state.bbox=null;refresh(true);});
    for(const type of ['region','sector'])$('map-'+type+'-toggle').addEventListener('click',()=>{
      const wasHidden=$('map-'+type+'-panel').hidden;closeMapPanels();$('map-'+type+'-panel').hidden=!wasHidden;
      $('map-'+type+'-toggle').setAttribute('aria-expanded',String(wasHidden));
    });
    $('draw-box').addEventListener('click',()=>{
      if(!state.map)return;
      if(state.drawing){cancelDrawing();return;}
      closeMapPanels();state.drawing=true;state.firstCorner=null;state.map.getContainer().style.cursor='crosshair';
      $('draw-box').setAttribute('aria-pressed','true');$('draw-hint').textContent='Click the first corner, then the opposite corner. Escape cancels.';$('draw-hint').hidden=false;
    });
    document.addEventListener('keydown',event=>{if(event.key==='Escape'&&state.drawing)cancelDrawing();});
    $('chat-form').addEventListener('submit',event=>{event.preventDefault();sendChat($('chat-input').value);});
    $('chat-input').addEventListener('keydown',event=>{if(event.key==='Enter'&&!event.shiftKey){event.preventDefault();sendChat($('chat-input').value);}});
    for(const button of document.querySelectorAll('[data-question]'))button.addEventListener('click',()=>sendChat(button.dataset.question));
    $('canada-button').addEventListener('click', () => {state.pilot=false;state.bbox=null;refresh(true);});
    $('pilot-button').addEventListener('click', () => {state.pilot=true;state.bbox=null;refresh(true);});
    $('pilot-toggle').addEventListener('change', () => {state.pilot=$('pilot-toggle').checked;state.bbox=null;refresh(true);});
    $('fit-map').addEventListener('click', fitResults);
    $('viewport-filter').addEventListener('click', () => {
      if (!state.map) return;
      const b=state.map.getBounds();
      state.bbox=[Math.max(-180,b.getWest()),Math.max(-90,b.getSouth()),Math.min(180,b.getEast()),Math.min(90,b.getNorth())].map(n=>Number(n.toFixed(6)));
      refresh();
    });
    $('clear-bbox').addEventListener('click', () => {state.bbox=null;refresh();});
    $('prev-page').addEventListener('click', () => {state.page--;renderTable();});
    $('next-page').addEventListener('click', () => {state.page++;renderTable();});
    $('show-status').addEventListener('click', () => showStatus());
    $('progress-nav').addEventListener('click', () => $('progress-section').scrollIntoView({behavior:'smooth'}));
    $('explorer-nav').addEventListener('click', () => $('explorer-section').scrollIntoView({behavior:'smooth'}));
    $('download').addEventListener('click', async () => {
      const p=queryParams();p.set('format','csv');
      const url=new URL('./api/facilities',location.href);url.search=p;
      try {
        const response=await fetch(url,{credentials:'same-origin'});
        if(!response.ok) throw new Error('Export failed. Try again after checking filters.');
        const href=URL.createObjectURL(await response.blob()), a=document.createElement('a');
        a.href=href;a.download='factory_candidates.csv';a.click();setTimeout(()=>URL.revokeObjectURL(href),1000);
      } catch(error){showError(error.message);}
    });
    try {
      const [metadata,status,tiles] = await Promise.all([api('summary'),api('status'),api('tiles')]);
      state.metadata=metadata;state.status=status;state.pilotIDs=new Set(tiles.requests.map(t=>String(t.facility_id)));
      installMapFilters();
      for(const [id,options] of [['province',metadata.provinces],['sector',metadata.sectors]]) {
        for(const value of options){const o=document.createElement('option');o.value=value;o.textContent=value;$(id).appendChild(o);}
      }
      $('source-year').textContent=metadata.summary.report_year;
      $('snapshot-date').textContent='Source retrieved '+new Date(metadata.summary.source_retrieved_at_utc).toLocaleDateString('en-CA');
      $('runtime-label').textContent=status.runtime==='python'?'Python API · v1':'Hosted snapshot API · v1';
      if(status.earth_engine.ready) $('imagery-status').textContent='Earth Engine initialized in this session. Select a pilot site to verify a composite.';
      await refresh();
      state.vision=installVision({state,api,esc});
      try{
        const assistant=await api('assistant');
        state.assistant=new MapAssistant(assistant.model,{...metadata,cities:assistant.cities},params=>api('facilities',params));
        for(const button of document.querySelectorAll('[data-question]'))button.disabled=false;
        $('chat-send').disabled=false;$('chat-status').textContent='Trained on '+assistant.model.training_examples+' map requests · runs locally';
      }catch(error){$('chat-status').textContent='Assistant unavailable: '+error.message;}
    } catch(error){showError(error.message);$('connection').textContent='Backend unavailable';$('download').disabled=true;}
  }
  start();
})();
