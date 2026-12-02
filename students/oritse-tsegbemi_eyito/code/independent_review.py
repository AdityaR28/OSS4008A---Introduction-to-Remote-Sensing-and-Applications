"""Create blank review copies and score them only after a named visual review.

The original pilot labels and predictions are never modified. A new file is not
ground truth merely because it exists. A reviewed scene remains a limited case.
"""

import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path

from project_config import PILOT

CASES = tuple(name.removesuffix("_pilot") for name in PILOT["bounds"])


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def prepare_reviews(project):
    from PIL import Image

    root = Path(project)
    destination = root / "data/independent_review"
    destination.mkdir(parents=True, exist_ok=True)
    for case in CASES:
        source = root / "data/canadian_pilot" / (case + "_pilot.png")
        scene = json.loads(source.with_name(case + "_pilot_scene.json").read_text())
        identity = sha(source)
        if identity != scene["image_sha256"]:
            raise ValueError("Frozen source image changed: " + case)
        image = destination / (case + "_independent.png")
        label = image.with_suffix(".json")
        if image.exists() and sha(image) != identity:
            raise ValueError("Review image differs from its frozen source: " + case)
        if not image.exists():
            image.write_bytes(source.read_bytes())
        if label.exists():
            stored = json.loads(label.read_text())
            if stored.get("image_sha256") != identity:
                raise ValueError("Review labels belong to another image: " + case)
            continue  # Preserve every draft or saved review on notebook reruns.
        width, height = Image.open(source).size
        content = dict(
            version="5.6.0",
            imagePath=image.name,
            imageData=None,
            imageWidth=width,
            imageHeight=height,
            shapes=[],
            flags={"review_required": True},
            annotation_status="UNANNOTATED",
            review_stage="independent",
            image_sha256=identity,
            source_case=case,
            source_scene=scene["image_id"],
            reviewed_before_predictions=False,
            protocol="Start from the clean image, mark only resolvable hulls, record uncertainties, and do not inspect predictions before saving.",
        )
        label.write_text(json.dumps(content, indent=2) + "\n", encoding="utf-8")
    return destination


def open_review(project):
    from review_annotations import annotation_review

    prepare_reviews(project)
    return annotation_review(project, folders=["independent_review"], include_pilot=False)


def score_review(project, case):
    """Run only after review; reject empty templates, stale grids and prior peeks."""
    import numpy as np
    from PIL import Image

    from canadian_pilot import score_boxes
    from canadian_validation import checked_annotation
    from observation import detect_raster
    from public_backend import CHECKPOINT_SHA256, load_model

    if case not in CASES:
        raise ValueError("Choose a configured review case: " + ", ".join(CASES))
    root = Path(project)
    label_path = root / "data/independent_review" / (case + "_independent.json")
    label = json.loads(label_path.read_text())
    if not checked_annotation(label) or label.get("reviewed_before_predictions") is not True:
        raise ValueError("A named reviewer must save checked, blind labels before scoring.")
    image = label_path.with_suffix(".png")
    if sha(image) != label["image_sha256"]:
        raise ValueError("The reviewed image has changed.")
    original = root / "data/canadian_pilot" / (case + "_pilot.png")
    if sha(original) != sha(image):
        raise ValueError("The review grid differs from the frozen source.")
    scene = json.loads(original.with_name(case + "_pilot_scene.json").read_text())
    if Image.open(image).size != (label["imageWidth"], label["imageHeight"]):
        raise ValueError("The label dimensions differ from the frozen image.")
    if label.get("source_scene") != scene["image_id"]:
        raise ValueError("The labels identify another source scene.")
    before = sha(label_path)
    model, device = load_model(root)
    rgb = np.array(Image.open(image).convert("RGB"))
    valid = np.array(Image.open(original.with_name(case + "_pilot_mask.png")).convert("L")) > 0
    boxes, scores = detect_raster(model, device, rgb, valid, 0.55)
    targets = [s["points"][0] + s["points"][1] for s in label["shapes"]]
    result = score_boxes(boxes.tolist(), scores.tolist(), targets, 0.50)
    if sha(label_path) != before:
        raise ValueError("Labels changed during inference.")
    result.update(
        case=case,
        scene=scene["image_id"],
        acquired_utc=scene["acquired_utc"],
        reference_boxes=len(targets),
        prediction_boxes=boxes.tolist(),
        prediction_scores=scores.tolist(),
        reviewer=label["reviewer"],
        reviewed_utc=label["reviewed_utc"],
        review_notes=label.get("review_notes", ""),
        labels_sha256=before,
        image_sha256=sha(image),
        checkpoint_sha256=CHECKPOINT_SHA256,
        score_threshold=0.55,
        iou_threshold=0.50,
        run_utc=datetime.now(UTC).isoformat(),
        scope="One named blind visual review; not representative national accuracy",
        canadian_national_accuracy_measured=False,
    )
    destination = root / "results" / (case + "_independent_metrics.json")
    destination.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    return result
