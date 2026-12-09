"""Download public, windowed Sentinel-2 L2A COGs and run NDVI/WUI sensitivity."""
import argparse
import csv
from datetime import datetime, timezone
import io
import json
from math import ceil, floor
import os
from pathlib import Path
from time import monotonic
import warnings

import numpy as np
from pyproj import Transformer
import rasterio
from rasterio.transform import array_bounds, from_origin
from rasterio.windows import Window
from rasterio.warp import Resampling, reproject, transform_bounds
import requests

from batch import SITES, write_json
from geo import GEOD

ENDPOINT = "https://earth-search.aws.element84.com/v1"
DATES = "2025-06-01T00:00:00Z/2025-08-31T23:59:59Z"
CUTOFFS = (.2, .3, .4, .5)
RADII = (30, 50, 100, 200, 500)
RES = 10
PAD = 520
SENTINEL_SITES = ("kanata-core", "toronto", "north-gower", "muskoka")


def select_scenes(aoi):
    response = requests.get(f"{ENDPOINT}/search", params={
        "collections": "sentinel-2-l2a", "bbox": ",".join(map(str, aoi)),
        "datetime": DATES, "limit": 100,
    }, timeout=30)
    response.raise_for_status()
    features = response.json()["features"]
    scenes, days = [], set()
    for scene in sorted(features, key=lambda item: (item["properties"].get("eo:cloud_cover", 100), item["id"])):
        day = scene["properties"]["datetime"][:10]
        if day in days or not all(key in scene["assets"] for key in ("red", "nir", "scl", "visual", "green", "blue")):
            continue
        scenes.append(scene)
        days.add(day)
        if len(scenes) == 3:
            break
    if not scenes:
        raise ValueError("No qualifying catalog scenes.")
    return scenes


class RangeReader(io.RawIOBase):
    """Read COG blocks through Requests and the execution environment's trusted CA."""
    block_size = 512 * 1024

    def __init__(self, url):
        super().__init__()
        self.url = url
        self.position = 0
        self.blocks = {}
        response = requests.get(url, headers={"Range": "bytes=0-0"}, timeout=25)
        response.raise_for_status()
        if response.status_code != 206:
            raise ValueError("The Sentinel host did not honour byte ranges.")
        self.size = int(response.headers["Content-Range"].rsplit("/", 1)[1])

    def readable(self):
        return True

    def seekable(self):
        return True

    def tell(self):
        return self.position

    def seek(self, offset, whence=0):
        self.position = (0, self.position, self.size)[whence] + offset
        return self.position

    def read(self, size=-1):
        end = self.size if size < 0 else min(self.position+size, self.size)
        pieces = []
        while self.position < end:
            block = self.position // self.block_size
            start = block*self.block_size
            stop = min(start+self.block_size, self.size)
            if block not in self.blocks:
                response = requests.get(self.url, headers={"Range": f"bytes={start}-{stop-1}"}, timeout=25)
                response.raise_for_status()
                if response.status_code != 206 or len(response.content) != stop-start:
                    raise ValueError("Unexpected Sentinel byte-range response.")
                self.blocks[block] = response.content
            next_pos = min(end, stop)
            pieces.append(self.blocks[block][self.position-start:next_pos-start])
            self.position = next_pos
        return b"".join(pieces)


def read_asset(asset, crs, transform, shape):
    data = np.zeros(shape, dtype="float32")
    url = asset["href"]
    name = url.rsplit("/", 1)[-1]

    def opener(path, mode="rb"):
        if str(path).rsplit("/", 1)[-1] != name:
            raise FileNotFoundError(path)
        return RangeReader(url)

    with rasterio.open(name, opener=opener) as source:
        window = source.window(*transform_bounds(crs, source.crs, *array_bounds(*shape, transform)))
        left, top = max(0, floor(window.col_off)-2), max(0, floor(window.row_off)-2)
        right = min(source.width, ceil(window.col_off+window.width)+2)
        bottom = min(source.height, ceil(window.row_off+window.height)+2)
        if right > left and bottom > top:
            chip = Window(left, top, right-left, bottom-top)
            reproject(source.read(1,window=chip), data, src_transform=source.window_transform(chip),
                      src_crs=source.crs, src_nodata=0, dst_nodata=0, dst_transform=transform,
                      dst_crs=crs, resampling=Resampling.nearest)
    if asset.get("raster:bands"):
        band = asset["raster:bands"][0]
        data = np.where(data != 0, data*band.get("scale", 1) + band.get("offset", 0), np.nan)
    return data


def sample(site):
    aoi = SITES[site]
    zone = floor((((aoi[0]+aoi[2])/2)+180)/6)+1
    crs = f"EPSG:{32600+zone}"
    w, s, e, n = transform_bounds("EPSG:4326", crs, *aoi)
    x0, y1 = floor((w-PAD)/RES)*RES, ceil((n+PAD)/RES)*RES
    shape = (ceil((y1-s+PAD)/RES), ceil((e+PAD-x0)/RES))
    transform = from_origin(x0, y1, RES, RES)
    scene_meta, observations, colors = [], [], []
    for scene in select_scenes(aoi):
        assets = scene["assets"]
        r, nir, scl, g, b = [read_asset(assets[key], crs, transform, shape)
                             for key in ("red", "nir", "scl", "green", "blue")]
        usable = np.isin(scl, [4, 5, 6]) & (nir >= 0) & (r >= 0) & ((nir+r) > 0)
        ndvi = np.full(shape, np.nan, dtype="float32")
        np.divide(nir-r, nir+r, out=ndvi, where=usable)
        observations.append(ndvi)
        colors.append(np.stack([np.where(usable, channel, np.nan) for channel in (r,g,b)]))
        print(site, "read", scene["id"], flush=True)
        scene_meta.append({
            "id": scene["id"], "timestamp": scene["properties"]["datetime"],
            "tile_cloud_pct": scene["properties"].get("eo:cloud_cover"),
            "item": f"{ENDPOINT}/collections/sentinel-2-l2a/items/{scene['id']}",
            "assets": {key: assets[key]["href"] for key in ("red","nir","scl","green","blue")},
        })
    with warnings.catch_warnings():
        warnings.filterwarnings("ignore", message="All-NaN slice encountered")
        grid = np.nanmedian(observations, axis=0)
        rgb = np.nanmedian(colors, axis=0)
    yy, xx = np.indices(shape)
    lon, lat = Transformer.from_crs(crs, 4326, always_xy=True).transform(x0+(xx+.5)*RES, y1-(yy+.5)*RES)
    inside = (lon >= aoi[0]) & (lat >= aoi[1]) & (lon <= aoi[2]) & (lat <= aoi[3])
    valid = inside & np.isfinite(grid)
    if not valid.any():
        raise ValueError("All target cells were masked in the selected scenes.")
    return grid, rgb, lon, lat, inside, valid, crs, transform, scene_meta


def proximity(grid, lon, lat, boxes, threshold):
    finite = np.isfinite(grid)
    vegetation = finite & (grid >= threshold)
    rows = []
    for index, box in enumerate(boxes, 1):
        w,s,e,n = box
        cx, cy = (w+e)*.5, (s+n)*.5
        _,_,distance = GEOD.inv(np.full(lon.size,cx),np.full(lat.size,cy),lon.ravel(),lat.ravel())
        distance = distance.reshape(grid.shape)
        nearest = float(distance[vegetation].min()) if vegetation.any() else None
        for radius in RADII:
            near = nearest is not None and nearest <= radius
            covered = (distance <= radius).any() and finite[distance <= radius].all()
            rows.append((index, threshold, radius, round(nearest, 2) if nearest is not None else None,
                         "near" if near else "outside" if covered else "unknown"))
    return rows


def process(site, detection, output):
    import matplotlib.pyplot as plt

    started = monotonic()
    (grid, rgb, lon, lat, inside, valid, crs, transform, scenes) = sample(site)
    folder = output / site
    folder.mkdir()
    with (detection / f"{site}--baseline" / "buildings.csv").open() as f:
        boxes = [tuple(float(row[k]) for k in ("west","south","east","north")) for row in csv.DictReader(f)]
    cells = grid[valid]
    counts = []
    with (folder/"building-proximity.csv").open("w", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(["candidate_id", "cutoff", "radius_m", "nearest_mapped_cell_in_buffer_m", "status"])
        for threshold in CUTOFFS:
            rows = proximity(grid, lon, lat, boxes, threshold)
            writer.writerows(rows)
            near_counts = []
            for radius in RADII:
                statuses = [row[-1] for row in rows if row[2] == radius]
                near = statuses.count("near")
                near_counts.append(near)
                counts.append(dict(cutoff=threshold, radius_m=radius, near=near, unknown=statuses.count("unknown"),
                                   total=len(boxes), fraction_near=near/len(boxes) if boxes else None))
            assert near_counts == sorted(near_counts)
    matrix = np.stack([grid, *[np.where(np.isfinite(grid), (grid>=t).astype(float), np.nan) for t in CUTOFFS]])
    with rasterio.open(folder/"ndvi-and-masks.tif","w",driver="GTiff",width=grid.shape[1],height=grid.shape[0],
                       count=len(matrix),dtype="float32",crs=crs,transform=transform,
                       nodata=-9999,compress="deflate") as raster:
        raster.write(np.where(np.isfinite(matrix),matrix,-9999).astype("float32"))
        for i, name in enumerate(["NDVI", *[f"NDVI ≥ {t:.1f}" for t in CUTOFFS]],1):
            raster.set_band_description(i,name)
    rr,cc = np.where(inside)
    window = np.s_[rr.min():rr.max()+1, cc.min():cc.max()+1]
    fig, ax = plt.subplots(2,2,figsize=(9,7),layout="constrained")
    ax[0,0].imshow(np.nan_to_num(np.moveaxis(np.clip(rgb[:,window[0],window[1]]/.32,0,1),0,-1))**.75)
    ax[0,0].set_title("Cloud-screened Sentinel-2 RGB")
    image = ax[0,1].imshow(grid[window],vmin=-.3,vmax=.85,cmap="BrBG")
    fig.colorbar(image,ax=ax[0,1],label="NDVI",shrink=.75)
    ax[0,1].set_title("Continuous median NDVI")
    for panel in ax[0]:
        panel.set_axis_off()
    ax[1,0].hist(cells,bins=np.linspace(-1,1,31),color="#147b70")
    ax[1,0].set(xlabel="NDVI",ylabel="Valid AOI cells",title="Within-selection NDVI distribution")
    for threshold in CUTOFFS:
        slice_ = [row for row in counts if row["cutoff"]==threshold]
        ax[1,1].plot(RADII,[row["near"] for row in slice_],marker="o",label=f"≥ {threshold:.1f}")
    ax[1,1].set(xlabel="Proximity radius (m)",ylabel="Near candidates",title="Experimental proximity sensitivity")
    ax[1,1].legend(title="NDVI cutoff",fontsize=8)
    fig.suptitle(site.replace("-"," ").title()+" · Copernicus Sentinel-2 L2A",fontweight="bold")
    fig.savefig(folder/"sensitivity.png",dpi=220)
    fig.savefig(folder/"sensitivity.pdf")
    plt.close(fig)
    return dict(site=site,status="complete",aoi=SITES[site],catalog=ENDPOINT,search_window=DATES,scenes=scenes,
                crs=crs,pixel_m=RES,valid_cells=int(valid.sum()),aoi_cells=int(inside.sum()),
                observed_fraction=float(valid.sum()/inside.sum()),mean_ndvi=float(cells.mean()),
                median_ndvi=float(np.median(cells)),
                vegetation_fraction_of_valid={str(t):float((cells>=t).mean()) for t in CUTOFFS},
                building_source=f"{site}--baseline",proximity=counts,runtime_s=round(monotonic()-started,2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("detections",type=Path)
    parser.add_argument("output",type=Path)
    parser.add_argument("--site", action="append", choices=SENTINEL_SITES)
    args=parser.parse_args()
    args.output.mkdir(parents=True,exist_ok=False)
    results=[]
    for site in args.site or SENTINEL_SITES:
        start = datetime.now(timezone.utc).isoformat()
        try:
            with rasterio.Env(GDAL_HTTP_TIMEOUT="15",GDAL_HTTP_MAX_RETRY="1",GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", GDAL_HTTP_CAINFO=os.environ.get("REQUESTS_CA_BUNDLE", requests.certs.where())):
                row=process(site,args.detections,args.output)
        except (ValueError,OSError,RuntimeError, requests.RequestException) as exc:
            row=dict(site=site,status="failed",error=str(exc))
        results.append({**row,"started":start})
        write_json(args.output/"manifest.json",results)
        print(site,row["status"],row.get("error",""),flush=True)
