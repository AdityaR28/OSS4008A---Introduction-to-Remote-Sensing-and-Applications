"""Windowed, cloud-masked event imagery and spectral indices from public STAC scenes."""

from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, replace
from datetime import date, timedelta
from functools import lru_cache
import json
from math import cos, isfinite, radians
from urllib.parse import quote, urlencode, urlsplit
from urllib.request import Request, urlopen

from imagery_catalog import IMAGERY, SCENE_LAYERS

EARTH_SEARCH = "https://earth-search.aws.element84.com/v1"
PLANETARY_COMPUTER = "https://planetarycomputer.microsoft.com/api/stac/v1"
SAS_SERVICE = "https://planetarycomputer.microsoft.com/api/sas/v1"
MAX_EDGE_PIXELS = 1350
MAX_AOI_METRES = 75_000
LOOK_AROUND = timedelta(days=7)
AUTO_WINDOWS = {"sentinel": 14, "nbr": 20, "ndwi": 14, "sar": 21, "sar-vh-difference": 24, "sar-vv-repeat": 36}
RADAR_DIFF_LAYERS = frozenset(("sar-vh-difference", "sar-vv-repeat"))
EXPANDED_OPTICAL_WINDOW = 42
PRE_EVENT_LOOKBACK = timedelta(weeks=8)
CLOUD_TARGET = .10
MIN_COVERAGE = .015
SPECTRAL = {"nbr": ("nir", "swir22"), "ndwi": ("green", "nir")}

NBR_RAMP = ((-1, "#80495b"), (-.25, "#b46b59"), (0, "#d8b779"), (.35, "#aaba77"), (.7, "#588753"), (1, "#215b49"))
NDWI_RAMP = ((-1, "#95744f"), (0, "#ddd8bb"), (.2, "#87bcca"), (.5, "#4189b8"), (1, "#174b85"))
DNBR_CLASSES = ((-.10, "#6396b4"), (.10, "#f7ebbd"), (.27, "#edbd64"), (.44, "#dc8743"), (.66, "#bf5334"), (2.01, "#972c29"))
SAR_RAMP = ((-30, "#202020"), (0, "#e8e8e8"))
SAR_DIFF_RAMP = ((-7, "#356da8"), (0, "#f1eee4"), (7, "#b23a48"))


class SceneUnavailable(RuntimeError):
    """An event scene could not be sourced or rendered."""


@dataclass(frozen=True)
class Grid:
    bounds: tuple
    width: int
    height: int
    display_m: int


@dataclass(frozen=True)
class Candidate:
    item: dict
    collection: str
    catalogue: str
    acquired: str
    day: date
    cloud: float | None
    priority: float
    clear_fraction: float | None = None
    cloud_fraction: float | None = None
    observed_fraction: float | None = None

    @property
    def orbit(self):
        info = self.item["properties"]
        track = info.get("sat:relative_orbit")
        return (track, info.get("sat:orbit_state")) if track is not None else None

    @property
    def polarizations(self):
        return [key for key in ("vv", "vh") if key in self.item["assets"]]


def _json(url):
    request = Request(url, headers={"Accept": "application/geo+json, application/json", "User-Agent": "Canada Explorer/1.0"})
    with urlopen(request, timeout=12) as response:
        return json.loads(response.read(6_000_000))


@lru_cache(maxsize=96)
def _stac_items(catalogue, collection, bounds, start, end):
    query = urlencode({"bbox": ",".join(f"{v:.5f}" for v in bounds), "limit": 40,
                       "datetime": f"{start}T00:00:00Z/{end}T23:59:59Z"}, safe=",/:")
    return _json(f"{catalogue}/collections/{collection}/items?{query}").get("features", ())


def _asset_keys(product, collection, *, polarization="vv"):
    if product == "sar":
        return (polarization,)
    if product == "sentinel":
        return ("visual",)
    bands = SPECTRAL[product]
    if collection == "landsat-c2-l2":
        return (*("nir08" if key == "nir" else key for key in bands), "qa_pixel")
    return (*bands, "scl")


def _candidates(product, catalogue, collection, bounds, target, start, end, auto_dates, limit=4):
    if start > end:
        return []
    west, south, east, north = bounds
    lon, lat = (west + east)/2, (south + north)/2
    candidates = []
    for item in _stac_items(catalogue, collection, bounds, start.isoformat(), end.isoformat()):
        props, assets = item.get("properties", {}), item.get("assets", {})
        required = _asset_keys(product, collection)
        if product == "sar":
            if not ({"vv", "vh"} & assets.keys()):
                continue
        elif not all(key in assets for key in required):
            continue
        acquired = props.get("datetime") or props.get("start_datetime") or ""
        try:
            day = date.fromisoformat(acquired[:10])
            iw, isouth, ie, inorth = item["bbox"][:4]
        except (ValueError, KeyError, TypeError):
            continue
        if not (start <= day <= end and iw <= lon <= ie and isouth <= lat <= inorth):
            continue
        footprint_fit = min(east, ie) - max(west, iw)
        footprint_fit *= min(north, inorth) - max(south, isouth)
        footprint_fit /= (east - west) * (north - south)
        cloud = props.get("eo:cloud_cover")
        if not isinstance(cloud, (int, float)) or not 0 <= cloud <= 100:
            cloud = None
        cloud_penalty = 0
        if product != "sar":
            cloud_penalty = (cloud if cloud is not None else 30)/(7 if auto_dates else 20)
        priority = abs((day - target).days) + cloud_penalty + 30*(1-footprint_fit)
        candidates.append(Candidate(item, collection, catalogue, acquired, day, cloud, priority))
    ranked = sorted(candidates, key=lambda candidate: candidate.priority)
    if len(ranked) <= limit or limit == 4:
        return ranked[:limit]
    # Keep nearby scenes in the shortlist and check a few apparently clear scenes farther out.
    nearby = ranked[:limit//2]
    by_cloud = sorted(ranked, key=lambda candidate: (candidate.cloud if candidate.cloud is not None else 101,
                                                     candidate.priority))
    checked = {candidate.item["id"] for candidate in nearby}
    return (nearby + [candidate for candidate in by_cloud if candidate.item["id"] not in checked])[:limit]


def _window(target, dates, anchor, product, auto_dates, days=None):
    span = timedelta(days=days or AUTO_WINDOWS[product]) if auto_dates else LOOK_AROUND
    start = max(IMAGERY[product].first_day, target-span)
    end = min(date.today(), target+span)
    if anchor:
        if target < anchor:
            if days == EXPANDED_OPTICAL_WINDOW:
                start = max(IMAGERY[product].first_day, min(start, anchor-PRE_EVENT_LOOKBACK))
            end = min(end, anchor-timedelta(days=1))
        else:
            start = max(start, anchor)
    if len(dates) == 2:
        lower, upper = sorted(dates)
        separator = anchor if anchor and lower < anchor <= upper else lower + timedelta(days=(upper-lower).days//2+1)
        if target == lower:
            end = min(end, separator-timedelta(days=1))
        else:
            start = max(start, separator)
    return start, end


def _providers(product):
    default = (PLANETARY_COMPUTER, "sentinel-1-rtc") if product == "sar" else (EARTH_SEARCH, "sentinel-2-l2a")
    yield default
    if product in SPECTRAL:
        yield PLANETARY_COMPUTER, "landsat-c2-l2"


def _candidate_groups(provider, product, dates, bounds, anchor, auto_dates, *, days=None, limit=4):
    def lookup(target):
        start, end = _window(target, dates, anchor, product, auto_dates, days)
        return _candidates(product, *provider, bounds, target, start, end, auto_dates, limit)
    with ThreadPoolExecutor(max_workers=2) as pool:
        return list(pool.map(lookup, dates))


def _select_candidates(product, dates, bounds, anchor, auto_dates):
    had_response = False
    for provider in _providers(product):
        try:
            groups = _candidate_groups(provider, product, dates, bounds, anchor, auto_dates)
        except (OSError, ValueError):
            continue
        had_response = True
        if all(groups):
            yield groups
    if not had_response:
        raise SceneUnavailable("The satellite scene catalogue could not be reached. Try again shortly.")


def _cloud_cost(candidate):
    if candidate.cloud_fraction is None or candidate.observed_fraction is None:
        return 1.0
    return 1 - candidate.observed_fraction * (1 - candidate.cloud_fraction)


def _cloud_rank(items):
    costs = [_cloud_cost(candidate) for candidate in items]
    total_penalty = sum(candidate.priority for candidate in items)
    if max(costs) <= CLOUD_TARGET + 1e-9:
        return 0, 0, total_penalty
    return max(costs), sum(costs), total_penalty


def _choose_pairs(groups, product, prefer_clear=False):
    def rank(items, orbit_penalty=0):
        return _cloud_rank(items) if prefer_clear else (sum(item.priority for item in items) + orbit_penalty,)

    if len(groups) == 1:
        return [([candidate], candidate.polarizations or [""])
                for candidate in sorted(groups[0], key=lambda item: rank([item]))]
    pairs = []
    for a in groups[0]:
        for b in groups[1]:
            common = [key for key in a.polarizations if key in b.polarizations]
            if product == "sar" and not common:
                continue
            # Matching orbit is preferred because radar brightness depends on viewing geometry.
            orbit_penalty = 12 if product == "sar" and (not a.orbit or a.orbit != b.orbit) else 0
            pairs.append((rank([a, b], orbit_penalty), [a, b], common or [""]))
    return [(items, polarizations) for _, items, polarizations in sorted(pairs, key=lambda x: x[0])[:5]]


def _validated_bounds(bounds):
    try:
        west, south, east, north = tuple(float(v) for v in bounds)
    except (TypeError, ValueError) as error:
        raise ValueError("Choose a valid rectangular study area.") from error
    if not (all(map(isfinite, (west, south, east, north))) and -180 <= west < east <= 180 and -84 <= south < north <= 84):
        raise ValueError("Choose a valid rectangular study area.")
    x_metres = (east-west)*111_320*cos(radians((south+north)/2))
    y_metres = (north-south)*111_132
    if min(x_metres, y_metres) < 100 or max(x_metres, y_metres) > MAX_AOI_METRES:
        raise ValueError("Choose a local study area between 100 m and 75 km wide and tall.")
    return (west, south, east, north), (x_metres, y_metres)


def _grid(bounds, size, native_m, edge_pixels=MAX_EDGE_PIXELS):
    display_m = max(native_m, max(size)/edge_pixels)
    width, height = (max(1, min(edge_pixels, round(distance/display_m))) for distance in size)
    return Grid(bounds, width, height, round(display_m))


def _download_url(href):
    uri = urlsplit(href)
    if uri.scheme != "https" or uri.username or not uri.path.lower().endswith((".tif", ".tiff")):
        raise SceneUnavailable("The scene has no supported raster asset.")
    if uri.hostname == "sentinel-cogs.s3.us-west-2.amazonaws.com" and uri.path.startswith("/sentinel-s2-l2a-cogs/"):
        return href
    if uri.hostname not in {"landsateuwest.blob.core.windows.net", "sentinel1euwestrtc.blob.core.windows.net",
                            "sentinel1rtc.blob.core.windows.net"}:
        raise SceneUnavailable("The scene has no supported public raster provider.")
    # Azure's public SAS helper returns a short-lived URL for the catalogued blob.
    signed = _json(SAS_SERVICE + "/sign?" + urlencode({"href": href})).get("href", "")
    parsed = urlsplit(signed)
    if (parsed.scheme, parsed.hostname, parsed.path) != (uri.scheme, uri.hostname, uri.path):
        raise SceneUnavailable("The public raster access token could not be issued.")
    return signed


def _asset_data(item, key, grid, *, bands=(1,), categorical=False):
    import rasterio
    from rasterio.enums import Resampling
    from rasterio.transform import from_bounds
    from rasterio.vrt import WarpedVRT

    asset = item["assets"][key]
    url = _download_url(asset["href"])
    stats = next(iter(asset.get("raster:bands", ())), {})
    def read_window(dataset):
        settings = dict(crs="EPSG:4326", width=grid.width, height=grid.height, nodata=0,
                        transform=from_bounds(*grid.bounds, grid.width, grid.height),
                        resampling=Resampling.nearest if categorical else Resampling.bilinear)
        if dataset.nodata is None:
            settings["src_nodata"] = stats.get("nodata", 0)
        with WarpedVRT(dataset, **settings) as warped:
            return warped.read(bands), stats

    # Read only the area of interest. Use an on-file overview when it is finer than the output grid.
    with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", GDAL_HTTP_CONNECTTIMEOUT="6",
                      GDAL_HTTP_TIMEOUT="12", GDAL_HTTP_MAX_RETRY="1", GDAL_INGESTED_BYTES_AT_OPEN="65536",
                      CPL_VSIL_CURL_ALLOWED_EXTENSIONS=".tif,.TIF,.tiff"):
        with rasterio.open(url) as dataset:
            if dataset.crs and dataset.crs.is_projected:
                pixel_m = max(dataset.res) * dataset.crs.linear_units_factor[1]
                levels = [index for index, factor in enumerate(dataset.overviews(bands[0]))
                          if factor*pixel_m <= grid.display_m]
                if levels:
                    with rasterio.open(url, overview_level=levels[-1]) as overview:
                        return read_window(overview)
            return read_window(dataset)


def _cloud_mask(qa, collection, product):
    import numpy as np
    if collection == "landsat-c2-l2":
        # Fill, dilated cloud, cirrus, cloud, shadow, snow, and water for the land index.
        excluded = 0b111111 | ((1 << 7) if product == "nbr" else 0)
        return (qa != 0) & ((qa & excluded) == 0)
    # SCL 4 and 5 are vegetation and bare land. NDWI also uses class 6 (water).
    return np.isin(qa, (4, 5) if product == "nbr" else (4, 5, 6))


def _read_quality_band(candidate, grid):
    key = "qa_pixel" if candidate.collection == "landsat-c2-l2" else "scl"
    if key not in candidate.item["assets"]:
        raise SceneUnavailable("The acquisition has no quality raster.")
    pixels, _ = _asset_data(candidate.item, key, grid, categorical=True)
    return pixels[0]


def _usable_mask(qa, candidate, product):
    clear = _cloud_mask(qa, candidate.collection, product)
    if product == "sentinel":
        clear |= qa == 11
    return clear


def _screen_clouds(groups, grid, errors, product, checked):
    """Sample the local QA raster, separating clouds from missing or unclassified pixels."""
    import numpy as np

    def score(candidate):
        try:
            qa = _read_quality_band(candidate, grid)
        except errors:
            # A failed QA fetch may still be retried by the full renderer on the fallback path.
            return candidate
        usable = float(_usable_mask(qa, candidate, product).mean())
        if candidate.collection == "landsat-c2-l2":
            observed = (qa != 0) & ((qa & 1) == 0)
            cloudy = (qa & 0b11110) != 0
        else:
            observed = np.isin(qa, (2, 3, 4, 5, 6, 8, 9, 10, 11))
            cloudy = np.isin(qa, (3, 8, 9, 10))
        known = int(np.count_nonzero(observed))
        cloud = float(np.count_nonzero(observed & cloudy)/known) if known else None
        return replace(candidate, clear_fraction=usable, cloud_fraction=cloud,
                       observed_fraction=known/qa.size)

    with ThreadPoolExecutor(max_workers=4) as pool:
        pending = {candidate.item["id"]: pool.submit(score, candidate)
                   for group in groups for candidate in group if candidate.item["id"] not in checked}
        checked.update({scene_id: future.result() for scene_id, future in pending.items()})
    scored = [[checked[candidate.item["id"]] for candidate in group] for group in groups]
    return [[candidate for candidate in group if candidate.clear_fraction is None or candidate.clear_fraction >= MIN_COVERAGE]
            for group in scored]


def _auto_optical_groups(product, dates, bounds, size, anchor, errors):
    fallback = []
    had_response = False
    grid = _grid(bounds, size, 20, edge_pixels=200)
    for provider in _providers(product):
        checked = {}
        previous = [dict() for _ in dates]
        for days, limit in ((AUTO_WINDOWS[product], 6), (EXPANDED_OPTICAL_WINDOW, 9)):
            try:
                groups = _candidate_groups(provider, product, dates, bounds, anchor, True, days=days, limit=limit)
            except (OSError, ValueError):
                continue
            had_response = True
            screened = _screen_clouds(groups, grid, errors, product, checked)
            for seen, group in zip(previous, screened, strict=True):
                seen.update({candidate.item["id"]: candidate for candidate in group})
            low_cloud = [[candidate for candidate in seen.values() if _cloud_cost(candidate) <= CLOUD_TARGET + 1e-9]
                         for seen in previous]
            if all(low_cloud):
                yield low_cloud
        if all(previous):
            fallback.append([list(seen.values()) for seen in previous])
    if not had_response:
        raise SceneUnavailable("The satellite scene catalogue could not be reached. Try again shortly.")
    # Consider the cloudiest side first so one clear image cannot hide the other pane's limitations.
    yield from sorted(fallback, key=lambda groups: _cloud_rank([min(group, key=_cloud_cost) for group in groups]))


def _index(left, right, quality_mask):
    import numpy as np
    denominator = left + right
    valid = quality_mask & np.isfinite(left) & np.isfinite(right)
    valid &= (left >= 0) & (right >= 0) & (denominator > 1e-8)
    output = np.full(left.shape, np.nan, dtype=np.float32)
    np.divide(left-right, denominator, out=output, where=valid)
    return output


def _spectrum(candidate, key, grid):
    import numpy as np
    raw, stats = _asset_data(candidate.item, key, grid)
    pixels = raw[0]
    values = pixels.astype(np.float32)
    values *= stats.get("scale", .0001)
    # Some Earth Search assets still declare the source offset after applying it to the COG.
    harmonized = (candidate.collection == "sentinel-2-l2a" and
                  candidate.item["properties"].get("earthsearch:boa_offset_applied") is True)
    if not harmonized:
        values += stats.get("offset", 0)
    values[pixels == stats.get("nodata", 0)] = np.nan
    return values


def _ramp(data, stops):
    import numpy as np
    valid = np.isfinite(data)
    colors = [tuple(bytes.fromhex(color[1:])) for _, color in stops]
    limits = [value for value, _ in stops]
    output = np.zeros((3, *data.shape), dtype=np.uint8)
    for band in range(3):
        output[band][valid] = np.interp(data[valid], limits, [color[band] for color in colors]).round().astype("uint8")
    return output


def _delta(a, b):
    import numpy as np
    change = a - b
    valid = np.isfinite(change)
    result = np.zeros((3, *change.shape), dtype=np.uint8)
    limits = [upper for upper, _ in DNBR_CLASSES]
    colors = np.array([tuple(bytes.fromhex(color[1:])) for _, color in DNBR_CLASSES], dtype=np.uint8)
    result[:, valid] = colors[np.searchsorted(limits, change[valid], side="right").clip(max=len(colors)-1)].T
    return result


def _raster(candidate, product, grid, polarization, band_workers):
    import numpy as np
    if product == "sentinel":
        values, _ = _asset_data(candidate.item, "visual", grid, bands=(1, 2, 3))
        return values, None
    if product == "sar":
        values, attrs = _asset_data(candidate.item, polarization, grid)
        power = values[0].astype(np.float32)
        db = np.full(power.shape, np.nan, dtype=np.float32)
        unit = str(attrs.get("unit", "")).lower()
        if unit in {"db", "decibel", "decibels"}:
            db[power != attrs.get("nodata", 0)] = power[power != attrs.get("nodata", 0)]
        else:
            np.log10(power, out=db, where=(power > 0) & np.isfinite(power))
            db *= 10
        return _ramp(db, SAR_RAMP), db
    left, right, _ = _asset_keys(product, candidate.collection)
    clear = _usable_mask(_read_quality_band(candidate, grid), candidate, product)
    if clear.mean() < MIN_COVERAGE:
        raise SceneUnavailable("The acquisition was too obscured over this area.")
    left_values = band_workers.submit(_spectrum, candidate, left, grid)
    right_values = band_workers.submit(_spectrum, candidate, right, grid)
    # The QA warp uses 0 outside the footprint. Source reflectance fill also masks those pixels.
    index = _index(left_values.result(), right_values.result(), clear)
    return _ramp(index, NBR_RAMP if product == "nbr" else NDWI_RAMP), index


def _geotiff(pixels, grid):
    from rasterio.enums import ColorInterp
    from rasterio.io import MemoryFile
    from rasterio.transform import from_bounds

    with MemoryFile() as memory:
        with memory.open(driver="GTiff", width=grid.width, height=grid.height, count=3, dtype="uint8",
                         crs="EPSG:4326", transform=from_bounds(*grid.bounds, grid.width, grid.height),
                         compress="deflate", predictor=2, zlevel=3, photometric="RGB", nodata=0) as dst:
            dst.colorinterp = (ColorInterp.red, ColorInterp.green, ColorInterp.blue)
            dst.write(pixels)
        return memory.read()


def _metadata(candidate, grid, native_m, polarization):
    scene_id = candidate.item["id"]
    sensor = {"sentinel-2-l2a": "Sentinel-2", "landsat-c2-l2": "Landsat", "sentinel-1-rtc": "Sentinel-1"}[candidate.collection]
    metadata = dict(date=candidate.day.isoformat(), acquired=candidate.acquired, id=scene_id, scene_id=scene_id,
                    collection=candidate.collection, sensor=sensor, cloud=candidate.cloud, gsd=native_m,
                    display_m=grid.display_m,
                    source=f"{candidate.catalogue}/collections/{candidate.collection}/items/{quote(scene_id, safe='')}")
    if polarization:
        metadata["polarization"] = polarization.upper()
        metadata["orbit"] = candidate.orbit
    if candidate.clear_fraction is not None:
        metadata["clear_percent"] = round(100*candidate.clear_fraction, 1)
    if candidate.cloud_fraction is not None:
        metadata["local_cloud_percent"] = round(100*candidate.cloud_fraction, 1)
    if candidate.observed_fraction is not None:
        metadata["observed_percent"] = round(100*candidate.observed_fraction, 1)
    return metadata



def _render_radar_difference(layer, target_dates, bounds, size, anchor, periods, auto_dates, errors):
    import numpy as np

    pol = "vh" if layer == "sar-vh-difference" else "vv"
    grid = _grid(bounds, size, 10)
    try:
        if layer == "sar-vv-repeat":
            # Pick two distinct pre-event Sentinel-1 VV passes on the same orbit before the event date
            ref_end = (anchor - timedelta(days=1)) if anchor else min(target_dates)
            ref_start = max(IMAGERY[layer].first_day, ref_end - timedelta(days=54))
            cands = _candidates("sar", PLANETARY_COMPUTER, "sentinel-1-rtc", bounds, ref_end, ref_start, ref_end, True, limit=12)
            cands = [c for c in cands if pol in c.polarizations]
            # Build pairs (earlier, later) preferring same orbit and 6-24 day repeat interval
            pair_list = []
            for i in range(len(cands)):
                for j in range(i + 1, len(cands)):
                    a, b = (cands[i], cands[j]) if cands[i].day < cands[j].day else (cands[j], cands[i])
                    gap = (b.day - a.day).days
                    if gap < 4:
                        continue
                    same_orb = bool(a.orbit and a.orbit == b.orbit)
                    score = (0 if same_orb else 40) + abs(gap - 12) + abs((ref_end - b.day).days)
                    pair_list.append((score, a, b, same_orb))
            pair_list.sort(key=lambda x: x[0])
            ranked_pairs = [(a, b, same_orb) for _, a, b, same_orb in pair_list[:6]]
        else:
            # sar-vh-difference: baseline (Period A) vs comparison (Period B)
            if len(target_dates) == 1:
                t_b = target_dates[0]
                t_a = (anchor - timedelta(days=12)) if (anchor and anchor <= t_b) else (t_b - timedelta(days=18))
                pair_dates = (max(IMAGERY[layer].first_day, t_a), t_b)
            else:
                pair_dates = target_dates
            groups = _candidate_groups((PLANETARY_COMPUTER, "sentinel-1-rtc"), "sar", pair_dates, bounds, anchor, True, days=AUTO_WINDOWS[layer], limit=8)
            groups = [[c for c in g if pol in c.polarizations] for g in groups]
            ranked_pairs = []
            if all(groups):
                scored = []
                for a in groups[0]:
                    for b in groups[1]:
                        if a.item["id"] == b.item["id"] or a.day == b.day:
                            continue
                        same_orb = bool(a.orbit and a.orbit == b.orbit)
                        score = (0 if same_orb else 35) + a.priority + b.priority
                        scored.append((score, a, b, same_orb))
                scored.sort(key=lambda x: x[0])
                ranked_pairs = [(a, b, same_orb) for _, a, b, same_orb in scored[:6]]
    except (OSError, ValueError) as err:
        raise SceneUnavailable("The Sentinel-1 radar catalogue could not be reached. Try again shortly.") from err

    if not ranked_pairs:
        raise SceneUnavailable(f"No matching Sentinel-1 {pol.upper()} repeat passes found near these dates.")

    rendered = {}
    with ThreadPoolExecutor(max_workers=2) as pool, ThreadPoolExecutor(max_workers=4) as bands:
        def load_sar(cand):
            key = cand.item["id"]
            if key not in rendered:
                try:
                    px, db = _raster(cand, "sar", grid, pol, bands)
                    cov = np.count_nonzero(np.isfinite(db)) / db.size
                    rendered[key] = (px, db) if cov >= MIN_COVERAGE else None
                except errors:
                    rendered[key] = None
            return rendered[key]

        for a_cand, b_cand, same_orb in ranked_pairs:
            try:
                fa, fb = pool.submit(load_sar, a_cand), pool.submit(load_sar, b_cand)
                ra, rb = fa.result(), fb.result()
                if ra is None or rb is None:
                    continue
                px_a, db_a = ra
                _, db_b = rb
                valid = np.isfinite(db_a) & np.isfinite(db_b)
                overlap = float(np.count_nonzero(valid)) / valid.size
                if overlap < MIN_COVERAGE:
                    continue
                diff = np.full(db_a.shape, np.nan, dtype=np.float32)
                diff[valid] = np.clip(db_b[valid] - db_a[valid], -7.0, 7.0)
                diff_px = _ramp(diff, SAR_DIFF_RAMP)
                meta_a = _metadata(a_cand, grid, 10, pol)
                meta_b = _metadata(b_cand, grid, 10, pol)
                diff_meta = {
                    **meta_b,
                    "product": layer,
                    "baseline_date": meta_a["date"],
                    "baseline_source": meta_a["source"],
                    "comparison_date": meta_b["date"],
                    "overlap_percent": round(100 * overlap, 1),
                }
                records = {}
                images = {}
                if periods == ("a",):
                    records["a"] = diff_meta
                    images["a"] = _geotiff(diff_px, grid)
                else:
                    records["a"] = {**meta_a, "product": "sar"}
                    images["a"] = _geotiff(px_a, grid)
                    records["b"] = diff_meta
                    images["b"] = _geotiff(diff_px, grid)
                manifest = {"layer": layer, "bounds": list(bounds), "periods": records, "same_orbit": same_orb}
                return manifest, images
            except errors:
                continue
    raise SceneUnavailable(f"No overlapping Sentinel-1 {pol.upper()} passes had usable radar coverage for this area.")


def render_scenes(layer, dates, bounds, *, event_date=None, periods=("a", "b"), polarization=None, auto_dates=False):
    """Return (manifest, RGB GeoTIFF bytes by period) for a bounded event request."""
    if layer not in SCENE_LAYERS or tuple(periods) not in (("a",), ("b",), ("a", "b")):
        raise ValueError("Choose a supported event layer and comparison mode.")
    if polarization not in (None, "vv", "vh") or (polarization and layer != "sar"):
        raise ValueError("Choose VV or VH for a radar layer.")
    if not isinstance(dates, (list, tuple)) or len(dates) != len(periods):
        raise ValueError("Choose one requested date for each map period.")
    try:
        target_dates = tuple(date.fromisoformat(day) for day in dates)
        anchor = date.fromisoformat(event_date) if event_date else None
    except (ValueError, TypeError) as error:
        raise ValueError("Choose valid acquisition dates.") from error
    if any(day > date.today() for day in target_dates) or len(set(target_dates)) != len(target_dates):
        raise ValueError("Choose distinct dates from the satellite archive.")
    bounds, size = _validated_bounds(bounds)
    try:
        import numpy as np
        import rasterio
    except ImportError as error:
        raise SceneUnavailable("Event imagery requires Rasterio and NumPy. Install the notebook dependencies and relaunch.") from error

    errors = (OSError, ValueError, SceneUnavailable, rasterio.errors.RasterioError)
    if layer in RADAR_DIFF_LAYERS:
        return _render_radar_difference(layer, target_dates, bounds, size, anchor, tuple(periods), auto_dates, errors)
    prefer_clear = auto_dates and layer != "sar"
    options = (_auto_optical_groups(layer, target_dates, bounds, size, anchor, errors) if prefer_clear
               else _select_candidates(layer, target_dates, bounds, anchor, auto_dates))
    for groups in options:
        native_m = 30 if groups[0][0].collection == "landsat-c2-l2" else 20 if layer == "nbr" else 10
        grid = _grid(bounds, size, native_m)
        rendered = {}
        with ThreadPoolExecutor(max_workers=2) as pool, ThreadPoolExecutor(max_workers=4) as bands:
            def prepare(candidate, chosen_pol):
                key = candidate.item["id"], chosen_pol
                if key not in rendered:
                    try:
                        pixels, values = _raster(candidate, layer, grid, chosen_pol, bands)
                        coverage = np.count_nonzero(np.any(pixels, axis=0))/(grid.width*grid.height)
                        rendered[key] = (pixels, values) if coverage >= MIN_COVERAGE else None
                    except errors:
                        rendered[key] = None
                return rendered[key]

            for candidates, polarizations in _choose_pairs(groups, layer, prefer_clear):
                # Both panes always use the same SAR polarization for comparisons.
                chosen_pol = polarization or polarizations[0]
                if chosen_pol not in polarizations:
                    continue
                try:
                    futures = [pool.submit(prepare, candidate, chosen_pol) for candidate in candidates]
                    observations = [future.result() for future in futures]
                    if any(observation is None for observation in observations):
                        continue
                    records = {}
                    images = {}
                    for period, candidate, (pixels, _) in zip(periods, candidates, observations, strict=True):
                        records[period] = _metadata(candidate, grid, native_m, chosen_pol)
                        images[period] = _geotiff(pixels, grid)
                    if layer == "nbr" and len(candidates) == 2 and candidates[0].day < candidates[1].day:
                        change = _delta(observations[0][1], observations[1][1])
                        if np.any(change):
                            records["delta"] = {**records["b"], "pre_date": records["a"]["date"],
                                                "post_date": records["b"]["date"], "pre_source": records["a"]["source"],
                                                "post_source": records["b"]["source"]}
                            images["delta"] = _geotiff(change, grid)
                    same_orbit = layer != "sar" or len(candidates) == 1 or bool(candidates[0].orbit and candidates[0].orbit == candidates[1].orbit)
                    manifest = {"layer": layer, "bounds": list(bounds), "periods": records, "same_orbit": same_orbit}
                    if prefer_clear:
                        manifest["cloud_screening"] = ("unverified" if any(item.cloud_fraction is None for item in candidates)
                                                       else "low_cloud" if _cloud_rank(candidates)[0] == 0 else "best_available")
                    return manifest, images
                except errors:
                    continue
    raise SceneUnavailable("No usable scenes for this layer and period.")
