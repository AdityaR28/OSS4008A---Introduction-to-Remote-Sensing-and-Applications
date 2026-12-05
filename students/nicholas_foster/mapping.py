




import ee
import folium
from datetime import date

# ------------------------------------------------------------
# 1. CROP CLASSIFICATIONS AND COLOURS
# ------------------------------------------------------------

crop_classes = {
    "Pasture and Forages": ([122], "#ffcc33"),
    "Cereals": ([132], "#660000"),
    "Barley": ([133], "#dae31d"),
    "Other Grains": ([134, 135, 136, 137, 138, 139], "#99cc00"),
    "Wheat": ([140, 145, 146], "#a7b34d"),
    "Corn": ([147], "#ffff99"),
    "Oilseeds": ([150], "#5ea263"),
    "Canola": ([153], "#d6ff70"),
    "Flaxseed": ([154], "#8c8cff"),
    "Mustard": ([155], "#d6cc00"),
    "Sunflower": ([157], "#315491"),
    "Soybeans": ([158], "#cc9933"),
    "Pulses": ([160], "#896e43"),
    "Peas": ([162], "#8f6c3d"),
    "Chickpeas": ([163], "#b6a472"),
    "Beans": ([167, 168], "#82654a"),
    "Lentils": ([174], "#b85900"),
    "Vegetables": ([175], "#b74b15"),
    "Tomatoes": ([176], "#ff8a8a"),
    "Potatoes": ([177], "#ffcccc"),
    "Other Vegetables": ([178, 179], "#ffccff"),
    "Fruits": ([180], "#dc5424"),
    "Berries": ([181, 182, 183, 185], "#d05a30"),
    "Orchards": ([188], "#ff6666"),
    "Vineyards": ([190], "#7442bd"),

    "Other Crops": (
        [191, 192, 193, 194, 195, 196, 197, 198, 199],
        "#749a66"
    )
}


# ------------------------------------------------------------
# 2. CANADA BOUNDARY
# ------------------------------------------------------------

def get_canada():

    canada = (
        ee.FeatureCollection('USDOS/LSIB_SIMPLE/2017')
        .filter(ee.Filter.eq('country_na', 'Canada'))
    )

    return canada


# ------------------------------------------------------------
# 3. LOAD AAFC INVENTORY
# ------------------------------------------------------------

def get_crop_image(year):

    dataset = ee.ImageCollection('AAFC/ACI')

    start_date = f'{year}-01-01'
    end_date = f'{year + 1}-01-01'

    images = dataset.filterDate(start_date, end_date)

    if images.size().getInfo() == 0:
        raise ValueError(
            f"No crop inventory available for {year}"
        )

    image = ee.Image(images.first())

    band_name = image.bandNames().getInfo()[0]

    return image, band_name


# ------------------------------------------------------------
# 4. CREATE MAP
# ------------------------------------------------------------

def create_crop_map(year, selected_classes):

    # Load inventory
    crop_image, band_name = get_crop_image(year)

    selected_crop = crop_image.select(band_name)

    # Canada boundary
    canada = get_canada()

    # Create map
    m = folium.Map(
        location=[56, -96],
        zoom_start=3,
        tiles=None
    )

    # --------------------------------------------------------
    # SATELLITE BASEMAP
    # --------------------------------------------------------

    folium.TileLayer(
        tiles='https://mt1.google.com/vt/lyrs=y&x={x}&y={y}&z={z}',
        attr='Google',
        name='Satellite',
        overlay=False,
        control=True
    ).add_to(m)

    # --------------------------------------------------------
    # CANADA-ONLY BACKGROUND
    # --------------------------------------------------------

    world = ee.Geometry.Rectangle(
        [-180, -85, 180, 85],
        None,
        False
    )

    canada_raster = (
        ee.Image(0)
        .byte()
        .paint(canada, 1)
    )

    outside_canada = (
        ee.Image.constant(1)
        .where(canada_raster.eq(1), 0)
        .clip(world)
        .selfMask()
    )

    white_background = outside_canada.visualize(
        min=0,
        max=1,
        palette=['#f2f2f2']
    )

    outside_map = white_background.getMapId()

    folium.TileLayer(
        tiles=outside_map['tile_fetcher'].url_format,
        attr='Google Earth Engine',
        name='Outside Canada',
        overlay=True,
        control=False
    ).add_to(m)

    # --------------------------------------------------------
    # 5. ADD SELECTED CROP CLASSIFICATIONS
    # --------------------------------------------------------

    # Each classification becomes its own map layer.

    for selected_class in selected_classes:

        if not selected_class:
            continue

        # ----------------------------------------------------
        # ALL CLASSES
        # ----------------------------------------------------

        if selected_class == "All Classes":

                  class_ids = []
                  colours = []

                  for ids, colour in crop_classes.values():

                      for class_id in ids:

                          class_ids.append(class_id)
                          colours.append(colour)

                  # Create sequential values for each crop code
                  remap_values = list(range(len(class_ids)))

                  display_image = (
                      selected_crop
                      .remap(
                          class_ids,
                          remap_values
                      )
                      .selfMask()
                      .visualize(
                          min=0,
                          max=len(class_ids) - 1,
                          palette=colours
                      )
                  )

        # ----------------------------------------------------
        # INDIVIDUAL CLASSIFICATION
        # ----------------------------------------------------

        else:

            if selected_class not in crop_classes:
                continue

            class_ids, colour = crop_classes[selected_class]

            display_image = (
                selected_crop
                .remap(
                    class_ids,
                    [1] * len(class_ids)
                )
                .selfMask()
                .visualize(
                    min=0,
                    max=1,
                    palette=[colour]
                )
            )

        # ----------------------------------------------------
        # CREATE EARTH ENGINE TILE LAYER
        # ----------------------------------------------------

        crop_map_id = display_image.getMapId()

        folium.TileLayer(
            tiles=crop_map_id['tile_fetcher'].url_format,
            attr='Google Earth Engine',
            name=selected_class,
            overlay=True,
            control=True,
            show=True,
            opacity=0.85
        ).add_to(m)

    # --------------------------------------------------------
    # 6. MAP LAYER CONTROLS
    # --------------------------------------------------------

   # folium.LayerControl(
      #  collapsed=False
  #  ).add_to(m)

    return m


def add_drought_layer(m, year):

    # Full-year date range
    start_date = f"{year}-01-01"
    end_date = f"{year + 1}-01-01"

    # Retrieve all drought images for the year
    cdo_ic = ee.ImageCollection(
        'projects/climate-engine-pro/assets/ce-aafc-cdo-monthly'
    ).filterDate(start_date, end_date)

    # Check whether data exists
    if cdo_ic.size().getInfo() == 0:
        print(f"No drought data available for {year}")
        return m

    # Annual maximum drought severity composite
    drought_image = (
        cdo_ic
        .select('drought_outlook_class')
        .max()
    )

    # Drought visualization
    cdo_palette = [
        '#ffffff',
        '#4a7733',
        '#dfb73d',
        '#b6a083',
        '#775412',
        '#c24d1b'
    ]

    cdo_vis = {
        'min': 0,
        'max': 4,
        'palette': cdo_palette
    }

    # Generate map tiles
    map_id = drought_image.getMapId(cdo_vis)

    # Add annual drought layer
    folium.TileLayer(
        tiles=map_id['tile_fetcher'].url_format,
        attr='Google Earth Engine',
        name=f'Annual Drought Composite - {year}',
        overlay=True,
        control=True,
        show=True,
        opacity=0.4
    ).add_to(m)

    return m

