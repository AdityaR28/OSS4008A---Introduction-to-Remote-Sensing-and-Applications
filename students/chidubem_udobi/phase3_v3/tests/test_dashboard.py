import json
from time import monotonic, sleep

import numpy as np
import pytest

import app as dashboard
from detector import chip_windows, georeference, suppress
from geo import area_km2, bounds, project
from validation import match, rectangle
from vegetation import summarize


def test_projection_tiling_and_pixel_orientation():
    box = project(dashboard.PILOT)
    assert .05 < area_km2(dashboard.PILOT) < .07
    assert len(list(chip_windows(box, 16))) == 9
    with pytest.raises(ValueError, match="needs 9 tiles"):
        list(chip_windows(box, 8))
    window, width, height = next(chip_windows(box, 16))
    assert georeference((0, 0, width, height), window, width, height) == window
    assert georeference((0, 0, 25, 25), (0, 0, 100, 100), 100, 100) == (0, 75, 25, 100)


def test_duplicate_suppression_and_one_to_one_evaluation():
    actual = (0, 0, 10, 10)
    hits = [(.9, actual), (.8, (1, 1, 9, 9)), (.6, (20, 20, 30, 30))]
    assert suppress(hits) == [hits[0], hits[2]]
    assert match(hits, [actual], .5) == (1, 2, 0)
    assert rectangle({"label":"building", "shape_type":"rectangle", "points":[[5, 8], [1, 2]]}, 10, 10) == (1, 2, 5, 8)


def test_ndvi_marks_uncertain_and_keeps_padding_for_wui():
    # At the equator EPSG:3857 approximates ground metres for this tiny grid.
    square = (-.00018, -.00018, .00018, .00018)
    grid = np.full((14, 14), .15)
    grid[:, 8] = .7
    grid[:8, :4] = -9999
    buildings = [{"box": (0, 0, .00001, .00001)},
                 {"box": (-.00015, .00012, -.00014, .00013)}]
    result = summarize(grid, -70, 70, 10, (-.001, -.001, .001, .001), square, buildings, .45, 25)
    assert result["valid_cells"] == 16
    assert result["vegetated_cells"] == 4
    assert result["proximity"][0]["status"] == "Near vegetation"
    assert result["proximity"][1]["status"] == "Unknown"
    assert result["overlay"].startswith("data:image/png;base64,")


@pytest.mark.parametrize("bad", [[0,0,0,2], [1,2,3,90], [0,0,float("nan"),2], [170,0,-170,1]])
def test_invalid_bounds(bad):
    with pytest.raises(ValueError):
        bounds(bad)


def test_archived_exports_and_assistant():
    with dashboard.app.test_client() as client:
        assert client.get("/health").json == {"status":"ok"}
        for number, count in [(1, 34), (2, 60)]:
            record = client.get(f"/api/cases/{number}").json
            assert len(record["buildings"]) == count
            assert record["area_km2"] is None
            geo = client.get(f"/api/export/archive-{number}/geojson")
            assert geo.mimetype == "application/geo+json"
            items = json.loads(geo.data)["features"]
            assert len(items) == count
            first_ring = items[0]["geometry"]["coordinates"][0]
            assert first_ring[0] == first_ring[-1]
            assert first_ring[0] == record["buildings"][0]["box"][:2]
            csv = client.get(f"/api/export/archive-{number}/csv")
            assert len(csv.data.splitlines()) == count+1
            response = client.post("/api/assistant", json={"question":"How many detections?", "run":f"archive-{number}"})
            assert f"{count} candidates" in response.json["answer"]
        assert client.post("/api/detect", json={"aoi": [0,0,0,0]}).status_code == 400
        assert client.post("/api/vegetation", json={"aoi": dashboard.PILOT, "run": "archive-2"}).status_code == 400


def test_job_exports_associate_wui_with_correct_buildings(monkeypatch):
    def completed(aoi, start, end, threshold, distance, buildings, update):
        update(.5, "Sampling")
        return {"proximity":[{"status":"Near vegetation", "distance_m":10}] * len(buildings)}

    monkeypatch.setattr(dashboard, "analyze", completed)
    with dashboard.app.test_client() as client:
        record = client.get("/api/cases/1").json
        response = client.post("/api/vegetation", json={"aoi":record["aoi"], "run":"archive-1",
            "start":"2025-06-01", "end":"2025-08-01", "threshold":.45, "distance":100})
        assert response.status_code == 202
        key = response.json["job"]
        deadline = monotonic() + 3
        while monotonic() < deadline:
            result = client.get(f"/api/jobs/{key}").json
            if result["state"] == "complete":
                break
            sleep(.01)
        assert result["state"] == "complete"
        right = client.get(f"/api/export/archive-1/csv?vegetation={key}")
        wrong = client.get(f"/api/export/archive-2/csv?vegetation={key}")
        assert b"Near vegetation" in right.data
        assert b"Near vegetation" not in wrong.data


def test_model_plan_requires_opt_in_and_receives_run_summary(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "test-placeholder")

    def fake_generate(question, workspace, history):
        assert question == "Show my archived run"
        assert workspace["candidate_count"] == 60
        assert "buildings" not in workspace["run"]
        assert "Workspace" in history[0]
        return {"answer": "I can open Analytics.", "mode": "model",
                "actions": [{"type": "module", "value": "analytics"}]}

    monkeypatch.setattr(dashboard.assistant_model, "generate", fake_generate)
    with dashboard.app.test_client() as client:
        payload = {"question": "Show my archived run", "run": "archive-2", "history": ["Workspace"]}
        assert client.post("/api/assistant", json=payload).json["mode"] == "local"
        payload["use_model"] = True
        assert client.post("/api/assistant", json=payload).json["actions"] == [
            {"type": "module", "value": "analytics"}
        ]

        def unavailable(*_):
            raise ValueError("Provider response was incomplete")

        monkeypatch.setattr(dashboard.assistant_model, "generate", unavailable)
        response = client.post("/api/assistant", json=payload)
        assert response.json["mode"] == "fallback"
        assert "actions" not in response.json


@pytest.mark.parametrize(("provider_error", "answer"), [
    ("Please authorize access to your Earth Engine account", "no usable Earth Engine credentials"),
    ("403: serviceusage.services.use permission", "cannot use this Earth Engine project"),
    ("Earth Engine API has not been used in project", "Enable the Earth Engine API"),
    ("Project is not registered to use Earth Engine", "needs Earth Engine registration"),
])
def test_earth_engine_error_categories(provider_error, answer):
    from vegetation import earth_engine_error

    assert answer in earth_engine_error(ValueError(provider_error))


def test_experimental_nonoverlapping_windows_partition_area():
    from dataclasses import replace
    from detector import BASELINE, chip_windows, seam_duplicate

    # 257.7 projected metres = 859 pixels, so the last chip should be truncated.
    windows = list(chip_windows((0, 0, 257.7, 150), 32,
                                replace(BASELINE, stride=512, anchor_last=False)))
    first, second = windows
    assert first[0][2] == pytest.approx(second[0][0])
    assert second[1] < 512
    assert seam_duplicate((0,0,10,10),(2,2,8,8))
    assert not seam_duplicate((0,0,10,10),(9,0,19,10))
