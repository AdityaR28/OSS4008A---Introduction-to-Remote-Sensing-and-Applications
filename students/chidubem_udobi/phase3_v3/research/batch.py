"""Download Ontario imagery on demand and run a controlled detector sweep."""
import argparse
import csv
from dataclasses import asdict, replace
from datetime import datetime, timezone
from functools import lru_cache
import json
from pathlib import Path
from statistics import mean, median
from time import monotonic

from detector import BASELINE, MODEL_REPO, MODEL_REV, SERVICE, detect, fetch_chip
from geo import ring

SITES = {
    "kanata-core": (-75.926374, 45.311929, -75.923456, 45.314185),
    "barrhaven": (-75.7443, 45.2721, -75.7415, 45.2743),
    "toronto": (-79.3945, 43.6441, -79.3917, 43.6463),
    "north-gower": (-75.7207, 45.1291, -75.7179, 45.1313),
    "muskoka": (-79.3682, 44.9076, -79.3654, 44.9098),
    "ottawa-industrial": (-75.6138, 45.3976, -75.6109, 45.3998),
}
CANDIDATE = replace(BASELINE, stride=410, anchor_last=False, seam_filter=True, outlines=True)


def runs():
    for site in SITES:
        yield site, "baseline", .45, BASELINE
        yield site, "candidate", .45, CANDIDATE
    for site in ("kanata-core", "toronto"):
        for threshold in (.25, .35, .60):
            yield site, f"confidence-{threshold:.2f}", threshold, BASELINE
    # Compare nominal overlap using the same unanchored tiling implementation.
    for overlap, stride in ((0, 512), (20, 410), (30, 358)):
        yield "kanata-core", f"overlap-{overlap}", .45, replace(BASELINE, stride=stride, anchor_last=False)
    for site in ("kanata-core", "toronto"):
        yield site, "size-960", .45, replace(BASELINE, image_size=960)
    for name, settings in (
        ("tile-nms-050", replace(BASELINE, tile_iou=.50)),
        ("global-nms-030", replace(BASELINE, global_iou=.30)),
        ("resolution-020", replace(BASELINE, pixel=.20)),
        ("resolution-040", replace(BASELINE, pixel=.40)),
        ("seam-filter", replace(BASELINE, seam_filter=True)),
    ):
        yield "kanata-core", name, .45, settings
    for site in ("barrhaven", "toronto"):
        yield site, "resolution-040", .45, replace(BASELINE, pixel=.40)


def write_json(path, data):
    path.write_text(json.dumps(data, indent=2, allow_nan=False)+"\n", encoding="utf-8")


def export(folder, result):
    buildings = result["buildings"]
    fields = ["id", "confidence", "west", "south", "east", "north"]
    with (folder / "buildings.csv").open("w", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(fields)
        writer.writerows([i, item["confidence"], *item["box"]] for i, item in enumerate(buildings, 1))
    features = []
    for i, item in enumerate(buildings, 1):
        features.append({"type": "Feature", "properties": {
            "id": i, "confidence": item["confidence"], "geometry_source": "mask" if item.get("outline") else "box",
        }, "geometry": item.get("outline") or {"type": "Polygon", "coordinates": [ring(item["box"])]}})
    write_json(folder / "buildings.geojson", {"type": "FeatureCollection", "features": features})


def run_batch(output, only=None):
    output.mkdir(parents=True, exist_ok=False)
    # Cache only in process. No aerial imagery is shipped or persisted by this script.
    imagery = lru_cache(maxsize=128)(fetch_chip)
    manifest = []
    for site, variant, confidence, settings in runs():
        id_ = f"{site}--{variant}"
        if only and id_ not in only:
            continue
        folder = output / id_
        folder.mkdir()
        started = monotonic()
        row = dict(id=id_, location=site, bounds=SITES[site], parameters={**asdict(settings), "confidence": confidence},
                   started=datetime.now(timezone.utc).isoformat(), data_source=SERVICE, acquisition_date=None,
                   model=MODEL_REPO, model_revision=MODEL_REV,
                   validation="unverified predictions", output=id_)
        try:
            result = detect(SITES[site], confidence, 32, imagery=imagery, settings=settings)
            scores = [item["confidence"] for item in result["buildings"]]
            export(folder, result)
            row.update(status="complete", candidate_count=len(scores), raw=result["raw"],
                       mean_confidence=mean(scores) if scores else None, median_confidence=median(scores) if scores else None,
                       tiles=result["tiles"], partial_tiles=result["partial_tiles"], area_km2=result["area_km2"],
                       masks=sum(bool(item.get("outline")) for item in result["buildings"]))
        except (ValueError, RuntimeError, OSError) as exc:
            row.update(status="failed", error=str(exc))
        row["runtime_s"] = round(monotonic()-started, 3)
        manifest.append(row)
        write_json(output / "manifest.json", manifest)
        print(id_, row["status"], row.get("candidate_count", row.get("error")), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--only", action="append", help="run only the supplied experiment ID")
    args = parser.parse_args()
    run_batch(args.output, args.only)
