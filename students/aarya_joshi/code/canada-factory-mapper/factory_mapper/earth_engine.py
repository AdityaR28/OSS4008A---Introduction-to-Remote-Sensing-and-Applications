"""Optional Sentinel-2 integration. Requires an authorized Earth Engine project.

Authenticated imagery retrieval was exercised in Colab on November 23 and
December 7. Each new runtime still requires its own authorized account/project.
"""


def initialize(project, authenticate=False):
    import ee
    if not project or project == "YOUR_EARTH_ENGINE_PROJECT_ID":
        raise ValueError("Supply your registered Earth Engine Google Cloud project ID.")
    if authenticate:
        ee.Authenticate()
    ee.Initialize(project=project)


def composite(config, bbox=None):
    """Build a summer RGB surface-reflectance composite with SCL masking."""
    import ee
    settings = config["imagery"]
    region = ee.Geometry.Rectangle(bbox or config["pilot_bbox"], geodesic=False)

    def mask(image):
        scl = image.select("SCL")
        # Reject missing/defective, shadow, unclassified, cloud, cirrus, and snow.
        keep = scl.neq(0)
        for value in [1, 3, 7, 8, 9, 10, 11]:
            keep = keep.And(scl.neq(value))
        return image.select(["B4", "B3", "B2"]).updateMask(keep).multiply(0.0001)

    collection = (ee.ImageCollection(settings["collection"])
                  .filterBounds(region).filterDate(settings["start"], settings["end"])
                  .filter(ee.Filter.lte("CLOUDY_PIXEL_PERCENTAGE", settings["max_scene_cloud_percent"])))
    count = collection.size().getInfo()
    if not count:
        raise ValueError("No scenes match the area and dates; adjust config.json.")
    return collection.map(mask).median().clip(region), region, count


def add_rgb_layer(map_object, image):
    """Add authenticated, temporary Earth Engine tiles to a folium map."""
    import folium
    tile = image.getMapId({"bands": ["B4", "B3", "B2"], "min": 0, "max": 0.3})
    folium.TileLayer(tiles=tile["tile_fetcher"].url_format, name="Sentinel-2 summer RGB",
                     attr="Contains modified Copernicus Sentinel data (2024)",
                     overlay=True, control=True).add_to(map_object)


def export_pilot_tile(config, tile_request, folder="OSS4008A_factory_tiles"):
    """Start a GeoTIFF export to the user's Drive after an explicit function call."""
    import ee
    image, region, count = composite(config, tile_request["bbox_wgs84"])
    task = ee.batch.Export.image.toDrive(
        image=image, description=tile_request["tile_id"], folder=folder,
        fileNamePrefix=tile_request["tile_id"], region=region,
        scale=config["imagery"]["scale_m"], crs="EPSG:32617", maxPixels=1e7,
        fileFormat="GeoTIFF",
    )
    task.start()
    return {"task_id": task.id, "scene_count": count, "tile_id": tile_request["tile_id"]}


def verify_pilot_preview(config, tile_request, output_dir):
    """Download one bounded RGB preview and save evidence without temporary URLs.

    Run only after authentication. This checks imagery retrieval, not annotation
    quality, target visibility, detector accuracy, or a training-ready raster.
    """
    from datetime import datetime, timezone
    import hashlib
    from pathlib import Path
    from urllib.request import urlopen
    from .pipeline import write_json

    image, region, count = composite(config, tile_request["bbox_wgs84"])
    url = image.visualize(bands=["B4", "B3", "B2"], min=0, max=0.3).getThumbURL({
        "region": region, "dimensions": 200, "format": "png", "crs": "EPSG:4326"})
    with urlopen(url, timeout=90) as response:
        raw = response.read()
    if not raw.startswith(b"\x89PNG\r\n\x1a\n"):
        raise ValueError("Earth Engine returned an unexpected preview format.")
    destination = Path(output_dir)
    destination.mkdir(parents=True, exist_ok=True)
    preview = destination / (tile_request["tile_id"] + "_preview.png")
    preview.write_bytes(raw)
    evidence = {
        "imagery_retrieval_verified": True, "verified_at_utc": datetime.now(timezone.utc).isoformat(),
        "facility_id": tile_request["facility_id"], "collection": config["imagery"]["collection"],
        "dates": [config["imagery"]["start"], config["imagery"]["end"]],
        "scene_count_before_pixel_masking": count, "bbox_wgs84": tile_request["bbox_wgs84"],
        "preview_file": preview.name, "preview_sha256": hashlib.sha256(raw).hexdigest(),
        "native_rgb_resolution_m": 10, "preview_is_training_ready": False,
        "target_visibility_manually_verified": False, "model_trained": False,
        "attribution": "Contains modified Copernicus Sentinel data (2024)",
    }
    write_json(destination / "earth_engine_verification.json", evidence)
    return preview, evidence


def inference_raster(config, bbox):
    """One bounded north-up EPSG:4326 RGB/alpha raster, with exact pixel bounds.

    Return bytes and provenance only; authenticated temporary URLs never persist.
    This is a visual RGB composite, not a multispectral training-ready GeoTIFF.
    """
    from datetime import datetime, timezone
    from io import BytesIO
    import hashlib
    import math
    from urllib.request import urlopen
    from PIL import Image
    from .detector import validate_bbox
    bbox=validate_bbox(bbox)
    west,south,east,north=bbox
    # Native 10 m sampling; do not create apparently high-resolution pixels.
    height=max(32,min(768,round((north-south)*111320/10)))
    width=max(32,min(768,round((east-west)*111320*math.cos(math.radians((north+south)/2))/10)))
    image,region,count=composite(config,bbox)
    request={'region':region,'dimensions':f'{width}x{height}',
             'format':'png','crs':'EPSG:4326'}
    url=image.visualize(bands=['B4','B3','B2'],min=0,max=.3).getThumbURL(request)
    with urlopen(url,timeout=90) as response:
        raw=response.read(8_000_001)
    if len(raw)>8_000_000 or not raw.startswith(b'\x89PNG\r\n\x1a\n'):
        raise ValueError('GEE returned an invalid or oversized image.')
    with Image.open(BytesIO(raw)) as source:
        rgba=source.convert('RGBA')
    alpha=rgba.getchannel('A')
    valid_fraction=sum(v>0 for v in alpha.getdata())/(rgba.width*rgba.height)
    if valid_fraction<.8:
        raise ValueError('More than 20% of this composite is masked. Change the area/dates before inference.')
    provenance={'source':'Google Earth Engine','collection':config['imagery']['collection'],
                'dates':[config['imagery']['start'],config['imagery']['end']],
                'bbox_wgs84':bbox,'crs':'EPSG:4326','width':rgba.width,'height':rgba.height,
                'native_resolution_m':10,'valid_pixel_fraction':valid_fraction,
                'scene_count':count,'sha256':hashlib.sha256(raw).hexdigest(),
                'retrieved_at_utc':datetime.now(timezone.utc).isoformat(),
                'attribution':'Contains modified Copernicus Sentinel data (2024)'}
    return rgba.convert('RGB'),raw,provenance
