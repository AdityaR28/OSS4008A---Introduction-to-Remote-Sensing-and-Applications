"""Prepare LabelMe pseudo-labels from imagery supplied under verified terms."""
import argparse
import csv
from hashlib import sha256
from pathlib import Path
from shutil import copy2

from detector import model
from batch import write_json

FIELDS = ("image", "annotation", "site", "split", "source", "license", "reviewed", "sha256")


def packet(manifest, output):
    with manifest.open(encoding="utf-8-sig") as stream:
        rows = list(csv.DictReader(stream))
    if not rows:
        raise ValueError("Provide image, site, split, source and license for each local image.")
    splits, digests, items = {}, set(), []
    for row in rows:
        site, split = row["site"].strip(), row["split"].strip()
        if not site or split not in ("train", "val", "test") or splits.setdefault(site, split) != split:
            raise ValueError("Each nonempty geographic site needs one split.")
        if not row["source"].strip() or not row["license"].strip():
            raise ValueError("Document the imagery source and reuse terms.")
        path = (manifest.parent / row["image"]).resolve(strict=True)
        digest = sha256(path.read_bytes()).hexdigest()
        if digest in digests:
            raise ValueError("The same image occurs more than once.")
        digests.add(digest)
        items.append((row, path, digest))
    output.mkdir(parents=True,exist_ok=False)
    reviewed_manifest = []
    predictor = model()
    for index, (row,path,digest) in enumerate(items,1):
        image = output / f"{index:03d}-{path.name}"
        annotation = image.with_suffix(".json")
        if annotation == image:
            raise ValueError("Expected imagery files with an image extension.")
        copy2(path,image)
        # Held-out imagery is initialized empty for independent, prediction-blind review.
        if row["split"] == "test":
            from PIL import Image
            with Image.open(image) as opened:
                width,height=opened.size
            shapes=[]
        else:
            result = predictor.predict(str(image),conf=.25,imgsz=640,verbose=False)[0]
            height,width=result.orig_shape
            shapes = [
                {"label":"building","points":[[l,t],[r,b]],"group_id":None,"shape_type":"rectangle",
                 "description":"Unverified model suggestion","flags":{}}
                for l,t,r,b in (box.xyxy[0].tolist() for box in result.boxes)
            ]
        write_json(annotation,dict(version="5.5.0",flags={},shapes=shapes,imagePath=image.name,
                                   imageData=None,imageHeight=height,imageWidth=width))
        reviewed_manifest.append({**row,"image":image.name,"annotation":annotation.name,
                                  "reviewed":"no","sha256":digest})
    with (output/"review.csv").open("w",newline="") as stream:
        writer=csv.DictWriter(stream,FIELDS,extrasaction="ignore")
        writer.writeheader()
        writer.writerows(reviewed_manifest)


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest",type=Path)
    parser.add_argument("output",type=Path)
    args=parser.parse_args()
    packet(args.manifest,args.output)
