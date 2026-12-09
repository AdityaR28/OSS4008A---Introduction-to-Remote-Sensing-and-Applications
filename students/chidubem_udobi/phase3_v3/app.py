"""Python web entry point. Leaflet handles display and geometry input only."""
from collections import OrderedDict
from dataclasses import replace
from concurrent.futures import ThreadPoolExecutor
import csv
from functools import lru_cache, partial
from io import StringIO
from pathlib import Path
import threading
from time import monotonic, sleep
from uuid import uuid4

from flask import Flask, Response, jsonify, render_template, request
import requests

import assistant_model
from detector import BASELINE, detect, MAX_TILES
from geo import area_km2, bounds, ring
from vegetation import analyze

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 400_000
ROOT = Path(__file__).resolve().parent
PILOT = [-75.926374, 45.311929, -75.923456, 45.314185]
JOBS = OrderedDict()
LOCK = threading.Lock()
WORKER = ThreadPoolExecutor(max_workers=1)
SEARCH_LOCK = threading.Lock()
last_search = 0.0
REGIONS = {
    "Alberta": [-120, 49, -110, 60], "British Columbia": [-139.1, 48.2, -114, 60],
    "Manitoba": [-102, 49, -88.8, 60], "New Brunswick": [-69.1, 44.5, -63.7, 48.2],
    "Newfoundland and Labrador": [-67.9, 46.5, -52.5, 60.4],
    "Nova Scotia": [-66.5, 43.2, -59.6, 47.1], "Ontario": [-95.2, 41.6, -74.3, 57.1],
    "Prince Edward Island": [-64.6, 45.9, -61.9, 47.2], "Quebec": [-79.9, 44.9, -57, 62.7],
    "Saskatchewan": [-110.1, 48.9, -101.3, 60.1],
    "Northwest Territories": [-136.6, 59.9, -101.8, 78.9],
    "Nunavut": [-120.8, 51, -61, 83.2], "Yukon": [-141.1, 59.9, -123.7, 69.8],
}


def limited(value, lower, upper):
    number = float(value)
    if not lower <= number <= upper:
        raise ValueError(f"Expected a value between {lower} and {upper}.")
    return number


def start_job(operation, *args):
    """Run at most one remote computation, with bounded result retention."""
    with LOCK:
        for key, entry in list(JOBS.items()):
            if entry["state"] != "running" and monotonic()-entry["created"] > 3600:
                del JOBS[key]
        if any(entry["state"] == "running" for entry in JOBS.values()):
            return jsonify(error="The analysis worker is busy. Try again shortly."), 429
        while len(JOBS) >= 12:
            JOBS.popitem(last=False)
        key = uuid4().hex
        entry = {"state": "running", "progress": 0, "message": "Preparing analysis", "created": monotonic()}
        JOBS[key] = entry

    def update(progress, message):
        with LOCK:
            entry.update(progress=max(entry["progress"], progress), message=message)

    def run():
        try:
            result = operation(*args, update)
            with LOCK:
                entry.update(state="complete", progress=1, result=result)
        except ValueError as exc:
            with LOCK:
                entry.update(state="failed", error=str(exc))
        except Exception:
            app.logger.exception("Remote analysis failed")
            with LOCK:
                entry.update(state="failed", error="Analysis failed. Check the imagery service, model dependencies or Earth Engine credentials, then retry.")

    WORKER.submit(run)
    return jsonify(job=key), 202


@app.get("/")
def index():
    return render_template("index.html", regions=REGIONS, pilot=PILOT, model_enabled=assistant_model.enabled())


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/jobs/<key>")
def job_status(key):
    with LOCK:
        entry = JOBS.get(key)
        if not entry:
            return jsonify(error="This analysis has expired or is unavailable."), 404
        return jsonify({k: v for k, v in entry.items() if k != "created"})


@app.post("/api/detect")
def run_detection():
    try:
        data = request.get_json()
        settings = replace(BASELINE, outlines=data.get("outlines") is True)
        return start_job(partial(detect, settings=settings), bounds(data["aoi"]), limited(data["confidence"], .1, .95),
                         int(limited(data["tiles"], 1, MAX_TILES)))
    except (ValueError, KeyError, TypeError) as exc:
        return jsonify(error=f"Check the detection inputs. {exc}"), 400


@app.post("/api/vegetation")
def run_vegetation():
    try:
        data = request.get_json()
        selection = bounds(data["aoi"])
        buildings = []
        if data.get("run"):
            run = saved_run(data["run"])
            if not run or list(run["aoi"]) != list(selection):
                raise ValueError("Building and NDVI selections must match.")
            buildings = run["buildings"]
        def vegetation_job(aoi, start, end, threshold, distance, candidates, update):
            result = analyze(aoi, start, end, threshold, distance, candidates, update)
            return {**result, "building_run": data.get("run")}

        return start_job(vegetation_job, selection, data["start"], data["end"],
                         limited(data["threshold"], 0, 1), limited(data["distance"], 25, 500), buildings)
    except (ValueError, KeyError, TypeError) as exc:
        return jsonify(error=f"Check the NDVI inputs. {exc}"), 400


@lru_cache(maxsize=2)
def historic(number):
    source = ROOT.parent / "results" / f"Phase3_Test{number}_Detections.csv"
    with source.open(newline="") as handle:
        buildings = [{"confidence": float(row["confidence"]),
                      "box": bounds(row[k] for k in ("west", "south", "east", "north"))}
                     for row in csv.DictReader(handle)]
    # The original exports contain prediction coordinates, not the drawn extent.
    aoi = [func(row["box"][index] for row in buildings)+pad for index, func, pad in
           [(0, min, -.00025), (1, min, -.00025), (2, max, .00025), (3, max, .00025)]]
    return {"source": f"Archived Ottawa/Kanata · Test {number}", "aoi": aoi, "buildings": buildings,
            "area_km2": None, "tiles": [9, 12][number-1], "seconds": [62.8, 15.1][number-1],
            "confidence": .45, "archived": True}


def saved_run(key):
    if key in ("archive-1", "archive-2"):
        return historic(int(key[-1]))
    with LOCK:
        record = JOBS.get(key, {})
        result = record.get("result", {})
        if "buildings" in result:
            return result
    return None


@app.get("/api/cases/<int:number>")
def cases(number):
    if number not in (1, 2):
        return jsonify(error="Unknown case study."), 404
    return jsonify(historic(number))


@app.get("/api/run-summary")
def run_summary():
    key = request.args.get("run")
    run = saved_run(key)
    with LOCK:
        veg = JOBS.get(request.args.get("vegetation"), {}).get("result", {})
    if not veg or "valid_cells" not in veg or veg.get("building_run") != key:
        veg = {}
    if run is None and not veg:
        return jsonify(error="No matching analysis is available."), 404
    building = None
    if run is not None:
        building = {field: value for field, value in run.items() if field != "buildings"}
        building["candidate_count"] = len(run["buildings"])
        building["input"] = ("Archived Ontario imagery-derived detection CSV" if run.get("archived")
                             else "Ontario GEO Imagery Data Service 2023–2027")
    vegetation = None
    if veg:
        vegetation = {field: value for field, value in veg.items()
                      if field not in ("overlay", "proximity", "building_run")}
        vegetation["collection"] = "COPERNICUS/S2_SR_HARMONIZED"
        vegetation["thresholded_fraction_of_valid_cells"] = veg["vegetated_cells"] / veg["valid_cells"]
        statuses = [row["status"] for row in veg["proximity"]]
        vegetation["candidate_proximity_counts"] = {
            label: statuses.count(label) for label in ("Near vegetation", "Outside threshold", "Unknown")
        }
    result = jsonify(buildings=building, vegetation=vegetation, aoi_order="west, south, east, north",
                     interpretation="Candidate detections and experimental vegetation proximity")
    result.headers["Content-Disposition"] = 'attachment; filename="analysis-summary.json"'
    return result


@app.get("/api/export/<key>/<kind>")
def export(key, kind):
    run = saved_run(key)
    if run is None or kind not in ("csv", "geojson"):
        return jsonify(error="The requested export is unavailable."), 404
    vegetation_key = request.args.get("vegetation")
    with LOCK:
        veg = JOBS.get(vegetation_key, {}).get("result", {})
    # Associate classification only with the exact run used to compute it.
    classifications = veg.get("proximity", []) if veg.get("building_run") == key else []
    fields = ["id", "confidence", "west", "south", "east", "north", "wui_status", "vegetation_distance_m"]
    rows = []
    for index, item in enumerate(run["buildings"]):
        proximity = classifications[index] if index < len(classifications) else {}
        rows.append(dict(zip(fields, [index+1, item["confidence"], *item["box"],
                                     proximity.get("status"), proximity.get("distance_m")])))
    if kind == "geojson":
        response = jsonify(type="FeatureCollection", features=[
            {"type": "Feature", "geometry": item.get("outline") or {"type": "Polygon", "coordinates": [ring(item["box"])]},
             "properties": {**row, "geometry_source": "mask" if item.get("outline") else "box"}} for item, row in zip(run["buildings"], rows)
        ])
        response.mimetype = "application/geo+json"
    else:
        buffer = StringIO()
        writer = csv.DictWriter(buffer, fields)
        writer.writeheader()
        writer.writerows(rows)
        response = Response(buffer.getvalue(), mimetype="text/csv")
    response.headers["Content-Disposition"] = f'attachment; filename="building-candidates.{kind}"'
    return response


@lru_cache(maxsize=256)
def gazetteer(query):
    global last_search
    # Public Nominatim usage is explicit-submit, cached and serialized at <=1 request/s.
    with SEARCH_LOCK:
        sleep(max(0, 1-(monotonic()-last_search)))
        try:
            response = requests.get("https://nominatim.openstreetmap.org/search", params={
                "q": query, "format": "jsonv2", "limit": 5, "countrycodes": "ca",
            }, headers={"User-Agent": "Carleton-OSS4008A-TerraAI/3.0 (academic map explorer)"},
                timeout=12)
            response.raise_for_status()
        finally:
            last_search = monotonic()
    return [{"name": p["display_name"], "point": [float(p["lat"]), float(p["lon"])]}
            for p in response.json()]


@app.get("/api/search")
def search():
    query = request.args.get("q", "").strip()
    if not 2 <= len(query) <= 120:
        return jsonify(error="Enter a place name or latitude, longitude."), 400
    try:
        return jsonify(gazetteer(query.casefold()))
    except requests.RequestException:
        return jsonify(error="Place search is temporarily unavailable. Try latitude, longitude directly."), 502


@app.post("/api/assistant")
def assistant():
    data = request.get_json()
    if not isinstance(data, dict):
        return jsonify(error="Expected a question and workspace context."), 400
    original = str(data.get("question", ""))[:800]
    question = original.casefold()
    run = saved_run(str(data.get("run", "")))
    with LOCK:
        veg = JOBS.get(str(data.get("vegetation", "")), {}).get("result", {})
    region = str(data.get("region", "Canada"))[:100]
    model_failed = False
    if data.get("use_model") is True and assistant_model.enabled():
        workspace = {
            "region": region, "regions": list(REGIONS), "selection": data.get("aoi"),
            "controls": data.get("controls", {}),
            "run": {key: value for key, value in run.items() if key != "buildings"} if run else None,
            "candidate_count": len(run["buildings"]) if run else None,
            "vegetation": {key: value for key, value in veg.items()
                           if key not in ("overlay", "proximity", "building_run")},
            "proximity_counts": {name: sum(row["status"] == name for row in veg.get("proximity", []))
                                 for name in ("Near vegetation", "Outside threshold", "Unknown")},
            "manual": (ROOT / "docs" / "USER_MANUAL.md").read_text(encoding="utf-8"),
        }
        history = data.get("history", [])
        history = [str(item)[:800] for item in history[-8:]] if isinstance(history, list) else []
        try:
            return jsonify(assistant_model.generate(original, workspace, history))
        except (requests.RequestException, ValueError, KeyError, TypeError):
            model_failed = True
    answer = "Try asking about the current map, candidate count, confidence, vegetation, WUI or data sources."
    if any(word in question for word in ("how do i export", "how do i download", "what should i save", "what should i submit")):
        answer = ("Use Export results for candidate CSV, GeoJSON and the analysis summary JSON. "
                  "Save the summary with the candidate export to preserve the run settings and data sources.")
    elif any(word in question for word in ("why all", "60/60", "what does unknown", "what does zero unknown")):
        answer = ("A candidate is Near vegetation as soon as at least one valid NDVI pixel meets the cutoff within the radius. "
                  "Zero unknown means every candidate received a classification. "
                  "Run a smaller distance with the same NDVI cutoff to see how sensitive the result is.")
    elif any(word in question for word in ("how do i run wui", "how do i calculate wui")):
        answer = ("Load an archived case or run building detection, set dates and NDVI cutoff in Vegetation, "
                  "then open WUI analysis, set the distance and choose Estimate WUI proximity.")
    elif any(word in question for word in ("source", "data", "license", "imagery")):
        answer = ("Detection imagery comes from Ontario GEO Imagery 2023–2027. The pretrained "
                  "keremberke YOLOv8s checkpoint proposes building boxes. NDVI uses Sentinel-2 L2A "
                  "in Google Earth Engine. Basemaps and geocoding have separate attribution.")
    elif any(word in question for word in ("accuracy", "residential", "risk", "validat", "reliable")):
        answer = ("Building use is unverified and Canadian ground-truth accuracy is unavailable. "
                  "The WUI layer is an experimental centroid-to-NDVI proximity screen. "
                  "Wildfire risk requires additional evidence such as fuels, weather and terrain.")
    elif any(word in question for word in ("wui", "near", "proximity")):
        if veg.get("proximity"):
            statuses = [item["status"] for item in veg["proximity"]]
            answer = (f"{statuses.count('Near vegetation')} of {len(statuses)} building candidates "
                      f"are within {veg['distance']} m of an NDVI cell at or above {veg['threshold']:.2f}. "
                      f"{statuses.count('Unknown')} have insufficient clear coverage. This is an experimental estimate.")
        else:
            answer = "Load building results and run NDVI on the same selection to estimate vegetation proximity."
    elif any(word in question for word in ("ndvi", "vegetation", "green", "cloud")):
        answer = (f"Mean NDVI is {veg['mean_ndvi']:.2f}. {veg['vegetated_cells']} of {veg['valid_cells']} "
                  f"valid cells meet the threshold. Valid coverage is {veg['coverage']:.0%}."
                  if veg else "Use Vegetation to compute a cloud-screened Sentinel-2 median for the selected dates.")
    elif any(word in question for word in ("build", "detect", "confidence", "count", "result", "time")):
        answer = (f"{run['source']} returned {len(run['buildings'])} candidates at confidence "
                  f"{run['confidence']:.2f} over {run['tiles']} tiles in {run['seconds']} seconds."
                  if run else "There are no building results in this workspace. Draw a rectangle in covered Ontario imagery or load an archived Ottawa test.")
    elif any(word in question for word in ("map", "area", "region", "where", "selection")):
        answer = f"The current navigation context is {region}. Navigation covers Canada. Live detection depends on Ontario imagery coverage."
        if data.get("aoi"):
            try:
                answer += f" The current rectangle covers {area_km2(bounds(data['aoi'])):.3f} km²."
            except (TypeError, ValueError):
                pass
    return jsonify(answer=answer, mode="fallback" if model_failed else "local")


if __name__ == "__main__":
    import os
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", "3000")), threaded=True)
