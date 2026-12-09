"""Cross-tabulate valid 2025 NDVI pixels against ESA WorldCover 2021 classes."""
import argparse
from math import floor
from pathlib import Path

import numpy as np
from pyproj import Transformer
import rasterio

from batch import write_json
from sentinel import CUTOFFS, SENTINEL_SITES, SITES, read_asset

ROOT = "https://esa-worldcover.s3.eu-central-1.amazonaws.com/v200/2021/map"
VEGETATED_CLASSES = [10,20,30,40,90,95,100]


def compare(site, directory):
    w,s,e,n=SITES[site]
    lat,lon=floor((s+n)/6)*3,floor((w+e)/6)*3
    tile=f"{'N' if lat>=0 else 'S'}{abs(lat):02}{'E' if lon>=0 else 'W'}{abs(lon):03}"
    url=f"{ROOT}/ESA_WorldCover_10m_2021_v200_{tile}_Map.tif"
    with rasterio.open(directory/site/"ndvi-and-masks.tif") as raster:
        ndvi = raster.read(1,masked=True)
        cover = read_asset({"href":url},raster.crs,raster.transform,ndvi.shape)
        rr,cc=np.indices(ndvi.shape)
        x,y=raster.transform*(cc+.5,rr+.5)
        xs,ys=Transformer.from_crs(raster.crs,4326,always_xy=True).transform(x,y)
    aoi=(xs>=w)&(xs<=e)&(ys>=s)&(ys<=n)
    common=aoi&~np.ma.getmaskarray(ndvi)&(cover>0)
    if not common.any():
        raise ValueError("No jointly valid pixels.")
    vegetation=np.isin(cover[common],VEGETATED_CLASSES)
    pixels=ndvi.data[common]
    classes, counts=np.unique(cover[common].astype(int),return_counts=True)
    return dict(site=site,source=url,valid_pair_count=int(common.sum()),
                class_counts=dict(zip(classes.tolist(),counts.tolist())),
                comparison=[dict(cutoff=cutoff, both=int((vegetation&(pixels>=cutoff)).sum()),
                                 ndvi_only=int((~vegetation&(pixels>=cutoff)).sum()),
                                 worldcover_only=int((vegetation&(pixels<cutoff)).sum()),
                                 neither=int((~vegetation&(pixels<cutoff)).sum())) for cutoff in CUTOFFS])


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sentinel_directory",type=Path)
    args=parser.parse_args()
    metrics=[]
    for site in SENTINEL_SITES:
        try:
            row=compare(site,args.sentinel_directory)
        except (OSError, ValueError, RuntimeError) as exc:
            row=dict(site=site,error=str(exc))
        metrics.append(row)
        write_json(args.sentinel_directory/"worldcover-agreement.json",metrics)
        print(site,row.get("valid_pair_count",row.get("error")),flush=True)
