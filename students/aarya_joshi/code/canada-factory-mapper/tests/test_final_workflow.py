"""Final user-task checks; test success is not detector accuracy evidence."""
from pathlib import Path
import unittest

from factory_mapper.service import FactoryService
from factory_mapper.final_workflow import respond,query,drawing_bbox,recorded_result

ROOT=Path(__file__).resolve().parents[1]


class FinalUserTasks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.service=FactoryService(ROOT)

    def test_chat_ontario_changes_map_query(self):
        answer=respond(self.service,'Show factories in Ontario',{'q':'Toronto','bbox':'-80,43,-79,44'})
        self.assertTrue(answer['apply'])
        self.assertEqual(query(self.service,answer['filters'])['total'],1107)
        self.assertNotIn('bbox',answer['filters'])

    def test_chat_count_pilot_and_summary(self):
        answer=respond(self.service,'How many pilot sites are there?')
        self.assertEqual(answer['count'],30)
        summary=respond(self.service,'Summarize the current selection',{'province':'ON','sector':'Chemicals'})
        self.assertIn('186',summary['reply'])
        self.assertIn('Chemicals: 186',summary['reply'])

    def test_ambiguous_provinces_do_not_change_filters(self):
        initial={'sector':'Chemicals'}
        answer=respond(self.service,'Show Ontario and Alberta',initial)
        self.assertFalse(answer['apply'])
        self.assertEqual(initial,{'sector':'Chemicals'})

    def test_reset_and_unsupported_question(self):
        self.assertEqual(respond(self.service,'Clear all filters',{'province':'ON'})['filters'],{})
        self.assertFalse(respond(self.service,'write a sonnet about a giraffe')['apply'])

    def test_vision_command_is_not_inventory_count(self):
        self.assertEqual(respond(self.service,'Analyze selected area')['action'],'vision')
        self.assertIsNone(respond(self.service,'Detect factories in Canada')['action'])
        self.assertIn('7 unreviewed',respond(self.service,'How many proposals?',proposal_count=7)['reply'])

    def test_drawn_box_is_bounded_and_order_independent(self):
        box={'geometry':{'type':'Polygon','coordinates':[[[-79.75,43.23],[-79.74,43.23],[-79.74,43.24],[-79.75,43.24],[-79.75,43.23]]]}}
        self.assertEqual(drawing_bbox(box),[-79.75,43.23,-79.74,43.24])
        box['geometry']['coordinates'][0][0]=[-90,40]
        with self.assertRaises(ValueError):drawing_bbox(box)

    def test_recorded_case_never_claims_live_or_verified(self):
        saved=recorded_result(ROOT)
        self.assertTrue(saved['recorded'])
        self.assertFalse(saved['result']['verified_factory_detections'])
        self.assertIn('scene_spanning_box',saved['result']['features'][0]['properties']['quality_flags'])

    def test_empty_inventory_query_exports_header(self):
        empty=query(self.service,{'q':'definitely-nonexistent-facility-928374'})
        self.assertEqual(empty['total'],0)
        self.assertEqual(len(self.service.csv_export(empty).splitlines()),1)


if __name__=='__main__':unittest.main()
