"""Reproduce the delivery evidence and generate the report in Google Colab.

Existing labels and archived predictions are read-only inputs. No pending review
or external integration is silently converted into a passed requirement.
"""

import csv
import hashlib
import io
import json
import math
import platform
import sys
import unittest
from datetime import UTC, datetime
from pathlib import Path

from delivery_documents import generate_report

from project_config import CHECKPOINT_SHA256 as CHECKPOINT_SHA


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def audit_archive(project, stem):
    """Check export agreement, grid geometry, scores and acquisition provenance."""
    from PIL import Image

    root = Path(project) / "results"
    meta = read_json(root / (stem + ".json"))
    collection = read_json(root / (stem + ".geojson"))
    features = collection["features"]
    with (root / (stem + ".csv")).open(encoding="utf-8", newline="") as handle:
        table = list(csv.DictReader(handle))
    assert collection["type"] == "FeatureCollection"
    assert len(features) == len(table) == meta["detection_count"], "Export counts disagree"
    width, height = Image.open(root / (stem + ".png")).size
    assert (width, height) == (meta["raster_width"], meta["raster_height"])
    assert len(meta["raster_transform"]) == 6 and meta["pixel_size_m"] == 10
    datetime.fromisoformat(meta["acquired_utc"])
    assert meta["collection"] == "COPERNICUS/S2_HARMONIZED"
    for feature, row in zip(features, table):
        props = feature["properties"]
        assert props["image_id"] == row["image_id"] == meta["image_id"]
        assert props["acquired_utc"] == row["acquired_utc"] == meta["acquired_utc"]
        score = float(props["confidence"])
        assert math.isfinite(score) and meta["threshold"] <= score <= 1
        assert abs(score - float(row["confidence"])) < 1e-8
        ring = feature["geometry"]["coordinates"][0]
        assert ring[0] == ring[-1] and len(ring) == 5
        assert all(-180 <= x <= 180 and -90 <= y <= 90 for x, y in ring)
        x1, y1, x2, y2 = props["pixel_box_xyxy"]
        assert 0 <= x1 < x2 <= width and 0 <= y1 < y2 <= height
        assert abs(sum(p[0] for p in ring[:-1]) / 4 - float(row["longitude"])) < 1e-8
        assert abs(sum(p[1] for p in ring[:-1]) / 4 - float(row["latitude"])) < 1e-8
    return dict(
        stem=stem,
        predictions=len(features),
        acquired_utc=meta["acquired_utc"],
        threshold=meta["threshold"],
        source_scene=meta["image_id"],
        clear_pixel_fraction=meta.get("clear_pixel_fraction"),
        status="four archived export types agree",
        accuracy_measured=False,
    )


def reproduce_pilot(project, model, device):
    """Rerun the existing pilot without revising labels, model or threshold."""
    import numpy as np
    from PIL import Image

    from canadian_pilot import score_boxes
    from observation import detect_raster

    root = Path(project)
    folder = root / "data/canadian_pilot"
    from project_config import PILOT

    case = PILOT["reproduction_case"]
    scene = read_json(folder / f"{case}_scene.json")
    original = read_json(root / "results" / f"{case}_metrics.json")
    image = folder / f"{case}.png"
    annotation = folder / f"{case}.json"
    before = digest(annotation)
    assert digest(image) == original["image_sha256"]
    assert before == original["labels_sha256"]
    label = read_json(annotation)
    rgb = np.array(Image.open(image).convert("RGB"))
    valid = np.array(Image.open(folder / f"{case}_mask.png").convert("L")) > 0
    boxes, scores = detect_raster(model, device, rgb, valid, original["score_threshold"])
    targets = [shape["points"][0] + shape["points"][1] for shape in label["shapes"]]
    outcome = score_boxes(boxes.tolist(), scores.tolist(), targets, original["iou_threshold"])
    assert digest(annotation) == before
    for key in ["true_positives", "false_positives", "false_negatives"]:
        assert outcome[key] == original[key], f"Pilot reproduction changed: {key}"
    return dict(
        **outcome,
        scene=scene["image_id"],
        reference_boxes=len(targets),
        score_threshold=original["score_threshold"],
        iou_threshold=original["iou_threshold"],
        labels_sha256=before,
        image_sha256=digest(image),
        scope="Reproduction of one exploratory visual-reference scene; independent review pending",
        independent_accuracy=False,
    )


def run_checks(project):
    import importlib

    root = Path(project)
    sys.path.insert(0, str(root / "code"))
    suite = unittest.TestSuite()
    sys.path.insert(0, str(root / "tests"))
    for module in [
        "test_colab_dashboard",
        "test_public_dashboard",
        "test_delivery_assessment",
        "test_shared_workflow",
    ]:
        loaded = importlib.import_module(module)
        loaded = importlib.reload(loaded)
        suite.addTests(unittest.defaultTestLoader.loadTestsFromModule(loaded))
    log = io.StringIO()
    result = unittest.TextTestRunner(stream=log, verbosity=2).run(suite)
    (root / "results/delivery_test_log.txt").write_text(log.getvalue(), encoding="utf-8")
    print(log.getvalue())
    if not result.wasSuccessful():
        raise RuntimeError("Delivery checks failed. Read results/delivery_test_log.txt.")
    return dict(
        run=result.testsRun,
        failures=len(result.failures),
        errors=len(result.errors),
        environment=platform.platform(),
        generated_utc=datetime.now(UTC).isoformat(),
    )


def build_delivery(project):
    import importlib.metadata

    import torch

    from public_backend import EXAMPLES, load_model

    root = Path(project)
    (root / "results").mkdir(parents=True, exist_ok=True)
    before = {p: digest(p) for p in (root / "data/canadian_pilot").glob("*") if p.is_file()}
    checks = run_checks(root)
    model, device = load_model(root)
    checkpoint = root / "results/models/vessel_detector.pt"
    assert digest(checkpoint) == CHECKPOINT_SHA
    saved = torch.load(checkpoint, map_location="cpu", weights_only=True)
    pilot = reproduce_pilot(root, model, device)
    archive = {location: audit_archive(root, stem) for location, stem in EXAMPLES.items()}
    assert all(digest(p) == value for p, value in before.items()), "A frozen review input changed"
    evidence = dict(
        generated_utc=datetime.now(UTC).isoformat(),
        runtime=platform.platform(),
        python=platform.python_version(),
        checks=checks,
        source_benchmark=saved["metrics"],
        checkpoint_sha256=CHECKPOINT_SHA,
        english_bay_reproduction=pilot,
        archive_checks=archive,
        canadian_national_accuracy_measured=False,
        independent_annotation_review="pending",
        class_host_integration="handoff prepared; external host not supplied",
        packages={
            name: importlib.metadata.version(name)
            for name in [
                "torch",
                "torchvision",
                "streamlit",
                "earthengine-api",
                "rasterio",
                "reportlab",
            ]
        },
    )
    (root / "results/delivery_assessment.json").write_text(
        json.dumps(evidence, indent=2) + "\n", encoding="utf-8"
    )
    generate_report(root, evidence)
    return evidence


if __name__ == "__main__":
    project = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[1]
    result = build_delivery(project)
    print(
        "DELIVERY_ASSESSMENT_COMPLETE",
        json.dumps(
            {
                "checks": result["checks"],
                "pilot": result["english_bay_reproduction"],
                "outputs": [
                    "delivery_report.pdf",
                    "delivery_poster.pdf",
                    "annotation_review_packet.pdf",
                ],
            }
        ),
    )
