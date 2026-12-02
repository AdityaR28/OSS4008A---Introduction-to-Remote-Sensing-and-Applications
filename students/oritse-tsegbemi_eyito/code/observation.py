"""Satellite retrieval, tiled inference and georeferenced exports; no notebook UI."""

import csv
import hashlib
import json
import math
import time
from datetime import UTC, datetime
from pathlib import Path

import ee
import numpy as np
import rasterio
import requests
import torch
import torchvision
from PIL import Image, ImageDraw
from pyproj import Transformer

from detector import predict_rgb
from file_utils import write_json
from geometry import validate_bounds, validate_dates

COLLECTION = "COPERNICUS/S2_HARMONIZED"


class _RejectedObservation(ValueError):
    """A scene failed a quality check and another candidate may work."""


def fetch_observation(bounds, start, end, scene_cloud_max=30):
    """Retrieve one native 10 m observation; never use a multi-date composite."""
    bounds = validate_bounds(bounds)
    if not math.isfinite(scene_cloud_max) or not 0 <= scene_cloud_max <= 100:
        raise ValueError("Scene cloud maximum must be between 0 and 100.")
    validate_dates(start, end)
    started = time.perf_counter()
    region = ee.Geometry.Rectangle(bounds, "EPSG:4326", False)
    collection = (
        ee.ImageCollection(COLLECTION)
        .filterBounds(region)
        .filterDate(start, end)
        .filter(ee.Filter.lte("CLOUDY_PIXEL_PERCENTAGE", scene_cloud_max))
        .sort("CLOUDY_PIXEL_PERCENTAGE")
    )
    candidates = collection.limit(12).getInfo()["features"]
    search_seconds = time.perf_counter() - started
    if not candidates:
        raise ValueError("No matching images. Adjust dates or choose another area.")
    skipped = []
    for candidate in candidates:
        try:
            rgb, valid, transform, crs, metadata = _fetch_candidate(
                candidate, region, bounds, scene_cloud_max
            )
        except _RejectedObservation as error:
            skipped.append({"scene": candidate["id"], "reason": str(error)})
            continue
        metadata["skipped_scenes"] = skipped
        metadata["scene_search_seconds"] = search_seconds
        metadata["imagery_total_seconds"] = time.perf_counter() - started
        return rgb, valid, transform, crs, metadata
    reasons = "; ".join(dict.fromkeys(item["reason"] for item in skipped))
    raise ValueError(
        f"No usable scene among {len(skipped)} candidates. {reasons} Adjust dates or area."
    )


def _cloud_probability_image(image_id):
    return ee.ImageCollection("COPERNICUS/S2_CLOUD_PROBABILITY").filter(
        ee.Filter.eq("system:index", image_id.split("/")[-1])
    )


def _fetch_candidate(selected, region, bounds, scene_cloud_max):
    bands = ["B4", "B3", "B2"]
    raw = ee.Image(selected["id"])
    mask = raw.select(bands).mask().reduce(ee.Reducer.min())
    coverage = (
        mask.unmask(0, sameFootprint=False)
        .reduceRegion(ee.Reducer.mean(), region, 60, maxPixels=100000)
        .getInfo()
    )
    if float(next(iter(coverage.values()), None) or 0) < 0.98:
        raise _RejectedObservation("Area coverage below 98%.")

    cloud_collection = _cloud_probability_image(selected["id"])
    if cloud_collection.size().getInfo() == 0:
        raise _RejectedObservation("No matching pixel-cloud assessment.")
    cloud = ee.Image(cloud_collection.first()).select("probability").unmask(100)
    projection = raw.select("B2").projection().getInfo()
    # Download RGB and cloud probability on exactly the same native grid.
    download = raw.select(bands).addBands(cloud).toFloat()
    download_started = time.perf_counter()
    url = download.getDownloadURL(
        {"region": region, "scale": 10, "crs": projection["crs"], "format": "GEO_TIFF"}
    )
    response = requests.get(url, timeout=120)
    response.raise_for_status()
    download_seconds = time.perf_counter() - download_started
    with rasterio.MemoryFile(response.content) as memory:
        with memory.open() as raster:
            pixels = raster.read([1, 2, 3]).astype(np.float32)
            available = np.all(raster.read_masks() > 0, axis=0) & np.any(pixels > 0, axis=0)
            cloud_probability = raster.read(4)
            valid = available & (cloud_probability < 65)
            transform, crs = raster.transform, raster.crs.to_string()
    clear_fraction = float(valid.sum() / max(available.sum(), 1))
    if clear_fraction < 0.8:
        raise _RejectedObservation("Less than 80% of available pixels pass the pixel-cloud screen.")
    if pixels.shape[1] * pixels.shape[2] > 300000:
        raise ValueError("Downloaded raster exceeds the interactive pixel limit.")
    # Approximate the training data's 1st/99th percentile stretch for usable scenes.
    stats = (
        raw.select(bands)
        .reduceRegion(
            ee.Reducer.percentile([1, 99]), raw.geometry(), 120, bestEffort=True, maxPixels=2000000
        )
        .getInfo()
    )
    lows = np.array([stats.get(b + "_p1", np.nan) for b in bands], dtype=np.float32)
    highs = np.array([stats.get(b + "_p99", np.nan) for b in bands], dtype=np.float32)
    if not np.isfinite(lows).all() or not np.isfinite(highs).all() or np.any(highs <= lows):
        raise _RejectedObservation("Cannot determine a valid contrast stretch.")
    rgb = np.clip((pixels - lows[:, None, None]) / (highs - lows)[:, None, None], 0, 1)
    rgb = np.rint(rgb * 255).astype(np.uint8).transpose(1, 2, 0)
    rgb[~valid] = 0
    metadata = {
        "image_id": selected["id"],
        "collection": COLLECTION,
        "acquired_utc": datetime.fromtimestamp(
            selected["properties"]["system:time_start"] / 1000, UTC
        ).isoformat(),
        "scene_cloud_percent": selected["properties"]["CLOUDY_PIXEL_PERCENTAGE"],
        "scene_cloud_max": scene_cloud_max,
        "bounds_wgs84": bounds,
        "pixel_size_m": 10,
        "raster_crs": crs,
        "raster_transform": list(transform)[:6],
        "raster_width": rgb.shape[1],
        "raster_height": rgb.shape[0],
        "available_pixel_fraction": float(available.mean()),
        "clear_pixel_fraction": clear_fraction,
        "selected_scene_download_seconds": download_seconds,
        "cloud_probability_collection": "COPERNICUS/S2_CLOUD_PROBABILITY",
        "cloud_probability_max_exclusive": 65,
        "preprocessing": "Scene-level 1/99 percentiles estimated at 120 m; RGB uint8",
        "stretch_low": lows.tolist(),
        "stretch_high": highs.tolist(),
        "quality_warning": "Pixel-cloud screening is imperfect; bright ships can be masked and land can produce false detections.",
    }
    return rgb, valid, transform, crs, metadata


def window_starts(size, chip=128, stride=96):
    if size <= chip:
        return [0]
    return sorted(set(list(range(0, size - chip + 1, stride)) + [size - chip]))


def detect_raster(model, device, rgb, valid, threshold=0.3):
    """Overlapping native-resolution chips; global NMS removes repeat boxes."""
    boxes, scores = [], []
    height, width = rgb.shape[:2]
    for y in window_starts(height):
        for x in window_starts(width):
            crop = rgb[y : y + 128, x : x + 128]
            chip = np.zeros((128, 128, 3), np.uint8)
            chip[: crop.shape[0], : crop.shape[1]] = crop
            found, confidence = predict_rgb(model, device, chip, threshold)
            for box, score in zip(found, confidence):
                box = box + np.array([x, y, x, y])
                box[[0, 2]] = box[[0, 2]].clip(0, width)
                box[[1, 3]] = box[[1, 3]].clip(0, height)
                cx, cy = int((box[0] + box[2]) / 2), int((box[1] + box[3]) / 2)
                if (
                    box[2] > box[0]
                    and box[3] > box[1]
                    and valid[min(cy, height - 1), min(cx, width - 1)]
                ):
                    boxes.append(box.tolist())
                    scores.append(float(score))
    if not boxes:
        return np.empty((0, 4)), np.empty(0)
    keep = torchvision.ops.nms(torch.tensor(boxes), torch.tensor(scores), 0.3).numpy()
    return np.array(boxes)[keep], np.array(scores)[keep]


def geographic_results(boxes, scores, transform, crs, metadata):
    converter = Transformer.from_crs(crs, "EPSG:4326", always_xy=True)
    features = []
    for index, (box, score) in enumerate(zip(boxes, scores), 1):
        x1, y1, x2, y2 = map(float, box)
        corners = [
            transform * (x1, y1),
            transform * (x2, y1),
            transform * (x2, y2),
            transform * (x1, y2),
        ]
        ring = [list(converter.transform(x, y)) for x, y in corners]
        ring.append(ring[0])
        features.append(
            {
                "type": "Feature",
                "geometry": {"type": "Polygon", "coordinates": [ring]},
                "properties": {
                    "detection_id": index,
                    "class": "ship",
                    "confidence": float(score),
                    "image_id": metadata["image_id"],
                    "acquired_utc": metadata["acquired_utc"],
                    "pixel_box_xyxy": [x1, y1, x2, y2],
                },
            }
        )
    return {"type": "FeatureCollection", "features": features}


def save_detection(project, rgb, boxes, scores, geojson, metadata):
    project = Path(project)
    key = hashlib.sha256(json.dumps(metadata, sort_keys=True).encode()).hexdigest()[:12]
    stem = "ships_" + metadata["acquired_utc"][:10] + "_" + key
    folder = project / "results"
    folder.mkdir(parents=True, exist_ok=True)
    write_json(folder / f"{stem}.geojson", geojson)
    write_json(folder / f"{stem}.json", metadata)
    with (folder / f"{stem}.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(
            [
                "detection_id",
                "class",
                "confidence",
                "longitude",
                "latitude",
                "image_id",
                "acquired_utc",
            ]
        )
        for feature in geojson["features"]:
            ring = feature["geometry"]["coordinates"][0][:-1]
            lon, lat = np.array(ring).mean(axis=0)
            prop = feature["properties"]
            writer.writerow(
                [
                    prop["detection_id"],
                    "ship",
                    prop["confidence"],
                    lon,
                    lat,
                    prop["image_id"],
                    prop["acquired_utc"],
                ]
            )
    preview = Image.fromarray(rgb)
    draw = ImageDraw.Draw(preview)
    for box, score in zip(boxes, scores):
        draw.rectangle(tuple(map(float, box)), outline="#ff3636", width=2)
        draw.text((float(box[0]), max(0.0, float(box[1]) - 11)), f"{score:.2f}", fill="#ff3636")
    preview.save(folder / f"{stem}.png")
    print("Saved CSV, GeoJSON, PNG and metadata:", stem)
    return stem
