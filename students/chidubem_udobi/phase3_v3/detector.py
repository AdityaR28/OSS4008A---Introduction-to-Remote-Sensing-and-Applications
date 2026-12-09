"""Ontario ImageServer chips and YOLOv8 inference."""
from dataclasses import dataclass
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


@dataclass(frozen=True)
class InferenceSettings:
    pixel: float = PIXEL
    stride: int = STRIDE
    image_size: int = 640
    tile_iou: float = .7
    global_iou: float = .45
    anchor_last: bool = True
    seam_filter: bool = False
    outlines: bool = False


BASELINE = InferenceSettings()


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


def chip_windows(box, limit, settings=BASELINE):
    x0, y0, x1, y1 = box
    width, height = ceil((x1-x0)/settings.pixel), ceil((y1-y0)/settings.pixel)
    cols = 1 + ceil(max(0, width-CHIP)/settings.stride)
    rows = 1 + ceil(max(0, height-CHIP)/settings.stride)
    if rows * cols > limit:
        raise ValueError(f"Selection needs {rows*cols:,} tiles. Limit: {limit}. "
                         "Shrink the rectangle or increase the tile budget.")
    for row in range(rows):
        for col in range(cols):
            left, top = col*settings.stride, row*settings.stride
            if settings.anchor_last:
                left, top = min(left, max(0, width-CHIP)), min(top, max(0, height-CHIP))
            w, h = min(CHIP, width-left), min(CHIP, height-top)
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


def seam_duplicate(a, b):
    """Suppress nested fragments only when the centres are close relative to width and height."""
    aw, ah = a[2]-a[0], a[3]-a[1]
    bw, bh = b[2]-b[0], b[3]-b[1]
    overlap = max(0, min(a[2], b[2])-max(a[0], b[0])) * max(0, min(a[3], b[3])-max(a[1], b[1]))
    return (overlap/min(aw*ah, bw*bh) >= .85
            and abs(a[0]+a[2]-b[0]-b[2]) <= .6*max(aw, bw)
            and abs(a[1]+a[3]-b[1]-b[3]) <= .6*max(ah, bh))


def detect(aoi, confidence, limit, update=lambda *_: None, *,
           settings=BASELINE, imagery=fetch_chip):
    start = monotonic()
    extent = project(aoi)
    windows = list(chip_windows(extent, limit, settings))
    update(0.04, "Checking Ontario imagery coverage")
    x0, y0, x1, y1 = service_extent()
    if not (x0 <= extent[0] < extent[2] <= x1 and y0 <= extent[1] < extent[3] <= y1):
        raise ValueError("Selection is outside the current Ontario imagery service extent.")
    raw, valid, missing = [], 0, 0
    predictor = None
    for index, (box, width, height) in enumerate(windows, 1):
        update(0.06 + 0.85*(index-1)/len(windows), f"Fetching or analyzing tile {index}/{len(windows)}")
        image = imagery(box, width, height)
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
        prediction = predictor.predict(
            image.convert("RGB"), conf=confidence, imgsz=settings.image_size,
            iou=settings.tile_iou, retina_masks=settings.outlines, verbose=False,
        )[0]
        for hit_index, hit in enumerate(prediction.boxes):
            l, t, r, b = hit.xyxy[0].tolist()
            cx, cy = int((l+r)/2), int((t+b)/2)
            if not (0 <= cx < width and 0 <= cy < height and alpha.getpixel((cx, cy)) == 255):
                continue
            mapped = georeference((l, t, r, b), box, width, height)
            if mapped[0] < mapped[2] and mapped[1] < mapped[3]:
                outline = mask_outline(prediction, hit_index, box, width, height) if settings.outlines else None
                clipped = (l <= 1 and box[0] > extent[0] or r >= width-1 and box[2] < extent[2]
                           or t <= 1 and box[3] < extent[3] or b >= height-1 and box[1] > extent[1])
                raw.append((float(hit.conf[0]), mapped, outline, clipped, index))
    if not valid:
        raise ValueError("Ontario imagery returned no valid coverage inside this selection.")
    update(0.96, "Removing overlapping predictions")
    kept = []
    for candidate in sorted(raw, key=lambda item: (item[0], item[1]), reverse=True):
        _, box, _, clipped, tile = candidate
        if any(iou(box, other[1]) >= settings.global_iou
               or (settings.seam_filter and tile != other[4] and (clipped or other[3])
                   and seam_duplicate(box, other[1])) for other in kept):
            continue
        kept.append(candidate)
    return {
        "source": "Live Ontario / YOLO", "aoi": aoi, "confidence": confidence,
        "area_km2": area_km2(aoi), "tiles": len(windows), "partial_tiles": missing,
        "raw": len(raw), "seconds": round(monotonic()-start, 2),
        "buildings": [
            {"confidence": score, "box": unproject(box), **({"outline": shape} if shape else {})}
            for score, box, shape, _, _ in kept
        ],
    }


def mask_outline(prediction, index, tile, width, height):
    """Polygonize a native-resolution mask on the same affine grid as the box."""
    if prediction.masks is None:
        return None
    from rasterio.features import shapes
    from rasterio.transform import from_bounds
    from pyproj import Transformer

    mask = prediction.masks.data[index].cpu().numpy().astype("uint8")
    if mask.shape != (height, width):
        return None
    transform = from_bounds(*tile, width, height)
    to_wgs84 = Transformer.from_crs(3857, 4326, always_xy=True)
    polygons = [
        [[to_wgs84.transform(x, y) for x, y in ring] for ring in geom["coordinates"]]
        for geom, value in shapes(mask, mask=mask.astype(bool), transform=transform) if value == 1
    ]
    if polygons:
        return {"type": "MultiPolygon", "coordinates": polygons}
    return None
