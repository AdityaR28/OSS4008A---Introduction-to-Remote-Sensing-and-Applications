"""Sentinel-2 NDVI and geodesic proximity on a bounded sampling grid."""
from datetime import date
from io import BytesIO
import base64
import math
import os
from functools import lru_cache

import numpy as np
from PIL import Image

from geo import GEO, GEOD, MERC, area_km2, project, unproject

COLLECTION = "COPERNICUS/S2_SR_HARMONIZED"
MAX_CELLS = 400_000
NODATA = -9999


def earth_engine_error(exc):
    """Expose actionable categories without passing raw provider errors to the browser."""
    message = str(exc).lower()
    if any(phrase in message for phrase in ("not registered", "not signed up", "noncommercial verification")):
        return "The selected Cloud project needs Earth Engine registration or noncommercial verification."
    if any(phrase in message for phrase in ("service_disabled", "has not been used", "api is disabled", "api has not been used")):
        return "Enable the Earth Engine API for the Cloud project entered in the Colab launcher."
    if any(phrase in message for phrase in ("serviceusage", "permission denied", "permission_denied", "not authorized to use project", "does not have required permission", "403")):
        return "The authenticated account cannot use this Earth Engine project. Check the project ID and ask its owner to grant access."
    if any(phrase in message for phrase in ("could not automatically determine credentials", "authorize access", "invalid_grant", "default credentials", "unauthenticated", "401")):
        return ("This dashboard server has no usable Earth Engine credentials. Open the dashboard from "
                "your own Colab launcher after enabling USE_EARTH_ENGINE and authenticating.")
    return ("Earth Engine could not connect. Run the Earth Engine preflight in Colab to check "
            "authentication and project access before opening the dashboard.")


@lru_cache(maxsize=1)
def earth_engine():
    import ee

    try:
        ee.Initialize(project=os.getenv("EE_PROJECT", "psychic-apex-509318-e5"))
        ee.data.setDeadline(120_000)
    except Exception as exc:
        raise ValueError(earth_engine_error(exc)) from exc
    return ee


def fetch_grid(aoi, start, end, distance, update):
    """Return north-up Web Mercator cells at approximately 10 m ground spacing."""
    start_date, end_date = date.fromisoformat(start), date.fromisoformat(end)
    if not 0 < (end_date-start_date).days <= 366:
        raise ValueError("Choose a date window of 1–366 days. End date is exclusive.")
    x0, y0, x1, y1 = project(aoi)
    scale = math.cos(math.radians(max(abs(aoi[1]), abs(aoi[3]))))
    step = 10 / scale
    # Extra cell allows for the distance to the nearest pixel centre at the edge.
    pad = (distance + 20) / scale
    x0, y1 = x0-pad, y1+pad
    width = math.ceil((x1 + pad - x0)/step)
    height = math.ceil((y1 - (y0-pad))/step)
    if width*height > MAX_CELLS:
        raise ValueError("NDVI sampling grid is too large. Shrink the rectangle or proximity distance.")
    update(0.12, "Connecting to Earth Engine")
    ee = earth_engine()
    envelope = (x0, y1-height*step, x0+width*step, y1)
    region = ee.Geometry.Rectangle(coords=unproject(envelope), proj="EPSG:4326", geodesic=False)

    def clear_ndvi(image):
        scl = image.select("SCL")
        usable = scl.eq(4).Or(scl.eq(5)).Or(scl.eq(6))
        return image.normalizedDifference(["B8", "B4"]).rename("ndvi").updateMask(usable)

    scenes = ee.ImageCollection(COLLECTION).filterBounds(region).filterDate(start, end)
    update(0.3, "Finding Sentinel-2 scenes and masking clouds")
    count = scenes.size().getInfo()
    if not count:
        raise ValueError("No Sentinel-2 scenes intersect the selection in this date window.")
    cloud_free = scenes.map(clear_ndvi).median().unmask(NODATA, False)
    update(0.55, "Downloading the cloud-screened median NDVI")
    grid = ee.data.computePixels({
        "expression": cloud_free, "fileFormat": "NUMPY_NDARRAY",
        "grid": {"dimensions": {"width": width, "height": height},
                 "affineTransform": {"scaleX": step, "scaleY": -step,
                                     "translateX": x0, "translateY": y1},
                 "crsCode": "EPSG:3857"},
    })["ndvi"]
    return grid, x0, y1, step, envelope, count


def summarize(grid, x0, y1, step, envelope, aoi, buildings, threshold, distance):
    xs = x0 + (np.arange(grid.shape[1])+0.5)*step
    ys = y1 - (np.arange(grid.shape[0])+0.5)*step
    good = np.isfinite(grid) & (grid >= -1) & (grid <= 1)
    green = good & (grid >= threshold)
    w, s, e, n = project(aoi)
    inside = (ys[:, None] >= s) & (ys[:, None] <= n) & (xs >= w) & (xs <= e)
    valid = good & inside
    if not valid.any():
        raise ValueError("No valid NDVI cells inside the selection. Try a longer clear-season window or larger rectangle.")
    rgba = np.zeros((*grid.shape, 4), dtype=np.uint8)
    rgba[valid] = [122, 169, 218, 110]
    rgba[green & inside] = [72, 215, 176, 205]
    out = BytesIO()
    Image.fromarray(rgba).save(out, format="PNG")

    classified = []
    for building in buildings:
        w, s, e, n = building["box"]
        bx, by = project((w, s, e, n))[:2]
        ex, ey = MERC.transform(e, n)
        x, y = (bx+ex)/2, (by+ey)/2
        lon, lat = GEO.transform(x, y)
        radius = (distance+20)/math.cos(math.radians(abs(lat)+0.2))
        rows = np.flatnonzero(abs(ys-y) <= radius)
        cols = np.flatnonzero(abs(xs-x) <= radius)
        xx, yy = np.meshgrid(xs[cols], ys[rows])
        glon, glat = GEO.transform(xx, yy)
        _, _, metres = GEOD.inv(np.full(xx.shape, lon), np.full(xx.shape, lat), glon, glat)
        scope = metres <= distance
        near = scope & green[np.ix_(rows, cols)]
        complete = scope.any() and bool(good[np.ix_(rows, cols)][scope].all())
        status = "Near vegetation" if near.any() else "Outside threshold" if complete else "Unknown"
        classified.append({"status": status, "distance_m": round(float(metres[near].min()), 1) if near.any() else None})
    return {
        "overlay": "data:image/png;base64," + base64.b64encode(out.getvalue()).decode(),
        "overlay_bounds": unproject(envelope), "mean_ndvi": float(grid[valid].mean()),
        "valid_cells": int(valid.sum()), "vegetated_cells": int((green & inside).sum()),
        "coverage": float(valid.sum()/inside.sum()), "area_km2": area_km2(aoi),
        "proximity": classified,
    }


def analyze(aoi, start, end, threshold, distance, buildings, update):
    grid, x0, y1, step, extent, count = fetch_grid(aoi, start, end, distance, update)
    update(0.83, "Summarizing vegetation and building proximity")
    result = summarize(grid, x0, y1, step, extent, aoi, buildings, threshold, distance)
    return {**result, "threshold": threshold, "distance": distance, "scenes": count,
            "start": start, "end": end, "aoi": aoi}
