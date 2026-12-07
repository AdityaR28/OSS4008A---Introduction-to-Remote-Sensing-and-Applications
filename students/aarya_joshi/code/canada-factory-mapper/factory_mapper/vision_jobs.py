"""Session-only asynchronous GEE -> PyTorch -> GeoJSON jobs; no public tunnel."""
from datetime import datetime, timezone
import importlib.util
from io import BytesIO
import json
import secrets
import threading
from .detector import GroundedFactoryDetector, validate_bbox, feature_collection, draw_proposals, MODEL_ID, MODEL_REVISION


class VisionUnavailable(RuntimeError):
    pass


class JobBusy(RuntimeError):
    pass


class VisionJobs:
    def __init__(self, service, enabled=False, raster_provider=None, detector=None):
        self.service=service
        self.enabled=enabled
        self.detector=detector or GroundedFactoryDetector()
        self.provider=raster_provider
        self.jobs={}
        self.assets={}
        self.lock=threading.Lock()
        self.session_token=secrets.token_urlsafe(32)

    def status(self):
        dependencies=all(importlib.util.find_spec(name) is not None for name in ['torch','torchvision','transformers','PIL'])
        return {'enabled':self.enabled,'dependencies_installed':dependencies,
                'gee_initialized':self.service.imagery_ready,
                'ready':self.enabled and dependencies and self.service.imagery_ready,
                'weights_loaded':self.detector.ready,'model_id':MODEL_ID,'model_revision':MODEL_REVISION,
                'mode':'pretrained_zero_shot','fine_tuned_on_canada':False,
                'canadian_detection_metrics':None,
                'notice':'Real vision model; proposals require review. No Canadian-factory accuracy is established.'}

    def submit(self, request):
        if not isinstance(request,dict) or set(request)-{'bbox','facility_id','threshold'}:
            raise ValueError('Supply only bbox or facility_id, and an optional threshold.')
        if ('bbox' in request)==('facility_id' in request):
            raise ValueError('Choose exactly one selected facility or a drawn box.')
        if 'facility_id' in request:
            identity=str(request['facility_id'])
            tile=next((t for t in self.service.tiles if str(t['facility_id'])==identity),None)
            if tile is None:
                raise ValueError('Select a pilot site, or draw a small box.')
            bbox=tile['bbox_wgs84']
        else:
            bbox=request['bbox']
        bbox=validate_bbox(bbox)
        threshold=request.get('threshold',.25)
        if isinstance(threshold,bool) or not isinstance(threshold,(int,float)) or not .05<=threshold<=.90:
            raise ValueError('Threshold must be 0.05–0.90.')
        state=self.status()
        if not state['ready']:
            raise VisionUnavailable('In Colab run the vision dependency and Google sign-in cells, then start the server with vision and GEE enabled.')
        with self.lock:
            if any(j['state'] in {'queued','running'} for j in self.jobs.values()):
                raise JobBusy('One image is already being processed. Wait for it before starting another.')
            # Bound memory to the last five jobs including their PNG assets.
            while len(self.jobs)>=5:
                oldest=next(iter(self.jobs));self.jobs.pop(oldest);self.assets.pop(oldest,None)
            identity=secrets.token_hex(12)
            self.jobs[identity]={'job_id':identity,'state':'queued','stage':'Queued','bbox':bbox,'threshold':threshold,
                                 'created_at_utc':datetime.now(timezone.utc).isoformat()}
        threading.Thread(target=self._run,args=(identity,),daemon=True).start()
        return self.get(identity)

    def _run(self, identity):
        try:
            with self.lock:
                job=self.jobs[identity];job.update(state='running',stage='Retrieving cloud-masked GEE imagery')
                bbox,threshold=job['bbox'],job['threshold']
            if self.provider is None:
                from .earth_engine import inference_raster
                provider=inference_raster
            else:
                provider=self.provider
            image,raw,provenance=provider(self.service.config,bbox)
            self.service.imagery_state='live_composite_verified_in_this_session'
            with self.lock:
                job['stage']='Loading the pretrained vision model and running inference'
            proposals=self.detector.predict(image,threshold=threshold)
            result=feature_collection(proposals,image.size,bbox,provenance)
            # Retain images and model evidence in session memory, not credential-bearing URLs.
            annotated=BytesIO();draw_proposals(image,proposals).save(annotated,format='PNG')
            with self.lock:
                self.assets[identity]={'source.png':raw,'annotated.png':annotated.getvalue()}
                job.update(state='complete',stage='Complete — review the model proposals',result=result,
                           source_url=f'./api/vision/jobs/{identity}/source.png',
                           annotated_url=f'./api/vision/jobs/{identity}/annotated.png',
                           export_url=f'./api/vision/jobs/{identity}/predictions.geojson',
                           completed_at_utc=datetime.now(timezone.utc).isoformat())
        except Exception:
            with self.lock:
                self.jobs[identity].update(state='failed',stage='Failed',
                    error='Image retrieval or inference failed. Check the Colab GEE preview and model smoke-test cells. No detections were fabricated.')

    def get(self, identity):
        with self.lock:
            job=self.jobs.get(identity)
            return json.loads(json.dumps(job)) if job else None

    def asset(self, identity, filename):
        with self.lock:
            return self.assets.get(identity,{}).get(filename)
