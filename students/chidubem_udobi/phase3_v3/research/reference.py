"""Compare predicted boxes with an independent OSM building-way proxy."""
import argparse
import csv
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import xml.etree.ElementTree as ET

import requests

from batch import SITES, write_json
from geo import iou, project

URL = "https://api.openstreetmap.org/api/0.6/map"


def fetch_reference(bounds):
    response = requests.get(URL, params={"bbox": ",".join(map(str, bounds))},
                            headers={"User-Agent":"OSS4008A TERRA AI academic building reference"}, timeout=25)
    response.raise_for_status()
    root = ET.fromstring(response.content)
    nodes = {n.attrib["id"]: (float(n.attrib["lon"]), float(n.attrib["lat"])) for n in root.findall("node")}
    references = []
    for way in root.findall("way"):
        tags = {t.attrib["k"]: t.attrib["v"] for t in way.findall("tag")}
        if tags.get("building", "no") in ("no","construction","proposed","roof") or "building:part" in tags:
            continue
        refs = [n.attrib["ref"] for n in way.findall("nd")]
        if len(refs)<4 or refs[0]!=refs[-1] or any(key not in nodes for key in refs):
            continue
        x,y = zip(*(nodes[key] for key in refs))
        box = (min(x),min(y),max(x),max(y))
        if not (bounds[0] < box[0] < box[2] < bounds[2] and bounds[1] < box[1] < box[3] < bounds[3]):
            continue
        references.append(dict(id=way.attrib["id"], version=way.attrib["version"], box=box))
    return references, sha256(response.content).hexdigest()


def measure(predictions, references, threshold):
    matches, available = [], set(range(len(references)))
    expected = [project(row["box"]) for row in references]
    for index, (score, box) in enumerate(predictions):
        candidates = [(iou(project(box), expected[j]), j) for j in sorted(available)]
        overlap, j = max(candidates, default=(0, -1))
        if overlap >= threshold:
            available.remove(j)
            matches.append((index, j, overlap))
    tp, fp, fn = len(matches), len(predictions)-len(matches), len(references)-len(matches)
    return dict(tp_proxy=tp, fp_proxy=fp, fn_proxy=fn,
                precision_proxy=tp/(tp+fp) if tp+fp else None,
                recall_proxy=tp/(tp+fn) if tp+fn else None,
                f1_proxy=2*tp/(2*tp+fp+fn) if 2*tp+fp+fn else None,
                mean_matched_iou=sum(m[2] for m in matches)/tp if tp else None), matches


def figure(output, case, refs, variations):
    import matplotlib.pyplot as plt
    from matplotlib.patches import Rectangle

    origin = project(SITES[case])
    fig, axes = plt.subplots(1, len(variations), figsize=(9,4.5), squeeze=False, layout="constrained")
    for ax, (title, predictions, matches) in zip(axes[0], variations):
        matched = {item[0] for item in matches}
        for boxes, source in (([r["box"] for r in refs], "osm"), ([b for _, b in predictions], "yolo")):
            for i, box in enumerate(boxes):
                w,s,e,n = project(box)
                color = "#455c78" if source=="osm" else "#00a589" if i in matched else "#db7645"
                ax.add_patch(Rectangle((w-origin[0],s-origin[1]),e-w,n-s,facecolor="none",
                                       edgecolor=color,linewidth=.8,linestyle=":" if source=="osm" else "-"))
        ax.set(xlim=(0,origin[2]-origin[0]),ylim=(0,origin[3]-origin[1]),aspect="equal",
               title=title,xlabel="EPSG:3857 east offset (m)",ylabel="North offset (m)")
    fig.suptitle(case.replace("-"," ").title()+" · OSM reference agreement at IoU ≥ 0.50")
    fig.supxlabel("Dotted blue: © OpenStreetMap contributors · Green: matched candidate · Orange: unmatched candidate", fontsize=9)
    fig.savefig(output/f"{case}-agreement.pdf")
    plt.close(fig)


def run(detection, directory):
    directory.mkdir(parents=True,exist_ok=False)
    cases, metrics = [], []
    for case, bounds in SITES.items():
        try:
            refs, digest = fetch_reference(bounds)
        except (ValueError, OSError, ET.ParseError) as exc:
            cases.append(dict(site=case,error=str(exc)))
            continue
        cases.append(dict(site=case, source=URL, retrieved=datetime.now(timezone.utc).isoformat(),
                          bbox=bounds, response_sha256=digest, reference_count=len(refs),
                          reference_way_versions=[f"{r['id']}@{r['version']}" for r in refs]))
        variants = []
        for path in sorted(detection.glob(f"{case}--*/buildings.csv")):
            variant = path.parent.name.split("--")[1]
            with path.open() as f:
                predictions = sorted([(float(r["confidence"]), tuple(float(r[n]) for n in ("west","south","east","north")))
                                      for r in csv.DictReader(f)],reverse=True)
            # A matching interior margin avoids treating truncated predictions as errors by design.
            predictions = [(s,b) for s,b in predictions if bounds[0]+1e-8 < b[0] and bounds[1]+1e-8 < b[1]
                           and b[2] < bounds[2]-1e-8 and b[3] < bounds[3]-1e-8]
            if not refs:
                continue
            for threshold in (.5,.75):
                result, matches = measure(predictions,refs,threshold)
                metrics.append(dict(site=case,variant=variant,iou_threshold=threshold,reference_count=len(refs),
                                    prediction_count=len(predictions),**result))
                if threshold == .5 and variant in ("baseline","candidate"):
                    variants.append((variant,predictions,matches))
        if variants:
            figure(directory,case,refs,variants)
        print(case,len(refs),"mapped reference ways",flush=True)
    write_json(directory/"reference_manifest.json",cases)
    write_json(directory/"agreement.json",metrics)


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("detections",type=Path)
    parser.add_argument("output",type=Path)
    args=parser.parse_args()
    run(args.detections,args.output)
