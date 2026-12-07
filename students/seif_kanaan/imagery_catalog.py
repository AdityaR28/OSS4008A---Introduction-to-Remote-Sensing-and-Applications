"""Imagery product names, archive limits and interpretation for the Python app."""
from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True)
class Product:
    title: str
    first_day: date
    reading: str
    gibs_id: str = ""


DEFAULT_IMAGERY = "viirs"
TRUE_COLOUR = (
    "In true colour, vegetation often appears green, water dark, and thick cloud or snow white. "
    "A grey or tan plume may be smoke. Check whether it obscures or follows features on the ground."
)
IMAGERY = {
    "viirs": Product("True Colour – Sharpest View (VIIRS NOAA-20)", date(2018, 1, 5), TRUE_COLOUR,
                     "VIIRS_NOAA20_CorrectedReflectance_TrueColor"),
    "terra": Product("True Colour – Morning Pass (MODIS Terra)", date(2000, 2, 24), TRUE_COLOUR,
                     "MODIS_Terra_CorrectedReflectance_TrueColor"),
    "aqua": Product("True Colour – Afternoon Pass (MODIS Aqua)", date(2002, 7, 3), TRUE_COLOUR,
                    "MODIS_Aqua_CorrectedReflectance_TrueColor"),
    "falsecolor": Product("Fire & Flood Detection – False Colour 7-2-1 (MODIS Terra)", date(2000, 2, 24),
                          "Green commonly indicates vegetation, dark tones can indicate water, and red-brown may indicate a burn scar. "
                          "Cyan can be snow, ice or high clouds. Use a second observation to check ambiguous colours.",
                          "MODIS_Terra_CorrectedReflectance_Bands721"),
    "hotspots": Product("Active Fire Hotspots – Thermal Anomalies (VIIRS)", date(2020, 1, 1),
                        "The marks show satellite-detected thermal anomalies. They may be associated with active fires or other heat sources. "
                        "Their locations are approximate and gaps can reflect coverage or smoke and cloud.",
                        "VIIRS_NOAA20_Thermal_Anomalies_375m_All"),
    "nbr": Product("Burn Severity – NBR / dNBR (Sentinel-2 / Landsat)", date(2013, 4, 11),
                   "NBR is (NIR − SWIR2) / (NIR + SWIR2). Lower NBR can indicate drier, bare or burned ground. "
                   "dNBR subtracts Period B NBR from Period A NBR on shared valid pixels. High positive change can indicate stronger burn effects if A is pre-fire. "
                   "The pale reference map shows through where water, obstructed pixels or missing imagery are masked. "
                   "Locally validated thresholds are needed to classify burn severity."),
    "ndwi": Product("Water Index – NDWI (Sentinel-2 / Landsat)", date(2013, 4, 11),
                    "NDWI is (Green − NIR) / (Green + NIR). Stronger blues indicate higher NDWI and possible open water. "
                    "Compare pre-event water and check for cloud, shadow and saturated soil."),
    "sar": Product("Cloud-Penetrating Radar – SAR (Sentinel-1)", date(2014, 10, 1),
                   "Radar backscatter comes from the selected Sentinel-1 polarization. Dark tones indicate weak returns, which can include smooth open water or radar shadow. "
                   "Rough water, buildings and vegetation can change that pattern."),
    "sar-vh-difference": Product("VH Backscatter Difference – Comparison − Baseline (Sentinel-1)", date(2014, 10, 1),
                                 "Subtracts baseline Sentinel-1 VH backscatter from the comparison acquisition on the same radar track (in dB, clipped at ±7 dB). "
                                 "Blue tones indicate backscatter decrease (such as smoother water or surface loss); red tones indicate increase (such as rougher debris or wet snow)."),
    "sar-vv-repeat": Product("Pre-event VV Repeat Difference – Baseline Check (Sentinel-1)", date(2014, 10, 1),
                             "Compares two Sentinel-1 VV passes acquired before the event on the same orbit to measure natural pre-event backscatter variation (clipped at ±7 dB)."),
    "ndsi": Product("Snow & Ice Cover – NDSI (MODIS Terra)", date(2000, 2, 24),
                    "The product uses NDSI to identify snow cover. Use the legend to separate snow detections, cloud and missing observations. "
                    "This product does not estimate snow depth.",
                    "MODIS_Terra_NDSI_Snow_Cover"),
    "ndvi": Product("Vegetation & Burn Recovery – Monthly NDVI (MODIS Terra)", date(2000, 3, 1),
                    "The monthly NDVI product shows vegetation greenness. Compare matching months across years to account for seasonal differences.",
                    "MODIS_Terra_L3_NDVI_Monthly"),
    "sentinel": Product("High-Res Optical – True Colour (Sentinel-2)", date(2015, 6, 23),
                        "Sentinel-2 true colour shows local features at nominal 10 m within the acquisition footprint. " + TRUE_COLOUR),
}

SCENE_LAYERS = frozenset(key for key, product in IMAGERY.items() if not product.gibs_id)
