"""Prepare LabelMe building rectangles, fine-tune YOLO, or score held-out boxes."""
import argparse
import csv
import json
from pathlib import Path
import re
from shutil import copy2

from PIL import Image

from detector import model
from geo import iou

SPLITS = ("train", "val", "test")


def rectangle(shape, width, height):
    if shape["label"] != "building" or shape["shape_type"] != "rectangle":
        raise ValueError("Every annotation must be a LabelMe rectangle labeled building.")
    (x0, y0), (x1, y1) = shape["points"]
    left, right = sorted((float(x0), float(x1)))
    top, bottom = sorted((float(y0), float(y1)))
    if not (0 <= left < right <= width and 0 <= top < bottom <= height):
        raise ValueError("Annotation box is outside the image or empty.")
    return left, top, right, bottom


def read_manifest(manifest):
    sites, images = {}, set()
    with manifest.open(newline="", encoding="utf-8-sig") as file:
        rows = list(csv.DictReader(file))
    if not rows:
        raise ValueError("Manifest must contain at least one image with reviewed labels.")
    for row in rows:
        split, site = row["split"], row["site"].strip()
        if split not in SPLITS or not site or sites.setdefault(site, split) != split:
            raise ValueError("Each named geographic site must belong to exactly one split.")
        if not row["source"].strip() or not row["license"].strip():
            raise ValueError("Record imagery provenance and the applicable reuse terms for every chip.")
        image = (manifest.parent / row["image"]).resolve(strict=True)
        annotation = (manifest.parent / row["annotation"]).resolve(strict=True)
        if image in images:
            raise ValueError(f"Repeated image path in manifest: {image}")
        images.add(image)
        if row["reviewed"].strip().lower() != "yes":
            raise ValueError(f"Confirm human review of every annotation, including negatives: {image}")
        labels = json.loads(annotation.read_text(encoding="utf-8"))
        with Image.open(image) as opened:
            width, height = opened.size
        if ((width, height) != (labels["imageWidth"], labels["imageHeight"])
                or image.name != Path(labels["imagePath"]).name):
            raise ValueError(f"LabelMe annotation does not match {image.name}.")
        boxes = [rectangle(shape, width, height) for shape in labels["shapes"]]
        yield image, width, height, boxes, row


def convert(manifest, output):
    records = list(read_manifest(manifest))
    for split in SPLITS:
        if not any(boxes for _, _, _, boxes, row in records if row["split"] == split):
            raise ValueError(f"Split {split} needs at least one manually labeled building.")
    output.mkdir(parents=True, exist_ok=False)
    for index, (image, width, height, boxes, row) in enumerate(records, 1):
        split = row["split"]
        id_ = f"{index:05d}_{re.sub('[^a-zA-Z0-9_-]', '_', image.stem)}"
        image_dir, labels_dir = output / "images" / split, output / "labels" / split
        image_dir.mkdir(parents=True, exist_ok=True)
        labels_dir.mkdir(parents=True, exist_ok=True)
        copy2(image, image_dir / (id_ + image.suffix.lower()))
        labels = [
            f"0 {(l+r)/(2*width):.8f} {(t+b)/(2*height):.8f} {(r-l)/width:.8f} {(b-t)/height:.8f}"
            for l, t, r, b in boxes
        ]
        (labels_dir / (id_ + ".txt")).write_text("\n".join(labels), encoding="utf-8")
    # JSON is valid YAML and safely quotes system paths.
    config = {"path": str(output.resolve()), **{split: f"images/{split}" for split in SPLITS},
              "names": {0: "building"}}
    (output / "dataset.yaml").write_text(json.dumps(config, indent=2), encoding="utf-8")


def match(predictions, truth, overlap):
    used = set()
    tp = 0
    for _, predicted in sorted(predictions, reverse=True):
        score, index = max(((iou(predicted, actual), i) for i, actual in enumerate(truth)
                            if i not in used), default=(0, -1))
        if score >= overlap:
            tp += 1
            used.add(index)
    return tp, len(predictions)-tp, len(truth)-tp


def evaluate(manifest, weights, confidence, overlap):
    from ultralytics import YOLO

    test = [record for record in read_manifest(manifest) if record[-1]["split"] == "test"]
    if not test or not any(boxes for _, _, _, boxes, _ in test):
        raise ValueError("Held-out evaluation requires independently reviewed test buildings.")
    predictor = YOLO(str(weights)) if weights else model()
    tp = fp = fn = 0
    per_image = []
    for image, _, _, truth, row in test:
        prediction = predictor.predict(str(image), imgsz=640, conf=confidence, verbose=False)[0]
        estimates = [(float(box.conf[0]), tuple(box.xyxy[0].tolist())) for box in prediction.boxes]
        matched, false_alarm, missed = match(estimates, truth, overlap)
        tp += matched
        fp += false_alarm
        fn += missed
        per_image.append({"image": image.name, "site": row["site"], "tp": matched,
                          "fp": false_alarm, "fn": missed})
    return {"confidence": confidence, "iou": overlap, "tp": tp, "fp": fp, "fn": fn,
            "precision": tp/(tp+fp) if tp+fp else None, "recall": tp/(tp+fn),
            "f1": 2*tp/(2*tp+fp+fn), "images": per_image}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    prepare = commands.add_parser("prepare")
    prepare.add_argument("manifest", type=Path)
    prepare.add_argument("output", type=Path)
    train = commands.add_parser("train")
    train.add_argument("dataset", type=Path)
    train.add_argument("--epochs", type=int, default=50)
    train.add_argument("--device", default="0")
    train.add_argument("--patience", type=int, default=12)
    score = commands.add_parser("evaluate")
    score.add_argument("manifest", type=Path)
    score.add_argument("--weights", type=Path)
    score.add_argument("--confidence", type=float, default=.45)
    score.add_argument("--iou", type=float, default=.5)
    args = parser.parse_args()
    if args.command == "prepare":
        convert(args.manifest, args.output)
    elif args.command == "train":
        from ultralytics import YOLO

        # Transfer compatible layers from the segmentation checkpoint into a
        # box detector because LabelMe rectangles supply no segmentation masks.
        predictor = YOLO("yolov8s.yaml").load(model().ckpt_path)
        predictor.train(data=str(args.dataset.resolve()), epochs=args.epochs, imgsz=640,
                      seed=42, device=args.device, patience=args.patience, save_period=5,
                      project="runs", name="canadian-buildings")
    else:
        if not (0 < args.confidence <= 1 and 0 < args.iou <= 1):
            parser.error("--confidence and --iou must lie in (0, 1].")
        print(json.dumps(evaluate(args.manifest, args.weights, args.confidence, args.iou), indent=2))
