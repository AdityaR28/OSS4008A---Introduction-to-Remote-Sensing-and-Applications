"""Exercise actual Python HTTP routes, filters, error paths, and export contracts."""

import csv
from io import StringIO
import json
import unittest
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import urlopen

from factory_mapper.server import start_server
from factory_mapper.service import FactoryService, QueryError


class APITests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = start_server(port=0)
        cls.base = f"http://127.0.0.1:{cls.server.server_port}"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def request(self, path, params=None):
        url = self.base + path + ("?" + urlencode(params) if params else "")
        try:
            with urlopen(url, timeout=10) as response:
                return response.status, response.headers, response.read().decode()
        except HTTPError as exc:
            return exc.code, exc.headers, exc.read().decode()

    def get_json(self, path, params=None):
        status, headers, body = self.request(path, params)
        return status, json.loads(body)

    def test_status_is_explicit_about_unfinished_steps(self):
        status, body = self.get_json('/api/status')
        self.assertEqual(status, 200)
        self.assertTrue(body['dashboard_api_connected'])
        self.assertFalse(body['shared_course_ui_connected'])
        self.assertFalse(body['earth_engine']['ready'])
        self.assertFalse(body['model']['trained'])

    def test_artifact_counts_match_api(self):
        _, metadata = self.get_json('/api/summary')
        status, result = self.get_json('/api/facilities')
        self.assertEqual(status, 200)
        self.assertEqual(result['total'], metadata['summary']['candidate_count'])
        self.assertEqual(result['returned'], result['total'])

    def test_assistant_metadata_is_a_separate_language_model(self):
        status, metadata = self.get_json('/api/assistant')
        self.assertEqual(status,200)
        self.assertEqual(metadata['model']['training_examples'],67)
        self.assertFalse(metadata['model']['satellite_image_detector'])
        self.assertIn('Hamilton',metadata['cities'])

    def test_recorded_vision_case_is_explicitly_replay(self):
        import hashlib
        status,case=self.get_json('/api/vision/demo')
        self.assertEqual(status,200)
        self.assertTrue(case['recorded'])
        self.assertEqual(case['runtime_mode'],'recorded_replay')
        self.assertFalse(case['result']['verified_factory_detections'])
        self.assertIn('scene_spanning_box',case['result']['features'][0]['properties']['quality_flags'])
        with urlopen(self.base+'/api/vision/demo/source.png') as response:
            self.assertEqual(hashlib.sha256(response.read()).hexdigest(),case['result']['provenance']['sha256'])

    def test_province_filter(self):
        _, result = self.get_json('/api/facilities', {'province':'ON'})
        self.assertGreater(result['total'], 0)
        self.assertTrue(all(f['properties']['province']=='ON' for f in result['features']))

    def test_pilot_filter_contains_exact_requested_sites(self):
        _, result = self.get_json('/api/facilities', {'pilot':'1'})
        _, tiles = self.get_json('/api/tiles')
        self.assertEqual({f['properties']['facility_id'] for f in result['features']},
                         {t['facility_id'] for t in tiles['requests']})

    def test_bbox_uses_longitude_latitude_order(self):
        _, result = self.get_json('/api/facilities', {'bbox':'-80.2,42.8,-78.4,44.4'})
        self.assertGreater(result['total'], 0)
        self.assertTrue(all(-80.2 <= f['geometry']['coordinates'][0] <= -78.4 and
                            42.8 <= f['geometry']['coordinates'][1] <= 44.4 for f in result['features']))

    def test_combined_filters_and_pagination(self):
        _, all_results = self.get_json('/api/facilities', {'province':'ON','q':'hamilton'})
        _, page = self.get_json('/api/facilities', {'province':'ON','q':'hamilton','limit':'2','offset':'1'})
        self.assertEqual(page['features'], all_results['features'][1:3])
        self.assertEqual(page['total'], all_results['total'])

    def test_csv_export_matches_selection(self):
        _, selected = self.get_json('/api/facilities', {'province':'ON','pilot':'1'})
        status, headers, text = self.request('/api/facilities', {'province':'ON','pilot':'1','format':'csv'})
        self.assertEqual(status, 200)
        self.assertIn('text/csv', headers['Content-Type'])
        rows = list(csv.DictReader(StringIO(text)))
        self.assertEqual({r['facility_id'] for r in rows}, {f['properties']['facility_id'] for f in selected['features']})

    def test_invalid_queries_fail_with_400(self):
        for params in [{'bbox':'NaN,0,2,3'}, {'bbox':'-80,44,-79,42'}, {'limit':'0'},
                       {'offset':'-1'}, {'province':'XX'}, {'pilot':'yes'}, {'sector':'not-a-sector'},
                       {'format':'xml'}, {'q':'x'*201}, {'unknown':'value'}, {'limit':'2.5'}]:
            with self.subTest(params=params):
                status, body = self.get_json('/api/facilities', params)
                self.assertEqual(status, 400)
                self.assertEqual(body['code'], 'INVALID_QUERY')

    def test_empty_search_is_real_empty_result(self):
        _, result = self.get_json('/api/facilities', {'q':'no-such-facility-928375928375'})
        self.assertEqual(result['total'], 0)
        self.assertEqual(result['features'], [])

    def test_details_and_not_found(self):
        _, facilities = self.get_json('/api/facilities', {'limit':'1'})
        identity = facilities['features'][0]['properties']['facility_id']
        _, detail = self.get_json('/api/facilities/'+identity)
        self.assertEqual(detail, facilities['features'][0])
        self.assertEqual(self.get_json('/api/facilities/does-not-exist')[0], 404)
        self.assertEqual(self.get_json('/not-a-route')[0], 404)

    def test_imagery_unavailable_is_not_fake_success(self):
        _, tiles = self.get_json('/api/tiles')
        status, body = self.get_json('/api/imagery', {'facility_id':tiles['requests'][0]['facility_id']})
        self.assertEqual(status, 503)
        self.assertEqual(body['code'],'EARTH_ENGINE_NOT_READY')
        self.assertNotIn('tile_url',body)

    def test_dashboard_assets_and_path_traversal(self):
        for path, expected in [('/', 'text/html'),('/app.js','application/javascript'),('/styles.css','text/css'),('/assistant.css','text/css'),('/assistant-engine.mjs','application/javascript')]:
            status, headers, _ = self.request(path)
            self.assertEqual(status, 200)
            self.assertIn(expected, headers['Content-Type'])
        self.assertEqual(self.request('/../config.local.example.json')[0], 404)


if __name__ == '__main__':
    unittest.main()
