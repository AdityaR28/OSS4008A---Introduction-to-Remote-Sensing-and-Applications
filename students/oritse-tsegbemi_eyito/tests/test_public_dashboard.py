"""Run the shared-app checks in Google Colab before deployment."""

import copy
import json
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from ships_ports import (
    ChatUnavailable,
    ask_assistant,
    drawing_bounds,
    map_overlay,
    result_context,
    validate_action,
    validate_selection,
)

PROJECT = Path(__file__).resolve().parents[1]


def live_result():
    """Synthetic completed inference; never load a bundled detection result."""
    import io

    from PIL import Image

    image = io.BytesIO()
    Image.new("RGB", (32, 32), color=(20, 40, 60)).save(image, format="PNG")
    metadata = {
        "acquired_utc": "2025-07-26T15:20:32Z", "image_id": "synthetic",
        "threshold": 0.55, "bounds_wgs84": [-63.58, 44.615, -63.545, 44.64],
        "raster_transform": [0.001, 0, -63.58, 0, -0.001, 44.64],
        "raster_crs": "EPSG:4326", "detection_count": 0,
    }
    geojson = {"type": "FeatureCollection", "features": []}
    return {
        "kind": "live", "label": "Live satellite analysis", "stem": "synthetic",
        "metadata": metadata, "geojson": geojson,
        "files": {"png": image.getvalue(), "json": json.dumps(metadata).encode(),
                  "geojson": json.dumps(geojson).encode(), "csv": b"detection_id,confidence\n"},
    }


class SharedDashboardChecks(unittest.TestCase):
    def test_free_router_and_bounded_history(self):
        response = Mock(status_code=200)
        response.json.return_value = {
            "model": "free-provider/model",
            "choices": [{"message": {"content": "Six predictions."}}],
        }
        with patch("ships_ports.requests.post", return_value=response) as post:
            history = [{"role": "user", "content": "A previous question"}] * 20
            answer = ask_assistant("How many ships?", history, {"predictions": 6}, "test-key")
        self.assertEqual(answer["text"], "Six predictions.")
        payload = post.call_args.kwargs["json"]
        self.assertEqual(payload["model"], "openrouter/free")
        self.assertEqual(len(payload["messages"]), 11)
        self.assertNotIn("test-key", json.dumps(payload))

    def test_provider_limits_and_malformed_response(self):
        with patch("ships_ports.requests.post", return_value=Mock(status_code=429)) as post:
            with self.assertRaisesRegex(ChatUnavailable, "usage limit"):
                ask_assistant("Explain", [], {}, "test-key")
            self.assertEqual(post.call_count, 1)
        response = Mock(status_code=200)
        response.json.return_value = {"choices": [{"message": None}]}
        with patch("ships_ports.requests.post", return_value=response):
            with self.assertRaises(ChatUnavailable):
                ask_assistant("Explain", [], {}, "test-key")
        with patch("ships_ports.requests.post") as post:
            with self.assertRaises(ChatUnavailable):
                ask_assistant("Explain", [], {}, "")
            post.assert_not_called()

    def test_only_defined_map_actions(self):
        call = {"function": {"name": "show_example", "arguments": '{"location":"Vancouver"}'}}
        with self.assertRaises(ChatUnavailable):
            validate_action(call)
        reference_filter = {
            "function": {"name": "filter_ports", "arguments": '{"province":"Yukon","query":""}'}
        }
        action = validate_action(reference_filter)
        self.assertEqual(action, {"name": "filter_ports", "province": "YT", "query": ""})
        call["function"] = {"name": "run_code", "arguments": '{"code":"anything"}'}
        with self.assertRaises(ChatUnavailable):
            validate_action(call)

    def test_live_context_is_immutable_and_georeferenced(self):
        result = live_result()
        before = copy.deepcopy(result["metadata"])
        context = result_context(result, 1, "YT", "", [-123.115, 49.285, -123.08, 49.31])
        self.assertEqual(result["metadata"], before)
        self.assertEqual(context["displayed_run"]["predicted_ships"], 0)
        self.assertFalse(context["requested_area_has_been_processed"])
        image, bounds = map_overlay(result)
        self.assertTrue(image.startswith(b"\x89PNG"))
        self.assertLess(bounds[0][0], bounds[1][0])
        self.assertLess(bounds[0][1], bounds[1][1])

    def test_selection_limits(self):
        with self.assertRaises(ValueError):
            validate_selection([-140, 42, -53, 83])
        feature = {
            "geometry": {
                "type": "Polygon",
                "coordinates": [
                    [
                        [-63.58, 44.615],
                        [-63.545, 44.615],
                        [-63.545, 44.64],
                        [-63.58, 44.64],
                        [-63.58, 44.615],
                    ]
                ],
            }
        }
        self.assertEqual(drawing_bounds(feature), [-63.58, 44.615, -63.545, 44.64])

    def test_app_starts_empty_and_chat_only_filters_facilities(self):
        from streamlit.testing.v1 import AppTest

        with patch("streamlit_folium.st_folium", return_value={}):
            app = AppTest.from_file(str(PROJECT / "code/app.py")).run(timeout=45)
            self.assertFalse(app.exception)
            self.assertIsNone(app.session_state["result"])
            self.assertEqual(app.metric[0].value, "—")
            self.assertFalse(any("example" in b.label.lower() for b in app.button))
            self.assertEqual(len(app.get("download_button")), 0)
            app.session_state["pending_chat"] = {
                "prompt": "Filter to Yukon",
                "response": {"text": "", "actions": [
                    {"name": "filter_ports", "province": "YT", "query": ""}
                ], "model": "test/free"},
            }
            app.run(timeout=45)
            self.assertFalse(app.exception)
            self.assertEqual(app.session_state["province"], "YT")
            self.assertIsNone(app.session_state["result"])
            other = AppTest.from_file(str(PROJECT / "code/app.py")).run(timeout=45)
            self.assertFalse(other.exception)
            self.assertIsNone(other.session_state["result"])
            self.assertEqual(other.session_state["messages"], [])

    def test_no_result_context_does_not_invent_predictions(self):
        context = result_context(None, 1396, "All", "", [-63.58, 44.615, -63.545, 44.64])
        self.assertIsNone(context["displayed_run"])
        self.assertFalse(context["requested_area_has_been_processed"])
        self.assertEqual(context["capabilities"], ["filter_ports"])

    def test_date_slider_drives_live_request(self):
        from datetime import date

        from streamlit.testing.v1 import AppTest

        result = live_result()
        result["kind"] = "live"
        result["label"] = "Live satellite analysis"
        with (
            patch("streamlit_folium.st_folium", return_value={}),
            patch.dict("os.environ", {"ALLOW_COLAB_AUTH": "1"}),
            patch("ships_ports.load_model", return_value=(None, "cpu")),
            patch("ships_ports.run_live", return_value=result) as live,
        ):
            app = AppTest.from_file(str(PROJECT / "code/app.py")).run(timeout=45)
            self.assertFalse(app.exception)
            dates = next(
                widget for widget in app.slider if widget.label == "Acquisition date range"
            )
            dates.set_value((date(2025, 7, 1), date(2025, 7, 31)))
            next(button for button in app.button if button.label == "Detect ships").click()
            app.run(timeout=45)
            self.assertFalse(app.exception)
            self.assertEqual(live.call_count, 1)
            self.assertEqual(live.call_args.args[4:6], ("2025-07-01", "2025-08-01"))
            self.assertEqual(app.session_state["result"]["kind"], "live")





class LiveFailureChecks(unittest.TestCase):
    def test_display_controls_do_not_rerun_inference_or_change_exports(self):
        from streamlit.testing.v1 import AppTest

        result = live_result()
        result["files"]["image_png"] = result["files"]["png"]
        with (
            patch("streamlit_folium.st_folium", return_value={}),
            patch.dict("os.environ", {"ALLOW_COLAB_AUTH": "1"}),
            patch("ships_ports.load_model", return_value=(None, "cpu")),
            patch("ships_ports.run_live", return_value=result) as live,
        ):
            app = AppTest.from_file(str(PROJECT / "code/app.py")).run(timeout=45)
            next(b for b in app.button if b.label == "Detect ships").click()
            app.run(timeout=45)
            self.assertFalse(app.exception)
            before = copy.deepcopy(app.session_state["result"])
            next(s for s in app.slider if s.label == "Image brightness").set_value(1.2)
            next(c for c in app.checkbox if c.label == "Show confidence labels").check()
            app.run(timeout=45)
            self.assertFalse(app.exception)
            self.assertEqual(live.call_count, 1)
            self.assertEqual(app.session_state["result"], before)

    def test_older_session_precomputed_result_is_cleared(self):
        from streamlit.testing.v1 import AppTest

        with patch("streamlit_folium.st_folium", return_value={}):
            app = AppTest.from_file(str(PROJECT / "code/app.py")).run(timeout=45)
            app.session_state["result"] = {"kind": "saved"}
            app.run(timeout=45)
            self.assertFalse(app.exception)
            self.assertIsNone(app.session_state["result"])
            self.assertEqual(len(app.get("download_button")), 0)

    def test_failed_live_request_never_substitutes_precomputed_results(self):
        from streamlit.testing.v1 import AppTest

        with (
            patch("streamlit_folium.st_folium", return_value={}),
            patch.dict("os.environ", {"ALLOW_COLAB_AUTH": "1"}),
            patch("ships_ports.load_model", return_value=(None, "cpu")),
            patch("ships_ports.run_live", side_effect=ValueError("Service unavailable")),
        ):
            app = AppTest.from_file(str(PROJECT / "code/app.py")).run(timeout=45)
            self.assertFalse(app.exception)
            next(b for b in app.button if b.label == "Detect ships").click()
            app.run(timeout=45)
            self.assertFalse(app.exception)
            self.assertIsNone(app.session_state["result"])
            self.assertEqual(app.error[0].value, "Service unavailable")
            self.assertEqual(len(app.get("download_button")), 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
