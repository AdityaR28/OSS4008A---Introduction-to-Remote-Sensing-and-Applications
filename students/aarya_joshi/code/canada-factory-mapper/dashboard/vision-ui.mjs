/* Live vision runs in the authenticated Python/Colab session, never in Sites. */
export function installVision({state,api,esc}) {
  const $=id=>document.getElementById(id);
  let busy=false, ready=false, overlay=null, polygons=null, sessionToken=null, fitting=false, autoTimer=null;
  const assets=[];
  const setStatus=message=>{$('vision-status').textContent=message;};
  const clear=()=>{
    for(const layer of [overlay,polygons])if(layer&&state.map)state.map.removeLayer(layer);
    overlay=polygons=null;$('vision-preview').hidden=true;$('proposal-count').textContent='0';
    $('vision-export').hidden=true;
    for(const href of assets.splice(0))URL.revokeObjectURL(href);
  };
  async function refreshStatus(){
    try{
      const status=await api('vision/status');
      ready=status.ready;
      $('run-vision').disabled=busy||!status.ready||!state.map;
      setStatus(status.ready?'GEE connected · pretrained vision model available. Select a pilot site or draw a small box.':
        'Live vision runs in Colab. Run the notebook setup, Google sign-in, and server cells. The hosted snapshot does not run PyTorch.');
      return status;
    }catch(error){$('run-vision').disabled=true;setStatus('Vision unavailable: '+error.message);}
  }
  async function showResult(job){
    clear();
    const b=job.bbox;
    // Blobs carry Colab proxy authentication; reject failed image responses.
    const sourceResponse=await fetch(new URL(job.source_url,location.href),{credentials:'same-origin'});
    if(!sourceResponse.ok)throw Error('Could not load the inference raster.');
    const source=URL.createObjectURL(await sourceResponse.blob());assets.push(source);
    overlay=L.imageOverlay(source,[[b[1],b[0]],[b[3],b[2]]],{opacity:.9,attribution:job.result.provenance.attribution||'GEE Sentinel-2'}).addTo(state.map);
    polygons=L.geoJSON(job.result,{style:{color:'#dc653e',weight:2,fillOpacity:.08},onEachFeature:(feature,layer)=>{
      const p=feature.properties;
      layer.bindPopup('<strong>Unreviewed model proposal</strong><br>'+esc(p.label)+'<br>Model score: '+p.score.toFixed(3)+'<br>Not a verified factory boundary.'+(p.quality_flags?.length?'<br><strong>Quality warning: scene-spanning box</strong>':''));
    }}).addTo(state.map);
    fitting=true;
    state.map.fitBounds([[b[1],b[0]],[b[3],b[2]]],{padding:[20,20],animate:false});
    fitting=false;
    $('proposal-count').textContent=String(job.result.total);
    $('vision-image').src=new URL(job.annotated_url,location.href).href;
    $('vision-preview').hidden=false;
    $('vision-export').href=new URL(job.export_url,location.href).href;$('vision-export').hidden=false;
    $('vision-source-export').href=new URL(job.source_url,location.href).href;
    $('vision-annotated-export').href=new URL(job.annotated_url,location.href).href;
    const p=job.result.provenance;
    $('vision-evidence').textContent=`${job.recorded?'RECORDED REPLAY — no new inference. ':''}${job.result.total} unreviewed proposals · ${p.scene_count} scenes · native ${p.native_resolution_m} m imagery · ${p.width} × ${p.height} pixels. Area: ${b.map(v=>v.toFixed(5)).join(', ')}. These scores are not calibrated probabilities. ${(job.result.quality_warnings||[]).join(' ')}`;
    setStatus(job.recorded?'Recorded November 23 GEE/PyTorch test case. This is replay, not live inference; the scene-spanning box is a known localization failure.':'Inference complete. Orange boxes are pretrained-model proposals—not inventory points or confirmed factory detections.');
  }
  async function run(requestedBox=null){
    if(busy)return {message:'A vision job is already running.'};
    if(!ready)return {message:'Live vision requires the authenticated Python/Colab runtime. Run the notebook GEE and vision setup cells first.'};
    let selection;
    if(Array.isArray(requestedBox))selection={bbox:requestedBox};
    else if(state.bbox)selection={bbox:state.bbox};
    else if(state.selected&&state.pilotIDs.has(String(state.selected)))selection={facility_id:state.selected};
    else{const message='Select one pilot facility marker, or use Select box to draw an area no larger than 5 km per side.';setStatus(message);return {message};}
    busy=true;$('run-vision').disabled=true;$('clear-vision').disabled=true;$('recorded-vision').disabled=true;
    try{
      if(!sessionToken)sessionToken=(await api('vision/session')).token;
      setStatus('Starting a bounded GEE image request…');
      const response=await fetch(new URL('./api/vision/jobs',location.href),{
        method:'POST',credentials:'same-origin',headers:{'Content-Type':'application/json','X-Factory-Session':sessionToken},
        body:JSON.stringify({...selection,threshold:Number($('vision-threshold').value)})});
      let job=await response.json();if(!response.ok)throw Error(job.error||'Vision job failed to start.');
      const deadline=Date.now()+10*60*1000;
      while(['queued','running'].includes(job.state)){
        setStatus(job.stage+'… The first model download can take several minutes.');
        if(Date.now()>deadline)throw Error('Inference is still running. Check the Colab runtime before retrying.');
        await new Promise(resolve=>setTimeout(resolve,2000));
        job=await api('vision/jobs/'+job.job_id);
      }
      if(job.state!=='complete')throw Error(job.error||'No completed inference result.');
      await showResult(job);
      return {message:`Completed: ${job.result.total} unreviewed model proposals. See the orange boxes, image preview, and GeoJSON export. No factory accuracy is established.`};
    }catch(error){setStatus(error.message);return {message:error.message};}
    finally{busy=false;$('run-vision').disabled=!ready;$('clear-vision').disabled=false;$('recorded-vision').disabled=false;}
  }
  $('run-vision').addEventListener('click',()=>run());
  $('recorded-vision').addEventListener('click',async()=>{
    if(busy||!state.map)return;
    busy=true;$('recorded-vision').disabled=true;$('run-vision').disabled=true;
    try{await showResult(await api('vision/demo'));}catch(error){setStatus('Recorded case unavailable: '+error.message);}
    finally{busy=false;$('recorded-vision').disabled=false;$('run-vision').disabled=!ready;}
  });
  $('clear-vision').addEventListener('click',()=>{clear();refreshStatus();});
  $('vision-threshold').addEventListener('input',()=>{$('vision-score').textContent=Number($('vision-threshold').value).toFixed(2);});
  if(state.map)state.map.on('moveend',()=>{
    if(fitting||busy||!$('vision-auto').checked||$('run-vision').disabled)return;
    clearTimeout(autoTimer);
    autoTimer=setTimeout(()=>{
      if(busy||!$('vision-auto').checked)return;
      const b=state.map.getBounds(),box=[b.getWest(),b.getSouth(),b.getEast(),b.getNorth()];
      const width=(box[2]-box[0])*111.32*Math.cos((box[1]+box[3])/2*Math.PI/180),height=(box[3]-box[1])*111.32;
      if(width>5||height>5||box[0]<-180||box[2]>180){setStatus('Automatic vision paused: zoom in to a view at most 5 km per side.');return;}
      run(box);
    },1000);
  });
  refreshStatus();
  return {run,refreshStatus,clear};
}
