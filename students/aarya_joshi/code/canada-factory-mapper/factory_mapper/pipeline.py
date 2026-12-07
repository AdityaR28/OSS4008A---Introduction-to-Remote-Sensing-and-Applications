"""Fetch public facility records, filter candidates, and build reproducible outputs.

This is a reference-data preparation pipeline. It does not detect factories in
imagery. Only the optional map renderer needs a third-party package (folium).
"""

import argparse
from collections import Counter
import csv
from datetime import datetime, timezone
import hashlib
import html
import json
import math
from pathlib import Path
import ssl
import subprocess
import time
from urllib.error import URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
FIELDS = [
    "OBJECTID_1", "ReportYear", "NpriID", "CompanyName", "FacilityName",
    "City", "ProvinceCode", "Latitude", "Longitude", "NAICS__Code_SCIAN",
    "SectorDescriptionEn",
]


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def write_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def get_json(url, params=None):
    """Retry transient requests; reject HTML landing pages and ArcGIS errors."""
    address = url + ("?" + urlencode(params) if params else "")
    for attempt in range(3):
        try:
            request = Request(address, headers={"User-Agent": "OSS4008A-FactoryMapper/0.1"})
            try:
                with urlopen(request, timeout=45) as response:
                    result = json.load(response)
            except URLError as exc:
                if not isinstance(exc.reason, ssl.SSLCertVerificationError):
                    raise
                # On managed Macs, system curl can use trusted certificates that
                # the bundled Python lacks. TLS verification remains enabled.
                response = subprocess.run(
                    ["curl", "--fail", "--silent", "--show-error", "--max-time", "45", address],
                    check=True, capture_output=True, text=True,
                )
                result = json.loads(response.stdout)
            if "error" in result:
                raise ValueError(f"ArcGIS error: {result['error']}")
            return result
        except (OSError, ValueError) as exc:
            if attempt == 2:
                raise RuntimeError(f"Cannot fetch {address}: {exc}") from exc
            time.sleep(attempt + 1)


def download_snapshot(config, path):
    """Fetch the full facility layer using explicit IDs, avoiding server row caps."""
    layer = config["npri_layer"]
    metadata = get_json(layer, {"f": "json"})
    available = {field["name"] for field in metadata.get("fields", [])}
    if not set(FIELDS).issubset(available):
        raise ValueError(f"Source schema changed; missing {set(FIELDS) - available}")
    year = int(config["report_year"])
    # Filter locally: this service returned no IDs for a valid numeric NAICS
    # predicate during preparation. Keeping the full layer also makes exclusions auditable.
    where = "1=1"
    ids = sorted(get_json(layer + "/query", {
        "f": "json", "where": where, "returnIdsOnly": "true"
    }).get("objectIds") or [])
    if not ids:
        raise ValueError(f"No manufacturing records for {year}; inspect the source year.")
    features = []
    for start in range(0, len(ids), 300):
        page = get_json(layer + "/query", {
            "f": "json", "objectIds": ",".join(map(str, ids[start:start + 300])),
            "outFields": ",".join(FIELDS), "returnGeometry": "false",
        })
        if page.get("exceededTransferLimit"):
            raise ValueError("Server truncated an ID batch; reduce the batch size.")
        features.extend(page.get("features", []))
    returned_ids = [f["attributes"]["OBJECTID_1"] for f in features]
    if len(returned_ids) != len(set(returned_ids)) or set(returned_ids) != set(ids):
        raise ValueError("Incomplete or duplicate source records; snapshot was not saved.")
    snapshot = {
        "source_url": layer, "source_layer_name": metadata["name"],
        "query": where, "retrieved_at_utc": datetime.now(timezone.utc).isoformat(),
        "licence": "Open Government Licence - Canada",
        "licence_url": "https://open.canada.ca/en/open-government-licence-canada",
        "record_count": len(features), "features": features,
    }
    write_json(path, snapshot)
    return snapshot


def clean_records(snapshot, config):
    """Keep unique manufacturing candidates with finite, plausible coordinates."""
    records, seen = [], set()
    audit = Counter()
    for feature in snapshot["features"]:
        a = feature["attributes"]
        audit["source_records"] += 1
        try:
            code = str(int(a["NAICS__Code_SCIAN"]))
            year = int(a["ReportYear"])
            lat, lon = float(a["Latitude"]), float(a["Longitude"])
            identity = str(int(a["NpriID"]))
        except (KeyError, TypeError, ValueError, OverflowError):
            audit["invalid_fields"] += 1
            continue
        if year != int(config["report_year"]):
            audit["wrong_year"] += 1
            continue
        sector = a.get("SectorDescriptionEn") or ""
        if any(code.startswith(p) for p in config["exclude_naics_prefixes"]) or sector == "Petroleum and Coal Product Refining and Mfg.":
            audit["excluded_petroleum_coal"] += 1
            continue
        if sector not in config["manufacturing_sectors"]:
            audit["non_manufacturing_sector"] += 1
            continue
        # The 2024 service contains implausible NAICS values, including five-digit
        # values for manufacturing sites. Never invent corrected codes. Select
        # candidates by the source sector, and preserve the original field for review.
        valid_manufacturing_code = len(code) == 6 and code[:2] in {"31", "32", "33"}
        if not (math.isfinite(lat) and math.isfinite(lon) and 41 <= lat <= 84 and -142 <= lon <= -52):
            audit["invalid_coordinates"] += 1
            continue
        if identity in seen:
            audit["duplicate_facility"] += 1
            continue
        seen.add(identity)
        records.append({
            "facility_id": identity, "company": a.get("CompanyName") or "",
            "facility": a.get("FacilityName") or a.get("CompanyName") or identity,
            "city": a.get("City") or "", "province": a.get("ProvinceCode") or "",
            "latitude": lat, "longitude": lon,
            "naics": code if valid_manufacturing_code else "unverified",
            "source_naics_raw": code, "classification_basis": "NPRI sector label",
            "sector": sector, "report_year": year,
            "label_status": "candidate_requires_image_review",
            "source": "ECCC NPRI", "source_url": snapshot["source_url"],
        })
        if not valid_manufacturing_code:
            audit["retained_with_unverified_naics"] += 1
    records.sort(key=lambda r: int(r["facility_id"]))
    audit["retained_candidates"] = len(records)
    return records, dict(audit)


def spatial_split(lat, lon):
    """Assign a quarter-degree geographic block, never a random image, to a split."""
    block = f"{math.floor(lat * 4)}_{math.floor(lon * 4)}"
    bucket = int(hashlib.sha256(block.encode()).hexdigest()[:8], 16) % 10
    return block, "train" if bucket < 7 else "validation" if bucket < 9 else "test"


def select_pilot(records, config):
    """Round-robin across sectors for a small, deterministic regional pilot."""
    west, south, east, north = config["pilot_bbox"]
    groups = {}
    for record in records:
        if west <= record["longitude"] <= east and south <= record["latitude"] <= north:
            groups.setdefault(record["sector"], []).append(record)
    pilot = []
    while groups and len(pilot) < config["pilot_limit"]:
        for sector in sorted(list(groups)):
            pilot.append(groups[sector].pop(0))
            if not groups[sector]:
                del groups[sector]
            if len(pilot) == config["pilot_limit"]:
                break
    return pilot


def tile_requests(pilot, config):
    requests = []
    for record in pilot:
        lat, lon = record["latitude"], record["longitude"]
        # Approximate planning box. Actual export geometry is created in Earth Engine.
        dy = config["tile_radius_m"] / 111320
        dx = dy / math.cos(math.radians(lat))
        block, split = spatial_split(lat, lon)
        requests.append({
            "tile_id": "npri_" + record["facility_id"],
            "facility_id": record["facility_id"], "center": [lon, lat],
            "bbox_wgs84": [lon - dx, lat - dy, lon + dx, lat + dy],
            "radius_m": config["tile_radius_m"], "spatial_block": block,
            "proposed_split": split, "imagery_status": "not_downloaded",
            "annotation_status": "not_annotated", **config["imagery"],
        })
    return requests


def write_csv(path, records):
    if not records:
        raise ValueError("No records to export.")
    with Path(path).open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(records[0]))
        writer.writeheader()
        writer.writerows(records)


def build_map(records, pilot, config, output):
    import folium
    from folium.plugins import MarkerCluster

    m = folium.Map(location=[56, -96], zoom_start=4, tiles="OpenStreetMap", control_scale=True)
    all_sites = folium.FeatureGroup(name="NPRI manufacturing candidates", show=True)
    cluster = MarkerCluster().add_to(all_sites)
    for r in records:
        popup = (
            f"<b>{html.escape(r['company'])}</b><br>{html.escape(r['facility'])}<br>"
            f"{html.escape(r['city'])}, {html.escape(r['province'])}<br>"
            f"{html.escape(r['sector'])}<br>NAICS: {r['naics']}<br>"
            f"NPRI ID {r['facility_id']} | reporting year {r['report_year']}<br>"
            "<b>Reference candidate. Not an AI detection.</b>"
        )
        folium.Marker([r["latitude"], r["longitude"]], popup=folium.Popup(popup, max_width=340),
                      tooltip=r["company"]).add_to(cluster)
    all_sites.add_to(m)
    pilot_layer = folium.FeatureGroup(name=f"Pilot: {config['pilot_name']}", show=True)
    for r in pilot:
        folium.CircleMarker([r["latitude"], r["longitude"]], radius=8, color="#0e7490",
                            fill=True, fill_opacity=0.8,
                            tooltip=f"Pilot NPRI {r['facility_id']}: {r['company']}").add_to(pilot_layer)
    west, south, east, north = config["pilot_bbox"]
    folium.Rectangle([[south, west], [north, east]], color="#0e7490", weight=2,
                     fill=False, tooltip="Pilot study area").add_to(pilot_layer)
    pilot_layer.add_to(m)
    folium.LayerControl(collapsed=False).add_to(m)
    title = f"""<div style="position:fixed;top:12px;left:55px;z-index:999;
        background:white;padding:14px 18px;border-radius:8px;box-shadow:0 2px 10px #999;
        font-family:Arial;max-width:440px">
        <b style="font-size:20px">Canada Factory Mapper</b><br>
        {len(records):,} manufacturing candidates &middot; {len(pilot)} pilot sites<br>
        <span style="color:#555">Progress 1 | Aarya Joshi | October 19, 2026</span><br>
        <small>Source: ECCC NPRI ({config['report_year']}). Reference locations, not AI detections.<br>
        Reproduced under the Open Government Licence - Canada.<br>
        Not a complete inventory of Canadian factories. Map assets need internet.</small></div>"""
    m.get_root().html.add_child(folium.Element(title))
    m.save(str(output))
    return m


def run(config_path=ROOT / "config.json", refresh=False, make_map=True, output_dir=None):
    config = read_json(config_path)
    raw = ROOT / "data/raw/npri_manufacturing_2024.json"
    if refresh or not raw.exists():
        snapshot = download_snapshot(config, raw)
    else:
        snapshot = read_json(raw)
    records, audit = clean_records(snapshot, config)
    if not records:
        raise ValueError("No manufacturing candidates remain after validation.")
    pilot = select_pilot(records, config)
    if not pilot:
        raise ValueError("No candidates in the configured pilot area.")
    output = Path(output_dir) if output_dir else ROOT / "results"
    output.mkdir(parents=True, exist_ok=True)
    write_csv(output / "manufacturing_candidates.csv", records)
    write_csv(output / "pilot_candidates.csv", pilot)
    write_json(output / "manufacturing_candidates.geojson", {
        "type": "FeatureCollection", "features": [
            {"type": "Feature", "geometry": {"type": "Point", "coordinates": [r["longitude"], r["latitude"]]},
             "properties": r} for r in records
        ],
    })
    write_json(output / "tile_requests.json", tile_requests(pilot, config))
    summary = {
        "project": config["project"], "report_year": config["report_year"],
        "candidate_count": len(records), "pilot_count": len(pilot),
        "by_province": dict(sorted(Counter(r["province"] for r in records).items())),
        "by_sector": dict(sorted(Counter(r["sector"] for r in records).items())),
        "audit": audit, "source_retrieved_at_utc": snapshot["retrieved_at_utc"],
        "source_url": snapshot["source_url"],
        "snapshot_sha256": hashlib.sha256(raw.read_bytes()).hexdigest(),
        "config_sha256": hashlib.sha256(Path(config_path).read_bytes()).hexdigest(),
        "satellite_images_downloaded": 0, "human_annotations": 0,
        "model_trained": False, "accuracy": None,
        "status": "reference_data_backend_working; imagery_and_training_pending",
    }
    write_json(output / "summary.json", summary)
    if make_map:
        build_map(records, pilot, config, output / "factory_candidates_map.html")
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--refresh", action="store_true", help="Re-download official source records")
    parser.add_argument("--no-map", action="store_true", help="Run with Python standard library only")
    parser.add_argument("--config", type=Path, default=ROOT / "config.json")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    print(json.dumps(run(args.config, args.refresh, not args.no_map, args.output), indent=2))


if __name__ == "__main__":
    main()
