"""Materialize building proximity GeoJSON and one 100 m vegetation review map."""
import argparse
import csv
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.patches import Circle, Rectangle
import numpy as np
from pyproj import Transformer
import rasterio
from rasterio.features import shapes
from rasterio.plot import plotting_extent
from rasterio.warp import transform_geom

from batch import SITES, write_json
from geo import GEOD, ring


def render(site, folder, detection):
    with (detection / f"{site}--baseline" / "buildings.csv").open() as stream:
        candidates = {int(row["id"]): row for row in csv.DictReader(stream)}
    with (folder / "building-proximity.csv").open() as stream:
        distances = list(csv.DictReader(stream))
    summary = {i: {} for i in candidates}
    for row in distances:
        entry = summary[int(row["candidate_id"])]
        suffix = str(round(float(row["cutoff"])*100))
        entry[f"ndvi_{suffix}_{row['radius_m']}m"] = row["status"]
        value = row["nearest_mapped_cell_in_buffer_m"]
        entry[f"ndvi_{suffix}_nearest_m"] = float(value) if value else None
    aoi = SITES[site]
    features, buffers = [], []
    for i, row in candidates.items():
        w,s,e,n = [float(row[k]) for k in ("west","south","east","north")]
        features.append({"type":"Feature","geometry":{"type":"Polygon","coordinates":[ring((w,s,e,n))]},
                         "properties":{"id":i,"confidence":float(row["confidence"]),**summary[i]}})
        lat,lon = (s+n)*.5,(w+e)*.5
        gx,gy,_ = GEOD.fwd(np.full(49,lon),np.full(49,lat),np.linspace(360,0,49),np.full(49,100.0))
        coords=list(zip(gx,gy))
        coords[-1]=coords[0]
        buffers.append({"type":"Feature","geometry":{"type":"Polygon","coordinates":[coords]},
                        "properties":{"id":i,"radius_m":100}})
    write_json(folder/"building-proximity.geojson",{"type":"FeatureCollection","features":features})
    write_json(folder/"candidate-buffers-100m.geojson",{"type":"FeatureCollection","features":buffers})
    with rasterio.open(folder/"ndvi-and-masks.tif") as source:
        grid=source.read(1,masked=True)
        vegetation=np.ma.filled(grid>=.4,False)
        boundaries=[
            {"type":"Feature","geometry":transform_geom(source.crs,"EPSG:4326",shape),
             "properties":{"cutoff":.4}} for shape,_ in shapes(vegetation.astype("uint8"),mask=vegetation,
                                                             transform=source.transform)
        ]
        write_json(folder/"vegetation-threshold-040.geojson",{"type":"FeatureCollection","features":boundaries})
        transformer=Transformer.from_crs(4326,source.crs,always_xy=True)
        left,bottom,right,top=transformer.transform_bounds(*aoi)
        fig,ax=plt.subplots(figsize=(7.2,6.2),layout="constrained")
        rendered=ax.imshow(grid,extent=plotting_extent(source),cmap="BrBG",vmin=-.25,vmax=.85)
        for i,row in candidates.items():
            w,s,e,n=[float(row[k]) for k in ("west","south","east","north")]
            x,y,x2,y2=transformer.transform_bounds(w,s,e,n)
            color={"near":"#1b2774","outside":"#d25938","unknown":"#696969"}[summary[i]["ndvi_40_100m"]]
            ax.add_patch(Rectangle((x,y),x2-x,y2-y,edgecolor=color,facecolor="none",linewidth=.65))
            ax.add_patch(Circle(((x+x2)/2,(y+y2)/2),100,edgecolor="#5f477f",facecolor="none",
                                alpha=.25,linewidth=.5))
        ax.add_patch(Rectangle((left,bottom),right-left,top-bottom,edgecolor="black",
                               facecolor="none",linestyle="--",linewidth=.8))
        ax.set(xlim=(left-115,right+115),ylim=(bottom-115,top+115),aspect="equal",xlabel="UTM easting (m)",
               ylabel="UTM northing (m)",title=site.replace("-"," ").title()+" · 100 m proximity at NDVI ≥ 0.40")
        fig.colorbar(rendered,ax=ax,label="Median NDVI",shrink=.75)
        fig.supxlabel("Blue: near · Orange: outside · Gray: unknown · Purple circles: 100 m map guides\nContains modified Copernicus Sentinel data (2025)",fontsize=8)
        fig.savefig(folder/"proximity-map.pdf")
        plt.close(fig)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("site",choices=SITES)
    parser.add_argument("site_outputs",type=Path)
    parser.add_argument("detections",type=Path)
    args=parser.parse_args()
    render(args.site,args.site_outputs,args.detections)
