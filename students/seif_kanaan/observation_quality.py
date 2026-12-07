"""Choose nearby observation dates using the NASA daytime cloud product for the displayed sensor."""
from concurrent.futures import ThreadPoolExecutor, wait
from datetime import date, datetime, timedelta, timezone
from functools import lru_cache
from io import BytesIO
import json
import math
from pathlib import Path
from time import monotonic
from urllib.parse import urlencode
from urllib.request import urlopen
from xml.etree import ElementTree

from PIL import Image

from imagery_catalog import IMAGERY, SCENE_LAYERS

COLORS = {k: {tuple(map(int, rgb.split(","))): v for rgb, v in p.items()} for k, p in
          json.loads(Path(__file__).with_name("cloud_palette.json").read_text()).items()}
SENSORS = {"terra": "MODIS_Terra_Cloud_Fraction_Day", "falsecolor": "MODIS_Terra_Cloud_Fraction_Day",
           "aqua": "MODIS_Aqua_Cloud_Fraction_Day", "ndsi": "MODIS_Terra_Cloud_Fraction_Day",
           "viirs": "VIIRS_NOAA20_Clear_Sky_Confidence_Day"}
POOL = ThreadPoolExecutor(max_workers=10)
GIBS_WMTS = "https://gibs.earthdata.nasa.gov/wmts/epsg3857/best/wmts.cgi?"
MATRIX_LEVELS = {"terra": 9, "aqua": 9, "falsecolor": 9, "viirs": 9, "hotspots": 8, "ndsi": 8, "ndvi": 7}
DAY = timedelta(days=1)
CLEAR_TARGET = 10
NEAR_OFFSETS = (0, -1, 1, -3, 3, -5, 5)
WIDE_OFFSETS = (-7, 7, -11, 11, -16, 16, -22, 22, -29, 29, -36, 36)


def _month(day, change=0):
    year, month = divmod(day.year * 12 + day.month - 1 + change, 12)
    return date(year, month + 1, 1)


@lru_cache(maxsize=21)
def _archive_dates(layer, refresh_bucket):
    # The complete domain is a compact list of intervals, including gaps in the archive.
    params = {"SERVICE": "WMTS", "REQUEST": "DescribeDomains", "VERSION": "1.0.0",
              "LAYER": IMAGERY[layer].gibs_id, "TIME": "all",
              "TILEMATRIXSET": f"GoogleMapsCompatible_Level{MATRIX_LEVELS[layer]}"}
    with urlopen(GIBS_WMTS + urlencode(params), timeout=4) as response:
        root = ElementTree.fromstring(response.read(200_000))
    available = set()
    for domain in root.iterfind(".//{*}Domain"):
        for interval in (domain.text or "").split(","):
            parts = interval.strip().split("/")
            if not parts[0]:
                continue
            day = date.fromisoformat(parts[0][:10])
            if len(parts) == 1:
                available.add(day)
                continue
            if len(parts) != 3 or parts[2] not in ("P1D", "P1M"):
                raise ValueError("Unexpected NASA imagery cadence")
            end = min(date.fromisoformat(parts[1][:10]), datetime.now(timezone.utc).date())
            cadence = parts[2]
            while day <= end:
                available.add(day)
                day = _month(day, 1) if cadence == "P1M" else day + DAY
    if not available:
        raise ValueError("NASA did not return an imagery calendar")
    return available


def gibs_image(layer, day, bounds, width, height, mime="image/png"):
    params = {"SERVICE":"WMS", "VERSION":"1.1.1", "REQUEST":"GetMap", "LAYERS":layer, "STYLES":"",
              "SRS":"EPSG:4326", "BBOX":",".join(f"{x:.5f}" for x in bounds), "WIDTH":width,
              "HEIGHT":height, "FORMAT":mime, "TRANSPARENT":"TRUE", "TIME":day}
    url = "https://gibs.earthdata.nasa.gov/wms/epsg4326/best/wms.cgi?" + urlencode(params)
    with urlopen(url, timeout=4) as response:
        data = response.read(950_000)
    with Image.open(BytesIO(data)) as image:
        if image.size != (width, height):
            raise ValueError("Unexpected image dimensions")
        return image.convert("RGBA")


@lru_cache(maxsize=4096)
def quality(layer, day, bounds):
    image = gibs_image(layer, day, bounds, 40, 40)
    palette = COLORS["viirs" if layer.startswith("VIIRS") else "modis"]
    known = total = 0
    for count, color in image.getcolors(1600):
        if color[3] == 255 and color[:3] in palette:
            known += count
            total += count * palette[color[:3]]
    if known >= .90 * 1600:
        # Count unknown pixels as potentially obscured, rather than crediting them as clear.
        return round((total + (1600 - known) * 100) / 1600, 1)
    return None


@lru_cache(maxsize=512)
def _hotspot_coverage(day, bounds):
    image = gibs_image(IMAGERY["hotspots"].gibs_id, day, bounds, 96, 96)
    return any(alpha >= 150 and red > 140 and green * 1.4 < red and blue * 1.4 < red
               for red, green, blue, alpha in image.getdata())


def _sample_candidates(layer, days, bounds):
    def sample(day):
        if layer == "hotspots":
            return _hotspot_coverage(day.isoformat(), bounds)
        return quality(SENSORS[layer], day.isoformat(), bounds)

    samples = {day: POOL.submit(sample, day) for day in dict.fromkeys(days)}
    done, pending = wait(samples.values(), timeout=4)
    for job in pending:
        job.cancel()
    values = {}
    for day, job in samples.items():
        if job in done:
            try:
                value = job.result()
                if value is not None:
                    values[day] = value
            except (OSError, ValueError):
                pass
    return values


def _probe_dates(days, target, offsets, *, skip=()):
    available = set(days).difference(skip)
    probes = []
    for offset in offsets:
        wanted = target + offset * DAY
        options = [day for day in (wanted, wanted - DAY, wanted + DAY) if day in available]
        if options:
            probes.append(options[0])
            available.remove(options[0])
    return probes


def _cloud_dates(layer, choices, targets, bounds, locked):
    # Check close dates first. Expand only on the side that still needs a clearer image.
    near = [[days[0]] if index in locked else _probe_dates(days, target, NEAR_OFFSETS) or [days[0]]
            for index, (days, target) in enumerate(zip(choices, targets))]
    scores = _sample_candidates(layer, [day for group in near for day in group], bounds)
    wide = [_probe_dates(days, target, WIDE_OFFSETS, skip=near[index])
            if index not in locked and not any(scores.get(day, 101) <= CLEAR_TARGET for day in near[index]) else []
            for index, (days, target) in enumerate(zip(choices, targets))]
    scores.update(_sample_candidates(layer, [day for group in wide for day in group], bounds))
    examined = [close + extended for close, extended in zip(near, wide)]
    refinements = []
    for index, (days, checked, target) in enumerate(zip(choices, examined, targets)):
        measured = [day for day in checked if day in scores]
        if index in locked or not measured or min(scores[day] for day in measured) <= CLEAR_TARGET:
            continue
        best = sorted(measured, key=lambda day: (scores[day], abs(day - target)))[:2]
        available = set(days).difference(checked)
        extra = list(dict.fromkeys(day + offset * DAY for day in best for offset in (-1, 1, -2, 2)
                                   if day + offset * DAY in available))
        checked.extend(extra)
        refinements.extend(extra)
    scores.update(_sample_candidates(layer, refinements, bounds))
    chosen = []
    for days, target, checked in zip(choices, targets, examined):
        measured = [day for day in checked if day in scores]
        best = min(measured, key=lambda day: (max(0, scores[day] - CLEAR_TARGET), abs(day - target), scores[day]),
                   default=days[0])
        chosen.append(best)
    return chosen, [scores.get(day) for day in chosen]


def _cloud_note(layer, chosen, estimates, labels):
    indicator = "daytime cloud estimate" if layer != "viirs" else "area without high clear-sky confidence"
    measurements = ", ".join(f"{label} ({day}) {'unverified' if estimate is None else f'{estimate:g}%'}"
                             for label, day, estimate in zip(labels, chosen, estimates))
    note = f"NASA {indicator} over the sampled map area: {measurements}."
    above_target = [label for label, estimate in zip(labels, estimates) if estimate is not None and estimate > CLEAR_TARGET]
    if above_target:
        periods = "periods" if len(above_target) > 1 else "period"
        note += f" Above the 10% target in {periods} {' and '.join(above_target)}."
    return note


def recommend_layer_dates(layer, a, b, *, event=None, bounds=None, category="", locked=()):
    """Find two published national observation dates near the user's comparison window."""
    if layer not in MATRIX_LEVELS:
        raise ValueError("Choose a national imagery layer.")
    targets = [date.fromisoformat(day) for day in (a, b)]
    if any(day.isoformat() != value for day, value in zip(targets, (a, b))):
        raise ValueError("Use YYYY-MM-DD dates for both periods.")
    reverse = targets[0] > targets[1]
    targets.sort()
    requested = targets.copy()
    locked_indices = {index for index, field in enumerate(("after", "before") if reverse else ("before", "after"))
                      if field in locked}
    anchor = date.fromisoformat(event) if event else None
    if anchor and anchor.isoformat() != event:
        raise ValueError("Use the YYYY-MM-DD format for the event date.")
    monthly = layer == "ndvi"
    first = IMAGERY[layer].first_day
    today = datetime.now(timezone.utc).date()
    last = _month(today, -1) if monthly else today
    verified = True
    try:
        available = sorted(day for day in _archive_dates(layer, int(monotonic() // 900)) if first <= day <= last)
    except (OSError, ValueError, ElementTree.ParseError):
        available = []
        day = first
        while day <= last:
            available.append(day)
            day = _month(day, 1) if monthly else day + DAY
        verified = False
    if len(available) < 2:
        raise ValueError("This layer has too few published observations to compare.")
    first, last = available[0], available[-1]

    if monthly:
        targets = [_month(day) for day in targets]
    if anchor:
        if anchor <= first:
            raise ValueError("There is no before imagery for this event in the selected layer’s archive.")
        if anchor > last:
            raise ValueError("There is no published after imagery for this event in the selected layer yet.")
        if monthly:
            before, after = _month(anchor, -1), _month(anchor, 1)
        else:
            before, after = anchor - DAY, anchor
        if before < first:
            raise ValueError("There is no before imagery for this event in the selected layer’s archive.")
        if after > last:
            raise ValueError("There is no published after imagery for this event in the selected layer yet.")
        targets = [max(first, min(targets[0], before)), min(last, max(targets[1], after))]
        if layer == "hotspots":
            targets = [max(first, min(before, anchor - 3 * DAY)), after]
    else:
        targets = [max(first, min(last, day)) for day in targets]
        if targets[0] == targets[1]:
            if targets[1] < last:
                targets[1] = _month(targets[1], 1) if monthly else targets[1] + DAY
            else:
                targets[0] = _month(targets[0], -1) if monthly else targets[0] - DAY
        before = targets[0] + (targets[1] - targets[0]) // 2
        after = before + DAY

    ranked = [sorted((day for day in available if low <= day <= high), key=lambda day: abs(day - target))
              for (low, high), target in zip(((first, before), (after, last)), targets)]
    for index in locked_indices:
        ranked[index] = [requested[index]]
        if requested[index] not in available:
            verified = False
    if not all(ranked):
        raise ValueError("No available dates bracket this event for the selected layer.")
    chosen = [days[0] for days in ranked]
    if monthly:
        note = "Selected distinct monthly composites on either side of the event." if anchor else "Selected distinct monthly composites."
    elif bounds and verified:
        rounded = tuple(round(value, 4) for value in bounds)
        if layer == "hotspots":
            near = _probe_dates(ranked[1], targets[1], NEAR_OFFSETS)
            samples = _sample_candidates(layer, near, rounded)
            chosen[1] = next((day for day in near if samples.get(day)), chosen[1])
            period = "A" if reverse else "B"
            note = (f"Selected nearby dates. Period {period} includes thermal detections in the study area."
                    if samples.get(chosen[1]) else "Selected nearby published thermal-anomaly dates.")
        else:
            chosen, estimates = _cloud_dates(layer, ranked, targets, rounded, locked_indices)
            note = _cloud_note(layer, chosen, estimates, ("B", "A") if reverse else ("A", "B"))
            if anchor and category.casefold() == "flood" and chosen[1] - anchor > 5 * DAY:
                note += f" The later image was taken {(chosen[1] - anchor).days} days after the flood."
    else:
        note = ("Selected nearby published dates. Cloud coverage was not checked for this area."
                if verified else "Archive and cloud coverage could not be checked.")
    if reverse:
        chosen.reverse()
    return {"a": chosen[0].isoformat(), "b": chosen[1].isoformat(), "note": note, "verified": verified}


def choose_dates(plan, locked=()):
    plan.setdefault("imagery_targets", {"before": plan["before"], "after": plan["after"]})
    if not plan.get("event_date"):
        locked = ("before", "after")
    if plan.get("scenes"):
        plan["cloud_note"] = ("Sentinel-2 reports 2.0% scene cloud before and 4.0% after. "
                              "These figures cover the full acquisitions and apply only when Sentinel-2 loads.")
        return
    if plan["dataset"] not in SENSORS:
        if plan["dataset"] in SCENE_LAYERS:
            plan["cloud_note"] = "Sentinel-1 sees through clouds." if plan["dataset"] == "sar" else (
                "The scene loader checks nearby acquisitions. Check each period’s acquisition date and local coverage.")
        elif plan["dataset"] == "ndvi":
            plan["cloud_note"] = "Monthly composites cover a full month."
        else:
            plan["cloud_note"] = "Thermal detections depend on satellite coverage and visibility on the selected dates."
        return
    lat, lon = plan["lat"], plan["lon"]
    delta = .22 / max(.15, math.cos(math.radians(lat)))
    bounds = (max(-180, lon-delta), max(-85, lat-.17), min(180, lon+delta), min(85, lat+.17))
    try:
        recommendation = recommend_layer_dates(plan["dataset"], plan["before"], plan["after"],
                                              event=plan.get("event_date"), bounds=bounds, locked=locked,
                                              category="flood" if "flood" in plan["title"].lower() else "")
    except ValueError:
        plan["cloud_note"] = "Cloud coverage could not be checked for these dates."
    else:
        plan.update(before=recommendation["a"], after=recommendation["b"], cloud_note=recommendation["note"])
