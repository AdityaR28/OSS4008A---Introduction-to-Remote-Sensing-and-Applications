"""Coordinate handling shared by inference, exports and validation."""
from math import isfinite
from pyproj import Geod, Transformer

MERC = Transformer.from_crs(4326, 3857, always_xy=True)
GEO = Transformer.from_crs(3857, 4326, always_xy=True)
GEOD = Geod(ellps="WGS84")


def bounds(value):
    """Validate a west, south, east, north rectangle in the map projection."""
    w, s, e, n = (float(x) for x in value)
    if not all(isfinite(x) for x in (w, s, e, n)) or not (
        -180 <= w < e <= 180 and -85 <= s < n <= 85
    ):
        raise ValueError("Draw a nonempty rectangle within the map limits.")
    return w, s, e, n


def ring(box):
    w, s, e, n = box
    return [[w, s], [e, s], [e, n], [w, n], [w, s]]


def area_km2(box):
    x, y = zip(*ring(box))
    return abs(GEOD.polygon_area_perimeter(x, y)[0]) / 1e6


def project(box):
    w, s, e, n = box
    return (*MERC.transform(w, s), *MERC.transform(e, n))


def unproject(box):
    x0, y0, x1, y1 = box
    return (*GEO.transform(x0, y0), *GEO.transform(x1, y1))


def iou(a, b):
    overlap = max(0, min(a[2], b[2]) - max(a[0], b[0])) * max(
        0, min(a[3], b[3]) - max(a[1], b[1])
    )
    return overlap / max(
        (a[2]-a[0])*(a[3]-a[1]) + (b[2]-b[0])*(b[3]-b[1]) - overlap, 1e-12
    )
