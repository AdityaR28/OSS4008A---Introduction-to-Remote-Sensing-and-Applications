"""Exercise final Python widget state using Streamlit's official application test API."""
import importlib.util
from pathlib import Path
import unittest


@unittest.skipUnless(importlib.util.find_spec('streamlit'),'Install requirements-final.txt for final UI tests')
class FinalInterfaceTest(unittest.TestCase):
    def test_filter_empty_result_and_recorded_replay_workflow(self):
        from streamlit.testing.v1 import AppTest
        app=AppTest.from_file(str(Path(__file__).resolve().parents[1]/'final_app.py'),default_timeout=45).run()
        self.assertFalse(app.exception)
        self.assertEqual(app.metric[0].value,'2,333')
        next(b for b in app.button if b.label=='Ontario').click().run()
        self.assertFalse(app.exception)
        self.assertEqual(app.metric[0].value,'1,107')
        next(b for b in app.button if b.label=='All Canada').click().run()
        self.assertFalse(app.exception)
        self.assertEqual(app.metric[0].value,'2,333')
        next(b for b in app.button if b.label=='30-site pilot').click().run()
        self.assertFalse(app.exception)
        self.assertEqual(app.metric[0].value,'30')
        next(b for b in app.button if b.label=='All Canada').click().run()
        self.assertFalse(app.exception)
        self.assertEqual(app.metric[0].value,'2,333')
        app.text_input(key='search').set_value('definitely-nonexistent-facility-928374').run()
        self.assertFalse(app.exception)
        self.assertEqual(app.metric[0].value,'0')
        next(b for b in app.button if b.label=='View recorded test (not live)').click().run()
        self.assertFalse(app.exception)
        self.assertEqual(app.metric[3].value,'1')
        self.assertTrue(any('no new inference' in i.value for i in app.info))
        self.assertTrue(any('covers most of the image' in w.value for w in app.warning))
        # Conditional-expression magic must not print framework internals into the UI.
        self.assertEqual(len(app.get('doc_string')),0)


if __name__=='__main__':unittest.main()
