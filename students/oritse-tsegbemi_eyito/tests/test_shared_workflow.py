"""Cross-entry regression tests for shared configuration and processing."""

import copy
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from ships_ports import (
    CONFIG,
    PRESETS,
    DetectionRequest,
    drawing_bounds,
    load_config,
    run_detection,
    run_live,
    validate_bounds,
    validate_selection,
)

PROJECT = Path(__file__).resolve().parents[1]


class SharedWorkflowChecks(unittest.TestCase):
    def test_area_validation_agrees_across_entry_points(self):
        for bounds in PRESETS.values():
            self.assertEqual(validate_bounds(bounds), validate_selection(bounds))
            DetectionRequest(tuple(bounds), "2025-06-01", "2025-09-01").validate()
        for bounds in [None, [], [1, 2, 3], [-140, 42, -53, 83], [float("nan"), 42, -53, 83]]:
            for validator in [validate_bounds, validate_selection]:
                with self.subTest(bounds=bounds, validator=validator):
                    with self.assertRaises(ValueError):
                        validator(bounds)

    def test_bad_request_fails_before_credentials_or_network(self):
        with patch("ships_ports.initialize_imagery") as initialize:
            for confidence in [float("nan"), float("inf"), -0.1, 1.1]:
                with self.assertRaises(ValueError):
                    run_live(
                        PROJECT,
                        None,
                        "cpu",
                        PRESETS["Halifax"],
                        "2025-06-01",
                        "2025-09-01",
                        confidence,
                        30,
                        "unused",
                    )
            initialize.assert_not_called()

    def test_malformed_drawing_has_a_user_readable_error(self):
        for feature in [
            None,
            {},
            {"geometry": None},
            {"geometry": {"type": "Polygon", "coordinates": []}},
        ]:
            with self.subTest(feature=feature), self.assertRaises(ValueError):
                drawing_bounds(feature)

    def test_config_supports_another_location_without_code_changes(self):
        config = copy.deepcopy(CONFIG)
        config["presets"]["Extra harbour"] = PRESETS["Vancouver"]
        config["preset_labels"]["Extra harbour"] = "Extra harbour"
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "config.json"
            path.write_text(json.dumps(config), encoding="utf-8")
            self.assertIn("Extra harbour", load_config(path)["presets"])
            config["pilot"]["bounds"]["../unsafe"] = PRESETS["Vancouver"]
            path.write_text(json.dumps(config), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "safe file names"):
                load_config(path)

    def test_public_backend_does_not_import_training_or_notebook_ui(self):
        check = 'import ships_ports,sys; assert not ({"geemap","ipywidgets","training"} & sys.modules.keys())'
        completed = subprocess.run(
            [sys.executable, "-c", check], cwd=PROJECT / "code", capture_output=True, text=True
        )
        self.assertEqual(completed.returncode, 0, completed.stderr)

    def test_host_and_web_produce_the_same_geometry_and_keep_exports(self):
        import numpy as np
        from rasterio.transform import from_origin

        rgb = np.zeros((128, 128, 3), dtype=np.uint8)
        metadata = {
            "acquired_utc": "2025-07-26T15:20:32Z",
            "image_id": "synthetic",
            "bounds_wgs84": PRESETS["Halifax"],
            "raster_crs": "EPSG:4326",
            "raster_transform": list(from_origin(-63.58, 44.64, 0.0001, 0.0001))[:6],
        }
        observation = (
            rgb,
            np.ones((128, 128), dtype=bool),
            from_origin(-63.58, 44.64, 0.0001, 0.0001),
            "EPSG:4326",
            metadata,
        )
        boxes, scores = np.array([[10.0, 10.0, 20.0, 20.0]]), np.array([0.8])
        with (
            tempfile.TemporaryDirectory() as directory,
            patch(
                "ships_ports.fetch_observation",
                side_effect=lambda *a, **k: (*observation[:4], dict(metadata), np.full_like(rgb, 80)),
            ),
            patch("ships_ports.detect_raster", return_value=(boxes, scores)) as detect,
            patch("ships_ports.initialize_imagery"),
        ):
            request = DetectionRequest(tuple(PRESETS["Halifax"]), "2025-06-01", "2025-09-01")
            host = run_detection(directory, object(), "cpu", request, "synthetic-checksum")
            web = run_live(
                directory,
                object(),
                "cpu",
                request.bounds,
                request.start,
                request.end,
                0.55,
                30,
                "unused",
            )
            self.assertEqual(host["geojson"], web["geojson"])
            self.assertEqual(web["metadata"]["detection_count"], 1)
            self.assertEqual(set(web["files"]), {"png", "image_png", "csv", "geojson", "json"})
            self.assertEqual(json.loads(web["files"]["json"])["detection_count"], 1)
            self.assertTrue(web["files"]["png"].startswith(b"\x89PNG"))
            import io

            from PIL import Image

            clean = Image.open(io.BytesIO(web["files"]["image_png"])).convert("RGBA")
            # The native clean image has no baked red boxes or score labels.
            self.assertEqual(clean.getpixel((10, 10)), (80, 80, 80, 255))
            self.assertNotEqual(web["files"]["png"], web["files"]["image_png"])
            for call in detect.call_args_list:
                np.testing.assert_array_equal(call.args[2], rgb)


class ImageDisplayChecks(unittest.TestCase):
    def test_source_highlights_retain_detail_before_model_clipping(self):
        import numpy as np

        from ships_ports import display_rgb

        pixels = np.tile(np.linspace(100, 6000, 64), (3, 64, 1)).astype("float32")
        before = pixels.copy()
        valid = np.ones((64, 64), dtype=bool)
        rgb, settings = display_rgb(pixels, valid)
        np.testing.assert_array_equal(pixels, before)
        # These bright values would all be white under a model maximum of 2500.
        self.assertGreater(np.unique(rgb[0, 32:, 0]).size, 20)
        self.assertTrue(settings["inference_unchanged"])
        self.assertEqual(settings["native_pixel_size_m"], 10)

    def test_display_ignores_masked_outliers_and_handles_flat_images(self):
        import numpy as np

        from ships_ports import display_rgb

        pixels = np.full((3, 32, 32), 1000, dtype="float32")
        valid = np.ones((32, 32), dtype=bool)
        valid[0, 0] = False
        pixels[:, 0, 0] = 1e9
        rgb, settings = display_rgb(pixels, valid)
        self.assertTrue(np.isfinite(rgb).all())
        self.assertEqual(settings["stretch_high"], [1000.0] * 3)
        self.assertEqual(rgb[0, 0].tolist(), [0, 0, 0])
        with self.assertRaises(ValueError):
            display_rgb(pixels, np.zeros_like(valid))

    def test_display_adjustments_preserve_geometry_and_transparency(self):
        import io

        import numpy as np
        from PIL import Image

        from ships_ports import map_overlay

        rgba = np.zeros((32, 32, 4), dtype="uint8")
        rgba[4:28, 4:28] = [80, 120, 160, 255]
        image = io.BytesIO()
        Image.fromarray(rgba).save(image, format="PNG")
        result = {
            "files": {"png": b"not the map image", "image_png": image.getvalue()},
            "metadata": {"raster_crs": "EPSG:4326",
                         "raster_transform": [0.001, 0, -63.58, 0, -0.001, 44.64]},
        }
        before = copy.deepcopy(result)
        original, bounds = map_overlay(result, sharpen=False)
        adjusted, adjusted_bounds = map_overlay(result, brightness=1.2, contrast=1.1)
        self.assertEqual(bounds, adjusted_bounds)
        self.assertNotEqual(original, adjusted)
        self.assertEqual(result, before)
        output = np.array(Image.open(io.BytesIO(adjusted)))
        self.assertEqual(output.shape[2], 4)
        self.assertTrue((output[:, :, 3] == 0).any())
        self.assertTrue((output[:, :, 3] == 255).any())
        for value in [float("nan"), 0, 2]:
            with self.assertRaises(ValueError):
                map_overlay(result, brightness=value)


class NotebookDeliveryChecks(unittest.TestCase):
    def test_generated_companion_matches_the_notebook(self):
        notebook = json.loads((PROJECT / "code/project.ipynb").read_text(encoding="utf-8"))
        cells = [
            "".join(c["source"]).rstrip()
            for c in notebook["cells"]
            if c["cell_type"] == "code" and c.get("metadata", {}).get("ships_ports_library")
        ]
        expected = (
            "# Generated from project.ipynb. Edit the notebook's Python sections, then export.\n"
            + "\n\n".join(cells)
            + "\n"
            + notebook["metadata"]["ships_ports_companion_footer"]
        )
        self.assertEqual((PROJECT / "code/ships_ports.py").read_text(encoding="utf-8"), expected)
        self.assertGreater(len(cells), 10)

    def test_main_dashboard_opens_in_a_separate_tab(self):
        from ships_ports import dashboard_link

        link = dashboard_link()
        self.assertEqual(link["target"], "_blank")
        self.assertEqual(link["url"], "https://canada-ships-ports.streamlit.app/")
        notebook = json.loads((PROJECT / "code/project.ipynb").read_text(encoding="utf-8"))
        source = "".join(
            next(c for c in notebook["cells"] if c["id"] == "open-dashboard")["source"]
        )
        self.assertIn('target="_blank"', source)
        self.assertNotIn("IFrame(", source)


class ColabEditingChecks(unittest.TestCase):
    def test_export_uses_current_executed_cells_and_saves_their_edits(self):
        from unittest.mock import Mock

        notebook = json.loads((PROJECT / "code/project.ipynb").read_text(encoding="utf-8"))
        history = [
            "".join(c["source"])
            for c in notebook["cells"]
            if c.get("metadata", {}).get("ships_ports_library")
        ]
        history[0] += "\n# Current Colab edit preserved by export.\n"
        session = Mock()
        session.history_manager.input_hist_raw = history
        exporter = "".join(next(c for c in notebook["cells"] if c["id"] == "export")["source"])
        with (
            tempfile.TemporaryDirectory() as directory,
            patch("IPython.get_ipython", return_value=session),
        ):
            project = Path(directory)
            (project / "code").mkdir()
            (project / "code/project.ipynb").write_text(json.dumps(notebook), encoding="utf-8")
            exec(exporter, {"PROJECT": project, "json": json})
            self.assertIn(
                "Current Colab edit preserved by export.",
                (project / "code/ships_ports.py").read_text(encoding="utf-8"),
            )
            saved = json.loads((project / "code/project.ipynb").read_text(encoding="utf-8"))
            section = next(
                c for c in saved["cells"] if c.get("metadata", {}).get("ships_ports_library")
            )
            self.assertIn("Current Colab edit preserved by export.", "".join(section["source"]))
