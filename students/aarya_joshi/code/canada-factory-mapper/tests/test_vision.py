"""Georeferencing/API plumbing. Test fakes are NOT evidence of model accuracy."""
import importlib.util
from io import BytesIO
import json
import threading
import time
import unittest
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from factory_mapper.detector import validate_bbox, pixel_box_to_geo, suppress_duplicates, feature_collection
from factory_mapper.server import start_server


class GeometryTests(unittest.TestCase):
    def test_north_up_pixel_edges_and_ring_closure(self):
        geometry=pixel_box_to_geo([0,0,100,50],100,100,[-80,43,-79,44])
        self.assertEqual(geometry['coordinates'][0],[[-80,44],[-80,43.5],[-79,43.5],[-79,44],[-80,44]])

    def test_invalid_or_too_large_bounds(self):
        for bbox in [[-80,44,-79,43],[float('nan'),43,-79,44],[0,0,2,2],[-80,43,-80,44],[True,1,2,3]]:
            with self.subTest(bbox=bbox),self.assertRaises(ValueError):validate_bbox(bbox)

    def test_pixels_outside_raster_are_rejected(self):
        for box in [[-1,0,10,10],[0,0,101,10],[5,5,5,7],[0,0,float('nan'),5]]:
            with self.assertRaises(ValueError):pixel_box_to_geo(box,100,100,[-80,43,-79,44])

    def test_duplicate_prompt_boxes_do_not_double_count(self):
        proposals=[{'box':[0,0,10,10],'score':.8},{'box':[1,1,10,10],'score':.7},{'box':[20,20,30,30],'score':.6}]
        self.assertEqual(len(suppress_duplicates(proposals)),2)

    def test_empty_output_stays_empty_and_honest(self):
        result=feature_collection([], (100,100),[-80,43,-79,44],{'source':'TEST_FIXTURE'})
        self.assertEqual(result['total'],0)
        self.assertFalse(result['verified_factory_detections'])

    def test_scene_spanning_proposal_is_flagged_not_confirmed(self):
        result=feature_collection([{'box':[0,0,100,100],'score':.8,'label':'TEST'}],(100,100),[-80,43,-79,44],{})
        self.assertEqual(result['features'][0]['properties']['quality_flags'],['scene_spanning_box'])
        self.assertTrue(result['quality_warnings'])
        self.assertFalse(result['verified_factory_detections'])


HAS_VISION=all(importlib.util.find_spec(m) is not None for m in ['PIL','torch','torchvision','transformers'])


@unittest.skipUnless(HAS_VISION,'Install requirements-vision.txt for vision HTTP plumbing tests.')
class VisionAPITests(unittest.TestCase):
    def setUp(self):
        class TestDetector:
            ready=True
            def predict(self,image,threshold=.25):
                return [{'box':[10,10,50,60],'score':.7,'label':'TEST_FIXTURE_FACTORY_PROPOSAL'}]
        def provider(config,bbox):
            from PIL import Image
            image=Image.new('RGB',(100,100),'grey'); buffer=BytesIO();image.save(buffer,format='PNG')
            return image,buffer.getvalue(),{'source':'TEST_FIXTURE_NOT_GEE','bbox_wgs84':bbox}
        self.server=start_server(port=0,enable_vision=True,raster_provider=provider,detector=TestDetector())
        self.base=f'http://127.0.0.1:{self.server.server_port}'
        self.token=self.request('/api/vision/session')[1]['token']

    def tearDown(self):
        self.server.shutdown();self.server.server_close()

    def request(self,path,body=None,token=None,content_type='application/json',raw=False):
        headers={}
        if body is not None:
            headers['Content-Type']=content_type
            if token is not None:headers['X-Factory-Session']=token
        payload=(body if isinstance(body,bytes) else json.dumps(body).encode()) if body is not None else None
        try:
            with urlopen(Request(self.base+path,data=payload,headers=headers),timeout=10) as response:
                data=response.read();return response.status,data if raw else json.loads(data)
        except HTTPError as exc:
            return exc.code,json.loads(exc.read())

    def test_not_ready_is_503_not_fake_success(self):
        self.assertEqual(self.request('/api/vision/jobs',{'bbox':[-79.9,43.2,-79.89,43.21]},self.token)[0],503)

    def test_token_and_content_type_required(self):
        payload={'bbox':[-79.9,43.2,-79.89,43.21]}
        self.assertEqual(self.request('/api/vision/jobs',payload)[0],403)
        self.assertEqual(self.request('/api/vision/jobs',payload,'bad-token')[0],403)
        self.assertEqual(self.request('/api/vision/jobs',payload,self.token,'text/plain')[0],415)

    def test_invalid_and_unbounded_requests_rejected(self):
        for payload in [{'bbox':[-80,43,-79,44]},{'facility_id':'unknown'},{'bbox':[0,0,.01,.01],'threshold':True},
                        {'bbox':[0,0,.01,.01],'url':'http://arbitrary.test'},[],b'not JSON']:
            self.assertEqual(self.request('/api/vision/jobs',payload,self.token)[0],400)
        self.assertEqual(self.request('/api/vision/jobs',b'x'*4097,self.token)[0],413)

    def test_real_http_job_assets_and_geojson_contract(self):
        self.server.factory_service.imagery_ready=True
        status,job=self.request('/api/vision/jobs',{'bbox':[-79.9,43.2,-79.89,43.21]},self.token)
        self.assertEqual(status,202)
        path='/api/vision/jobs/'+job['job_id']
        for _ in range(100):
            job=self.request(path)[1]
            if job['state'] not in {'queued','running'}:break
            time.sleep(.01)
        self.assertEqual(job['state'],'complete',job)
        result=self.request(path+'/predictions.geojson')[1]
        self.assertEqual(result['total'],1)
        self.assertEqual(result['provenance']['source'],'TEST_FIXTURE_NOT_GEE')
        self.assertFalse(result['verified_factory_detections'])
        for asset in ['source.png','annotated.png']:
            self.assertTrue(self.request(path+'/'+asset,raw=True)[1].startswith(b'\x89PNG\r\n\x1a\n'))
        self.assertEqual(self.request('/api/vision/jobs/'+'0'*24)[0],404)
        self.assertEqual(self.request(path+'/../../config.json')[0],404)

    def test_failure_is_explicit_without_leaking_error_credentials(self):
        self.server.factory_service.imagery_ready=True
        def fail(*args):raise ValueError('SECRET_TOKEN_MUST_NOT_LEAK')
        self.server.vision_jobs.provider=fail
        _,job=self.request('/api/vision/jobs',{'bbox':[-79.9,43.2,-79.89,43.21]},self.token)
        for _ in range(100):
            job=self.request('/api/vision/jobs/'+job['job_id'])[1]
            if job['state']=='failed':break
            time.sleep(.01)
        self.assertEqual(job['state'],'failed')
        self.assertNotIn('SECRET_TOKEN',json.dumps(job))
