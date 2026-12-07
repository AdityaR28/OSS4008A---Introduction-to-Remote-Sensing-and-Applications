"""Read-only dashboard data service shared by the CLI server and notebook.

The records are screened NPRI inventory candidates. No method here performs AI
detection. A prepared, hashed snapshot keeps the demo reproducible.
"""

import csv
from io import StringIO
import json
import math
from pathlib import Path
import unicodedata

from .pipeline import ROOT, read_json


class QueryError(ValueError):
    pass


def folded(value):
    return "".join(c for c in unicodedata.normalize("NFKD", str(value))
                   if not unicodedata.combining(c)).casefold()


class FactoryService:
    """Load pipeline artifacts once; supply stable, filtered GeoJSON responses."""

    def __init__(self, root=ROOT):
        self.root = Path(root)
        self.config = read_json(self.root / "config.json")
        self.summary = read_json(self.root / "results/summary.json")
        self.features = read_json(self.root / "results/manufacturing_candidates.geojson")["features"]
        self.tiles = read_json(self.root / "results/tile_requests.json")
        self.pilot_ids = {str(t["facility_id"]) for t in self.tiles}
        self.by_id = {str(f["properties"]["facility_id"]): f for f in self.features}
        if len(self.by_id) != len(self.features) or len(self.features) != self.summary["candidate_count"]:
            raise ValueError("Pipeline artifact counts do not agree; rerun the data pipeline.")
        self.imagery_ready = False
        self.imagery_checked = False
        self.imagery_state = "not_authenticated_in_this_session"

    def status(self, runtime="python"):
        return {
            "api_version": "1", "runtime": runtime, "stage": "Progress 3 pretrained vision integration",
            "data_mode": "prepared_inventory_snapshot", "source_report_year": self.summary["report_year"],
            "source_retrieved_at_utc": self.summary["source_retrieved_at_utc"],
            "candidate_count": len(self.features), "pilot_count": len(self.pilot_ids),
            "dashboard_api_connected": True, "shared_course_ui_connected": False,
            "earth_engine": {"ready": self.imagery_ready, "checked": self.imagery_checked,
                             "state": self.imagery_state, "project_id": "first-project-508720"},
            "assistant": {"ready": (self.root / "models/map_assistant.json").exists(),
                          "kind": "TF-IDF language-intent classifier", "general_purpose_llm": False},
            "model": {"kind": "satellite_factory_detector", "trained": False, "predictions": 0, "accuracy": None},
            "notice": "Inventory candidates awaiting image review. No AI detections.",
        }

    def metadata(self):
        return {"summary": self.summary, "pilot_name": self.config["pilot_name"],
                "pilot_bbox": self.config["pilot_bbox"],
                "provinces": sorted(self.summary["by_province"]),
                "sectors": sorted(self.summary["by_sector"]),
                "attribution": "Contains information licensed under the Open Government Licence - Canada."}

    def assistant_metadata(self):
        from .intent_model import load_model
        return {"model": load_model(self.root),
                "cities": sorted({f["properties"]["city"] for f in self.features if f["properties"]["city"]}),
                "privacy": "Questions are processed in your browser. No external AI provider or API key is used."}

    def query(self, params):
        allowed = {"q", "province", "sector", "pilot", "bbox", "limit", "offset", "format"}
        if set(params) - allowed:
            raise QueryError("Unsupported query parameter: " + ", ".join(sorted(set(params) - allowed)))
        if any(len(v) != 1 for v in params.values()):
            raise QueryError("Each parameter must occur once.")
        get = lambda key, default="": params.get(key, [default])[0]
        search, province, sector = folded(get("q").strip()), get("province"), get("sector")
        if len(search) > 200:
            raise QueryError("Search must be at most 200 characters.")
        if province and province not in self.summary["by_province"]:
            raise QueryError("Unknown province code.")
        if sector and sector not in self.summary["by_sector"]:
            raise QueryError("Unknown sector.")
        if get("pilot") not in {"", "0", "1"}:
            raise QueryError("pilot must be 0 or 1.")
        if get("format", "geojson") not in {"geojson", "csv"}:
            raise QueryError("format must be geojson or csv.")
        try:
            limit, offset = int(get("limit", "5000")), int(get("offset", "0"))
        except ValueError as exc:
            raise QueryError("limit and offset must be integers.") from exc
        if not 1 <= limit <= 5000 or offset < 0:
            raise QueryError("limit must be 1-5000 and offset must be nonnegative.")
        bbox = None
        if get("bbox"):
            try:
                bbox = [float(x) for x in get("bbox").split(",")]
            except ValueError as exc:
                raise QueryError("bbox must contain four numbers.") from exc
            if (len(bbox) != 4 or not all(math.isfinite(x) for x in bbox)
                    or not -180 <= bbox[0] < bbox[2] <= 180 or not -90 <= bbox[1] < bbox[3] <= 90):
                raise QueryError("bbox must be west,south,east,north in valid WGS84 bounds.")
        matches = []
        for feature in self.features:
            p = feature["properties"]
            if province and p["province"] != province:
                continue
            if sector and p["sector"] != sector:
                continue
            if get("pilot") == "1" and str(p["facility_id"]) not in self.pilot_ids:
                continue
            if search and search not in folded(" ".join(str(p[k]) for k in ["facility_id", "company", "facility", "city", "province", "sector"])):
                continue
            lon, lat = feature["geometry"]["coordinates"]
            if bbox and not (bbox[0] <= lon <= bbox[2] and bbox[1] <= lat <= bbox[3]):
                continue
            matches.append(feature)
        return {"type": "FeatureCollection", "features": matches[offset:offset + limit],
                "total": len(matches), "returned": len(matches[offset:offset + limit]),
                "limit": limit, "offset": offset,
                "data_mode": "inventory_candidates", "ai_detections": False}

    def csv_export(self, result):
        out = StringIO(newline="")
        fields = ["facility_id", "company", "facility", "city", "province", "sector",
                  "latitude", "longitude", "report_year", "naics", "source_naics_raw", "label_status"]
        writer = csv.DictWriter(out, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        for f in result["features"]:
            row = {key: f["properties"].get(key, "") for key in fields}
            # Avoid spreadsheet formula execution in exported public source names.
            row = {k: "'" + v if isinstance(v, str) and v.startswith(("=", "+", "-", "@")) else v
                   for k, v in row.items()}
            writer.writerow(row)
        return out.getvalue()

    def public_bundle(self):
        import base64
        demo=self.recorded_vision_case()
        if demo:
            demo={**demo,'assets':{name:base64.b64encode((self.root/'results/vision_demo'/name).read_bytes()).decode('ascii')
                                    for name in ['source.png','annotated.png']}}
        return {"features": self.features, "metadata": self.metadata(),
                "status": self.status("hosted_snapshot_api"), "tiles": self.tiles,
                "assistant": self.assistant_metadata(),'vision_demo':demo}

    def recorded_vision_case(self):
        """Actual saved model output, explicitly marked as replay, never live inference."""
        path=self.root/'results/vision_demo/proposals.geojson'
        if not path.is_file():
            return None
        result=read_json(path)
        return {'job_id':'recorded_pilot_109','state':'complete','recorded':True,
                'runtime_mode':'recorded_replay','bbox':result['bbox'],'result':result,
                'source_url':'./api/vision/demo/source.png','annotated_url':'./api/vision/demo/annotated.png',
                'export_url':'./api/vision/demo/proposals.geojson',
                'notice':'Replay of an actual November 23 Colab/GEE/PyTorch run. No new inference or GEE request occurs.'}
