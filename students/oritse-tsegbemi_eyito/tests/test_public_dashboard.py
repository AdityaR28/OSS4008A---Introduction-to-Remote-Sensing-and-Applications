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
        self.assertIn("filter_ports", context["capabilities"])
        self.assertIn("run_detection", context["capabilities"])
        self.assertEqual(len(context["capabilities"]), 8)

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


class AssistantCommandChecks(unittest.TestCase):
    def test_partial_model_plan_continues_after_actual_tool_results_without_repeating_analysis(self):
        from ships_ports import finish_assistant_request

        result = live_result()
        runner = Mock(return_value=result)
        first = {"text": "", "actions": [{"name": "run_detection"}], "model": "test/free"}
        following = Mock(side_effect=[
            {"text": "", "model": "test/free", "actions": [
                {"name": "run_detection"},  # a provider repeat must never rerun inference
                {"name": "summarize_results", "limit": 5},
                {"name": "prepare_export", "format": "geojson"},
            ]},
            {"text": "Finished.", "actions": [], "model": "test/free"},
        ])
        state = {"result": None}
        answer, _ = finish_assistant_request(state, first, [], runner, following)
        self.assertEqual(runner.call_count, 1)
        self.assertEqual(following.call_count, 2)
        self.assertIn("Live analysis completed", answer)
        self.assertIn("Prepared geojson", answer)
        self.assertEqual(state["prepared_exports"]["geojson"]["data"], result["files"]["geojson"])
        conversation = following.call_args.args[0]
        tool_messages = [m for m in conversation if m["role"] == "tool"]
        self.assertTrue(any("Already completed" in m["content"] for m in tool_messages))
        self.assertTrue(any("0 predictions" in m["content"] for m in tool_messages))

    def test_followup_failure_preserves_completed_commands(self):
        from ships_ports import finish_assistant_request

        state = {}
        runner = Mock()
        first = {"text": "", "actions": [{"name": "select_area", "location": "Vancouver"}], "model": "test/free"}
        answer, _ = finish_assistant_request(state, first, [], runner,
                                             Mock(side_effect=ChatUnavailable("Provider limit")))
        self.assertIn("Selected Vancouver", answer)
        self.assertIn("Follow-up unavailable", answer)
        self.assertEqual(state["selection"], [-123.115, 49.285, -123.08, 49.31])
        runner.assert_not_called()

    def test_followup_request_contains_tool_results_and_updated_context(self):
        response = Mock(status_code=200)
        response.json.return_value = {"choices": [{"message": {"content": "Finished."}}]}
        continuation = [
            {"role": "assistant", "content": None, "tool_calls": [{
                "id": "call1", "type": "function", "function": {"name": "run_detection", "arguments": "{}"}}]},
            {"role": "tool", "tool_call_id": "call1", "content": "15 predictions"},
        ]
        with patch("ships_ports.requests.post", return_value=response) as post:
            ask_assistant("Run and export", [], {"predictions": 15}, "test-key",
                          continuation=continuation, completed_commands=[{"name": "run_detection"}])
        messages = post.call_args.kwargs["json"]["messages"]
        self.assertEqual(messages[-1], continuation[-1])
        self.assertIn("do not repeat", messages[0]["content"])
        self.assertNotIn("test-key", json.dumps(messages))

    def test_all_command_types_validate_and_reject_extra_or_unsafe_parameters(self):
        from ships_ports import validate_action

        valid = [
            ("select_area", {"location": "Vancouver"}),
            ("set_analysis", {"start": "2025-07-01", "end": "2025-07-31", "confidence": 0.7}),
            ("run_detection", {}), ("set_display", {"brightness": 1.15, "sharpen": False}),
            ("set_layers", {"labels": True, "facilities": False}),
            ("summarize_results", {"limit": 5}), ("prepare_export", {"format": "geojson"}),
        ]
        for name, args in valid:
            self.assertEqual(validate_action({"function": {"name": name, "arguments": json.dumps(args)}})["name"], name)
        invalid = [
            ("run_detection", {"code": "anything"}),
            ("select_area", {"bounds": [-140, 42, -53, 83]}),
            ("select_area", {"location": "Vancouver", "bounds": [0, 0, 1, 1]}),
            ("set_analysis", {"start": "2025-07-01"}),
            ("set_analysis", {"start": "2025-08-01", "end": "2025-07-01"}),
            ("set_analysis", {"confidence": float("nan")}),
            ("set_analysis", {"cloud_max": True}),
            ("set_display", {"brightness": 3}), ("set_layers", {"imagery": "false"}),
            ("prepare_export", {"format": "exe"}), ("summarize_results", {"limit": True}),
        ]
        for name, args in invalid:
            with self.subTest(name=name, args=args), self.assertRaises(ChatUnavailable):
                validate_action({"function": {"name": name, "arguments": json.dumps(args)}})

    def test_provider_can_return_a_multistep_plan(self):
        calls = [{"function": {"name": name, "arguments": json.dumps(args)}} for name, args in [
            ("select_area", {"location": "Halifax"}),
            ("set_analysis", {"start": "2025-07-01", "end": "2025-07-31"}),
            ("run_detection", {}), ("set_layers", {"labels": True}),
        ]]
        response = Mock(status_code=200)
        response.json.return_value = {"choices": [{"message": {"content": "", "tool_calls": calls}}]}
        with patch("ships_ports.requests.post", return_value=response):
            answer = ask_assistant("Analyse Halifax in July, then show labels", [], {}, "test-key")
        self.assertEqual(len(answer["actions"]), 4)

    def test_invalid_plan_changes_nothing_and_never_calls_detection(self):
        from ships_ports import execute_assistant_commands

        state = {"result": None, "selection": [1, 2, 3, 4]}
        before = copy.deepcopy(state)
        callback = Mock()
        for plan in [
            [{"name": "run_detection"}, {"name": "run_detection"}],
            [{"name": "run_detection"}, {"name": "select_area", "location": "Halifax"}],
            [{"name": "filter_ports", "province": "All", "query": ""},
             {"name": "set_display", "brightness": 99}],
            [{"name": "select_area", "reference_id": "missing"}],
            [{"name": "run_detection"}] * 9,
        ]:
            with self.assertRaises(ChatUnavailable):
                execute_assistant_commands(state, plan, [], callback)
            self.assertEqual(state, before)
        callback.assert_not_called()

    def test_failed_analysis_keeps_previous_result_and_stops_dependent_commands(self):
        from ships_ports import execute_assistant_commands

        old = live_result()
        state = {"result": old, "prepared_exports": {}}
        outcomes = execute_assistant_commands(state, [
            {"name": "run_detection"}, {"name": "prepare_export", "format": "csv"},
        ], [], Mock(side_effect=ValueError("No usable scene")))
        self.assertIs(state["result"], old)
        self.assertEqual(state["prepared_exports"], {})
        self.assertIn("could not finish", outcomes[-1])
        self.assertIn("Remaining commands were not run", outcomes[-1])

    def test_facility_navigation_resolves_only_a_published_reference(self):
        from ships_ports import execute_assistant_commands

        row = {"reference_id": "test-reference", "name": "Test facility", "latitude": 44.63,
               "longitude": -63.56}
        state = {}
        callback = Mock()
        execute_assistant_commands(state, [{"name": "select_area", "reference_id": row["reference_id"]}], [row], callback)
        self.assertAlmostEqual((state["selection"][0] + state["selection"][2]) / 2, -63.56)
        callback.assert_not_called()

    def test_full_plan_updates_widgets_runs_once_and_prepares_exact_export(self):
        from streamlit.testing.v1 import AppTest

        result = live_result()
        result["files"]["image_png"] = result["files"]["png"]
        result["geojson"]["features"] = [
            {"type": "Feature", "geometry": {"type": "Polygon", "coordinates": [[
                [-123.10, 49.29], [-123.099, 49.29], [-123.099, 49.291],
                [-123.10, 49.291], [-123.10, 49.29]]]},
             "properties": {"detection_id": i, "confidence": score,
                            "acquired_utc": result["metadata"]["acquired_utc"]}}
            for i, score in [(1, 0.6), (2, 0.9), (3, 0.8)]
        ]
        result["files"]["geojson"] = json.dumps(result["geojson"]).encode()
        result["metadata"]["threshold"] = 0.7
        actions = [
            {"name": "select_area", "location": "Vancouver"},
            {"name": "set_analysis", "start": "2025-07-01", "end": "2025-07-31", "confidence": 0.7, "cloud_max": 20},
            {"name": "set_display", "brightness": 1.1, "contrast": 1.2, "sharpen": False},
            {"name": "set_layers", "facilities": False, "labels": True, "imagery": True, "predictions": True},
            {"name": "filter_ports", "province": "YT", "query": ""},
            {"name": "run_detection"}, {"name": "summarize_results", "limit": 2},
            {"name": "prepare_export", "format": "geojson"},
        ]
        with (
            patch("streamlit_folium.st_folium", return_value={}),
            patch.dict("os.environ", {"ALLOW_COLAB_AUTH": "1"}),
            patch("ships_ports.load_model", return_value=(None, "cpu")),
            patch("ships_ports.run_live", return_value=result) as live,
        ):
            app = AppTest.from_file(str(PROJECT / "code/app.py")).run(timeout=45)
            app.session_state["pending_chat"] = {"prompt": "Run the whole plan", "response": {
                "text": "Invented provider success 999 ships", "actions": actions, "model": "test/free"}}
            app.run(timeout=45)
            self.assertFalse(app.exception)
            self.assertEqual(live.call_count, 1)
            self.assertEqual(live.call_args.args[4:8], ("2025-07-01", "2025-08-01", 0.7, 20))
            self.assertEqual(live.call_args.args[3], [-123.115, 49.285, -123.08, 49.31])
            self.assertEqual(app.session_state["image_brightness"], 1.1)
            self.assertTrue(app.session_state["layer_labels"])
            self.assertFalse(app.session_state["layer_facilities"])
            self.assertEqual(app.session_state["province"], "YT")
            answer = app.session_state["messages"][-1]["content"]
            self.assertIn("Live analysis completed: 3 predictions", answer)
            self.assertNotIn("999", answer)
            self.assertIn("| 2 | 0.90 |", answer)
            self.assertNotIn("| 1 | 0.60 |", answer)
            self.assertEqual(app.session_state["prepared_exports"]["geojson"]["data"], result["files"]["geojson"])
            self.assertTrue(any(b.label == "Download prepared geojson" for b in app.get("download_button")))
            app.run(timeout=45)
            self.assertFalse(app.exception)
            self.assertEqual(live.call_count, 1)  # consumed commands never repeat on rerun

    def test_summary_or_export_without_analysis_cannot_invent_a_result(self):
        from ships_ports import execute_assistant_commands

        for action in [{"name": "summarize_results", "limit": 5}, {"name": "prepare_export", "format": "csv"}]:
            state = {"result": None}
            outcome = execute_assistant_commands(state, [action], [], Mock())
            self.assertIn("no completed live result", outcome[0])
            self.assertIsNone(state["result"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
