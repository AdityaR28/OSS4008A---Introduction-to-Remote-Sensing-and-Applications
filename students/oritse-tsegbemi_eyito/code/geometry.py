"""Area and date validation shared by web, notebook and host entry points."""

import math
from datetime import date


def validate_bounds(bounds, max_area_km2=16):
    try:
        west, south, east, north = map(float, bounds)
    except (TypeError, ValueError):
        raise ValueError("Supply west, south, east and north coordinates.") from None
    if not all(math.isfinite(v) for v in [west, south, east, north]):
        raise ValueError("Coordinates must be finite numbers.")
    if not (-141 <= west < east <= -52 and 41 <= south < north <= 84):
        raise ValueError("Select a small area within the Canadian map extent.")
    width = (east - west) * 111.32 * math.cos(math.radians((south + north) / 2))
    height = (north - south) * 111.32
    if width * height > max_area_km2 or max(width, height) > 6:
        raise ValueError("Area too large. Select at most 16 square kilometres and 6 km per side.")
    if min(width, height) < 0.1:
        raise ValueError("Area too small. Select at least 100 m per side.")
    return [west, south, east, north]


def validate_dates(start, end):
    """Backend intervals use an exclusive end date."""
    if date.fromisoformat(start) >= date.fromisoformat(end):
        raise ValueError("End date must follow start date; end is exclusive.")
