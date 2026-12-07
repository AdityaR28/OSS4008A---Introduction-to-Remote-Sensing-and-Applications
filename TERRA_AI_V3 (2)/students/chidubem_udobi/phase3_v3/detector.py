"""Ontario ImageServer chips and YOLOv8 inference."""
from functools import lru_cache
from io import BytesIO
from math import ceil
import os
from time import monotonic

from PIL import Image
import requests

from geo import area_km2, iou, project, unproject

SERVICE = ("https://ws.geoservices.lrc.gov.on.ca/arcgis5/rest/services/"
           "AerialImagery/GEO_Imagery_Data_Service_2023to2027/ImageServer")
MODEL_REPO = "keremberke/yolov8s-building-segmentation"
MODEL_REV = "379e92998612ca3f9c5e64cc566c11bd79f6999d"
PIXEL = 0.30  # EPSG:3857 metres, not ground metres or native imagery resolution
CHIP = 512
STRIDE = 448
MAX_TILES = 32


@lru_cache(maxsize=1)
def model():
    from huggingface_hub import hf_hub_download
    from ultralytics import YOLO

    weights = os.getenv("BUILDING_WEIGHTS") or hf_hub_download(
        MODEL_REPO, "best.pt", revision=MODEL_REV
    )
    return YOLO(weights)


@lru_cache(maxsize=1)
def service_extent():
    response = requests.get(SERVICE, params={"f": "json"}, timeout=20)
    response.raise_for_status()
    extent = response.json()["fullExtent"]
    return tuple(extent[k] for k in ("xmin", "ymin", "xmax", "ymax"))


def chip_windows(box, limit):
    x0, y0, x1, y1 = box
    width, height = ceil((x1-x0)/PIXEL), ceil((y1-y0)/PIXEL)
    cols = 1 + ceil(max(0, width-CHIP)/STRIDE)
    rows = 1 + ceil(max(0, height-CHIP)/STRIDE)
    if rows * cols > limit:
        raise ValueError(f"Selection needs {rows*cols:,} tiles. Limit: {limit}. "
                         "Shrink the rectangle or increase the tile budget.")
    for row in range(rows):
        for col in range(cols):
            left, top = min(col*STRIDE, max(0, width-CHIP)), min(row*STRIDE, max(0, height-CHIP))
            w, h = min(CHIP, width), min(CHIP, height)
            dx, dy = (x1-x0)/width, (y1-y0)/height
            yield (x0+left*dx, y1-(top+h)*dy, x0+(left+w)*dx, y1-top*dy), w, h


def fetch_chip(box, width, height):
    # Aspect-ratio adjustment would silently move the returned pixels.
    response = requests.get(f"{SERVICE}/exportImage", params={
        "f": "image", "bbox": ",".join(map(str, box)), "bboxSR": 3857, "imageSR": 3857,
        "size": f"{width},{height}", "format": "png32", "adjustAspectRatio": "false",
    }, timeout=40)
    response.raise_for_status()
    if not response.headers.get("Content-Type", "").lower().startswith("image/"):
        raise ValueError("Ontario ImageServer returned an error instead of imagery.")
    image = Image.open(BytesIO(response.content)).convert("RGBA")
    if image.size != (width, height):
        raise ValueError("The returned imagery dimensions differ from the request.")
    return image


def georeference(pixel_box, box, width, height):
    x0, y0, x1, y1 = box
    l, t, r, b = pixel_box
    l, r = (max(0, min(width, x)) for x in (l, r))
    t, b = (max(0, min(height, y)) for y in (t, b))
    return (x0+l/width*(x1-x0), y1-b/height*(y1-y0),
            x0+r/width*(x1-x0), y1-t/height*(y1-y0))


def suppress(candidates):
    kept = []
    for score, box in sorted(candidates, reverse=True):
        if all(iou(box, previous) < 0.45 for _, previous in kept):
            kept.append((score, box))
    return kept


def detect(aoi, confidence, limit, update=lambda *_: None):
    start = monotonic()
    extent = project(aoi)
    windows = list(chip_windows(extent, limit))
    update(0.04, "Checking Ontario imagery coverage")
    x0, y0, x1, y1 = service_extent()
    if not (x0 <= extent[0] < extent[2] <= x1 and y0 <= extent[1] < extent[3] <= y1):
        raise ValueError("Selection is outside the current Ontario imagery service extent.")
    raw, valid, missing = [], 0, 0
    predictor = None
    for index, (box, width, height) in enumerate(windows, 1):
        update(0.06 + 0.85*(index-1)/len(windows), f"Fetching or analyzing tile {index}/{len(windows)}")
        image = fetch_chip(box, width, height)
        alpha = image.getchannel("A")
        if alpha.getextrema()[0] < 255:
            missing += 1
        if alpha.getbbox() is None:
            continue
        valid += 1
        if predictor is None:
            update(0.12, "Loading pretrained YOLO weights")
            predictor = model()
        # PIL input retains RGB semantics in Ultralytics.
        prediction = predictor.predict(image.convert("RGB"), conf=confidence, imgsz=640, verbose=False)[0]
        for hit in prediction.boxes:
            l, t, r, b = hit.xyxy[0].tolist()
            cx, cy = int((l+r)/2), int((t+b)/2)
            if not (0 <= cx < width and 0 <= cy < height and alpha.getpixel((cx, cy)) == 255):
                continue
            mapped = georeference((l, t, r, b), box, width, height)
            if mapped[0] < mapped[2] and mapped[1] < mapped[3]:
                raw.append((float(hit.conf[0]), mapped))
    if not valid:
        raise ValueError("Ontario imagery returned no valid coverage inside this selection.")
    update(0.96, "Removing overlapping predictions")
    return {
        "source": "Live Ontario / YOLO", "aoi": aoi, "confidence": confidence,
        "area_km2": area_km2(aoi), "tiles": len(windows), "partial_tiles": missing,
        "raw": len(raw), "seconds": round(monotonic()-start, 2),
        "buildings": [{"confidence": score, "box": unproject(box)}
                      for score, box in suppress(raw)],
    }
