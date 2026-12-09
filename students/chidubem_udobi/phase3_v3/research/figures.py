"""Create manuscript-ready count and OSM agreement figures from completed manifests."""
import argparse
import csv
import json
from pathlib import Path

import matplotlib.pyplot as plt


def make(results):
    rows = json.loads((results/"detection/manifest.json").read_text())
    metrics = json.loads((results/"osm-reference/agreement.json").read_text())
    complete = [row for row in rows if row["status"]=="complete"]
    lookup = {row["id"]:row for row in complete}
    baseline = [row for row in complete if row["id"].endswith("--baseline")]
    fig, axes = plt.subplots(1,2,figsize=(11,4.6),layout="constrained")
    names = [row["location"] for row in baseline]
    x = list(range(len(names)))
    for offset, variant, color in ((-.19,"baseline","#345b82"),(.19,"candidate","#18a085")):
        axes[0].bar([i+offset for i in x],[lookup[f"{site}--{variant}"]["candidate_count"] for site in names],
                    .35,label=variant.title(),color=color)
    axes[0].set_xticks(x,[s.replace("-","\n") for s in names])
    axes[0].set(title="Six-site detection count",ylabel="Candidate boxes",xlabel="Study area")
    axes[0].legend()
    for site,color in (("kanata-core","#345b82"),("toronto","#e07b42")):
        records = [lookup[f"{site}--{suffix}"] for suffix in ("confidence-0.25","confidence-0.35","baseline","confidence-0.60")]
        axes[1].plot([r["parameters"]["confidence"] for r in records],[r["candidate_count"] for r in records],
                     marker="o",label=site.replace("-"," ").title(),color=color)
    axes[1].set(title="Confidence sensitivity",xlabel="Confidence cutoff",ylabel="Candidate boxes")
    axes[1].legend()
    fig.savefig(results/"detection-comparison.pdf")
    plt.close(fig)

    fig,ax = plt.subplots(figsize=(7,5),layout="constrained")
    for site, color in (("kanata-core","#345b82"),("toronto","#e07b42")):
        for suffix, cutoff in (("confidence-0.25",.25),("confidence-0.35",.35),("baseline",.45),("confidence-0.60",.6)):
            row=next((r for r in metrics if r["site"]==site and r["variant"]==suffix and r["iou_threshold"]==.5),None)
            if row and row["precision_proxy"] is not None:
                ax.scatter(row["recall_proxy"],row["precision_proxy"],color=color,label=site if cutoff==.25 else None)
                ax.annotate(f"{cutoff:.2f}",(row["recall_proxy"],row["precision_proxy"]),xytext=(4,3),textcoords="offset points",fontsize=8)
    ax.set(xlabel="OSM proxy recall",ylabel="OSM proxy precision",
           title="Threshold operating points · box IoU ≥ 0.50",
           xlim=(-.02,1.02),ylim=(-.02,1.02))
    ax.axhline(0,color="#aaa",linewidth=.5)
    ax.legend()
    fig.savefig(results/"reference-operating-points.pdf")
    plt.close(fig)

    fields = ["id","location","status","candidate_count","mean_confidence","median_confidence",
              "raw","tiles","partial_tiles","area_km2","masks","runtime_s"]
    with (results/"experiment-index.csv").open("w",newline="") as stream:
        writer=csv.DictWriter(stream,fields,extrasaction="ignore",lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("results",type=Path)
    make(parser.parse_args().results)
