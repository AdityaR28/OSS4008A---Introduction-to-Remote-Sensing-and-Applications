"""Optional notebook widget interface, using the shared detection backend."""

import asyncio
import html
import json
import math
import time
from collections import OrderedDict
from datetime import UTC, datetime
from pathlib import Path

import ee
import geemap
import ipywidgets as widgets
import numpy as np
from ipyleaflet import DrawControl, GeoJSON
from IPython.display import clear_output, display
from PIL import Image

from file_utils import checksum
from geometry import validate_bounds
from observation import (
    _cloud_probability_image,
    detect_raster,
    fetch_observation,
    geographic_results,
    save_detection,
)
from project_config import CONFIG, DEFAULT_BOUNDS, DEFAULT_LOCATION, PRESET_LABELS, PRESETS


def build_detection_app(project, model, device, metrics):
    """Return the Colab application; model and Earth Engine are caller-owned."""
    project = Path(project)
    Map = geemap.Map(center=[58, -96], zoom=3, ee_initialize=False, draw_ctrl=False, height="620px")
    Map.clear_layers()
    Map.add_basemap("Esri.WorldGrayCanvas")
    status, output = widgets.Output(), widgets.Output()
    fields = [
        widgets.FloatText(value=value, description=name, layout=widgets.Layout(width="240px"))
        for name, value in zip(["West:", "South:", "East:", "North:"], DEFAULT_BOUNDS)
    ]
    start = widgets.Text(value=CONFIG["dates"]["start"], description="From:")
    end = widgets.Text(value=CONFIG["dates"]["end_exclusive"], description="To (excl.):")
    threshold = widgets.FloatSlider(
        value=0.55, min=0.05, max=0.95, step=0.05, description="Confidence:"
    )
    selection_path = project / "results/threshold_selection.json"
    if selection_path.exists():
        threshold.value = float(json.loads(selection_path.read_text())["validation"]["threshold"])
    cloud_max = widgets.IntSlider(value=30, min=0, max=100, step=5, description="Cloud max %:")
    detect = widgets.Button(description="Detect ships", button_style="primary")
    preview = widgets.Button(description="Load imagery")
    canada = widgets.Button(description="Canada overview")
    default_example = widgets.Button(description=DEFAULT_LOCATION + " example")
    pick = widgets.ToggleButton(value=False, description="Pick area on map")
    auto = widgets.Checkbox(value=False, description="Detect after moving map (zoom 15+)")
    ports = widgets.Checkbox(value=True, description="Show port/marina references")
    count = widgets.HTML("<b>Ship detections:</b> not run")
    details = widgets.HTML("Click a predicted box to inspect its confidence.")
    summary = widgets.HTML(
        '<p class="sp-muted">Select an area or open a saved run to inspect ship predictions.</p>'
    )
    scene_info = widgets.HTML('<span class="sp-muted">No satellite scene selected</span>')

    def update_summary(features, metadata):
        scores = [float(item["properties"]["confidence"]) for item in features]
        bars = []
        for low, high in [(0, 0.6), (0.6, 0.8), (0.8, 1.000001)]:
            amount = sum(low <= score < high for score in scores)
            width = 100 * amount / max(len(scores), 1)
            bars.append(
                f'<div class="sp-bar-row"><span>{low:.0%}–{min(high, 1):.0%}</span>'
                f'<span class="sp-track"><i style="width:{width:.1f}%"></i></span><b>{amount}</b></div>'
            )
        mean = f"{np.mean(scores):.0%}" if scores else "—"
        summary.value = (
            f'<div class="sp-stats"><div><strong>{len(scores)}</strong><span>Predicted ships</span></div>'
            f"<div><strong>{mean}</strong><span>Mean confidence</span></div></div>"
            '<div class="sp-label">Prediction confidence</div>'
            + "".join(bars)
            + '<p class="sp-muted">Model scores describe predictions. Canadian accuracy requires independent labels.</p>'
        )
        scene_info.value = (
            f"<b>{html.escape(metadata['acquired_utc'][:10])}</b> · Sentinel-2 · 10 m"
            f" · threshold {metadata.get('threshold', threshold.value):.0%}"
        )

    state = {"last": None, "layers": [], "cache": OrderedDict(), "busy": False, "task": None}

    presets = {PRESET_LABELS[name]: bounds for name, bounds in PRESETS.items()}
    preset = widgets.Dropdown(options=["Choose area"] + list(presets), description="Region:")
    from national_data import read_map_references

    references = read_map_references(project)
    province = widgets.Dropdown(
        options=["All"] + sorted({r["province"] for r in references}), description="Province:"
    )
    subtype = widgets.Dropdown(
        options=["All"] + sorted({r["subtype"] for r in references}), description="Facility:"
    )
    search = widgets.Text(description="Port name:", placeholder="Search national references")
    port_select = widgets.Dropdown(options=[("Select a reference", "")], description="Reference:")
    reference_count = widgets.HTML()
    download = widgets.Dropdown(
        options=["GeoJSON", "CSV", "PNG", "Metadata"], description="Export:"
    )
    download_button = widgets.Button(description="Download current result", disabled=True)

    national_layer = GeoJSON(
        data={"type": "FeatureCollection", "features": []},
        name="National port/marina references",
        point_style={"radius": 4, "color": "#265f9e", "fillOpacity": 0.7},
    )
    Map.add_layer(national_layer)

    def update_references(*_):
        from national_data import filter_ports

        rows = filter_ports(references, province.value, subtype.value, search.value)
        reference_count.value = (
            (
                f"<b>References:</b> {len(rows):,} of {len(references):,}<br>"
                "Published facilities; coverage varies. Blue points are not detections."
            )
            if references
            else (
                "National inventory is not loaded. Run acquire_ports first and rebuild the dashboard."
            )
        )
        port_select.options = [("Select a reference", "")] + [
            (r["name"] + " | " + r["province"], r["reference_id"]) for r in rows
        ]
        national_layer.data = (
            {
                "type": "FeatureCollection",
                "features": [
                    {
                        "type": "Feature",
                        "geometry": {
                            "type": "Point",
                            "coordinates": [float(r["longitude"]), float(r["latitude"])],
                        },
                        "properties": {
                            "name": r["name"],
                            "province": r["province"],
                            "subtype": r["subtype"],
                            "provider": r.get("provider", ""),
                            "source_url": r.get("source_url", ""),
                            "record_type": r.get("record_type", "published reference"),
                            "validation_status": r.get("validation_status", ""),
                        },
                    }
                    for r in rows
                ],
            }
            if ports.value
            else {"type": "FeatureCollection", "features": []}
        )

    for widget in [province, subtype, search, ports]:
        widget.observe(update_references, names="value")
    update_references()

    def choose_preset(change):
        if change["new"] in presets:
            bounds = presets[change["new"]]
            for field, value in zip(fields, bounds):
                field.value = value
            Map.center = ((bounds[1] + bounds[3]) / 2, (bounds[0] + bounds[2]) / 2)
            Map.zoom = 14

    preset.observe(choose_preset, names="value")

    def choose_port(change):
        row = next((r for r in references if r["reference_id"] == change["new"]), None)
        if row:
            lat, lon = float(row["latitude"]), float(row["longitude"])
            dx = 0.009 / math.cos(math.radians(lat))
            for field, value in zip(fields, [lon - dx, lat - 0.009, lon + dx, lat + 0.009]):
                field.value = value
            Map.center, Map.zoom = (lat, lon), 14

    port_select.observe(choose_port, names="value")

    def clear_results():
        for layer in state["layers"]:
            if layer in Map.layers:
                Map.remove_layer(layer)
        state["layers"] = []
        state["last"] = None
        state.pop("output_stem", None)
        download_button.disabled = True
        count.value = "<b>Ship detections:</b> not run for current settings"
        details.value = "Click a predicted box to inspect its confidence."
        summary.value = '<p class="sp-muted">Run detection for this area to see the analysis.</p>'
        scene_info.value = '<span class="sp-muted">No result for current settings</span>'
        with output:
            clear_output(wait=False)

    def changed(_):
        if not state["busy"]:
            clear_results()

    for field in fields + [start, end, threshold, cloud_max]:
        field.observe(changed, names="value")

    def run(inference=True):
        if state["busy"]:
            return
        state["busy"] = True
        detect.disabled = preview.disabled = True
        clear_results()
        with status:
            clear_output(wait=True)
            print("Loading the selected satellite observation...")
        run_details.layout.display = ""
        try:
            if inference and model is None:
                raise ValueError(
                    "Restore the preserved checkpoint before Detect ships. References and saved results remain available."
                )
            bounds = validate_bounds([field.value for field in fields])
            key = (tuple(bounds), start.value, end.value, cloud_max.value)
            cache_hit = key in state["cache"]
            if not cache_hit:
                state["cache"][key] = fetch_observation(
                    bounds, start.value, end.value, cloud_max.value
                )
                if len(state["cache"]) > 4:
                    state["cache"].popitem(last=False)
            rgb, valid, transform, crs, source_metadata = state["cache"][key]
            metadata = dict(source_metadata)
            metadata["imagery_cache_hit"] = cache_hit
            map_started = time.perf_counter()
            west, south, east, north = bounds
            selection = GeoJSON(
                data={
                    "type": "Feature",
                    "properties": {},
                    "geometry": {
                        "type": "Polygon",
                        "coordinates": [
                            [
                                [west, south],
                                [east, south],
                                [east, north],
                                [west, north],
                                [west, south],
                            ]
                        ],
                    },
                },
                name="Selected area",
                style={"color": "#ff9900", "weight": 2, "fillOpacity": 0},
            )
            Map.add_layer(selection)
            state["layers"].append(selection)
            # Draw the same RGB pixels used by inference, not a different composite.
            # GeoTIFF pixel grid is projected; use geemap's EE visualization for
            # correctly placed context, and GeoJSON for exact detection geometry.
            raw = ee.Image(metadata["image_id"]).select(["B4", "B3", "B2"])
            low = ee.Image.constant(metadata["stretch_low"]).rename(["B4", "B3", "B2"])
            high = ee.Image.constant(metadata["stretch_high"]).rename(["B4", "B3", "B2"])
            cloud = ee.Image(_cloud_probability_image(metadata["image_id"]).first()).select(
                "probability"
            )
            rgb_valid = raw.mask().reduce(ee.Reducer.min()).And(raw.gt(0).reduce(ee.Reducer.max()))
            visible = (
                raw.subtract(low)
                .divide(high.subtract(low))
                .clamp(0, 1)
                .updateMask(rgb_valid.And(cloud.unmask(100).lt(65)))
                .clip(ee.Geometry.Rectangle(bounds))
            )
            Map.addLayer(visible, {"min": 0, "max": 1}, "Selected Sentinel-2 observation")
            state["layers"].append(Map.layers[-1])
            metadata["map_layer_setup_seconds"] = time.perf_counter() - map_started
            scene_info.value = (
                f"<b>{html.escape(metadata['acquired_utc'][:10])}</b> · Sentinel-2 · 10 m"
            )
            if inference:
                started = time.perf_counter()
                boxes, scores = detect_raster(model, device, rgb, valid, threshold.value)
                result = geographic_results(boxes, scores, transform, crs, metadata)
                metadata.update(
                    {
                        "threshold": threshold.value,
                        "detection_count": len(boxes),
                        "inference_seconds": time.perf_counter() - started,
                        "model": "Fine-tuned Faster R-CNN",
                        "test_ap50": metrics.get("ap_50"),
                        "canadian_accuracy_measured": False,
                        "run_utc": datetime.now(UTC).isoformat(),
                        "model_checkpoint_sha256": checksum(
                            project / "results/models/vessel_detector.pt", "sha256"
                        ),
                    }
                )
                layer = GeoJSON(
                    data=result,
                    name="Predicted ships",
                    style={
                        "color": "#ff3636",
                        "weight": 2,
                        "fillOpacity": 0.1,
                        "bubblingMouseEvents": False,
                    },
                )

                def clicked(**event):
                    feature = event.get("feature", {})
                    prop = feature.get("properties", event.get("properties", {}))
                    if "confidence" in prop:
                        details.value = (
                            f"Prediction #{prop['detection_id']} | ship | confidence {prop['confidence']:.3f}"
                            f" | acquired {metadata['acquired_utc']}"
                        )

                layer.on_click(clicked)
                Map.add_layer(layer)
                state["layers"].append(layer)
                state["last"] = (result, metadata)
                count.value = (
                    f"<b>Predicted ships:</b> {len(boxes)} | confidence ≥ {threshold.value:.2f}"
                )
                update_summary(result["features"], metadata)
                with output:
                    clear_output(wait=True)
                    saved_stem = save_detection(project, rgb, boxes, scores, result, metadata)
                    state["output_stem"] = saved_stem
                    download_button.disabled = False
                    with Image.open(project / "results" / f"{saved_stem}.png") as saved_preview:
                        saved_preview.thumbnail((600, 600))
                        display(saved_preview.copy())
            with status:
                clear_output(wait=True)
                print("Acquired:", metadata["acquired_utc"])
                print("Scene:", metadata["image_id"])
                print(
                    f"Clear coverage: {metadata['clear_pixel_fraction']:.0%} of available pixels."
                )
                skipped_count = len(metadata.get("skipped_scenes", []))
                if skipped_count:
                    print(f"Skipped {skipped_count} other scene(s) that failed quality checks.")
                print(
                    "10 m imagery. Results are experimental; Canadian accuracy is not yet validated."
                )
                if not inference:
                    print("Imagery loaded. Click Detect ships to run the model.")
            run_details.layout.display = "none"
        except Exception as error:
            run_details.layout.display = ""
            with status:
                clear_output(wait=True)
                # Do not print signed download URLs or credential-bearing errors.
                print(
                    str(error)
                    if isinstance(error, ValueError)
                    else "Request failed: "
                    + type(error).__name__
                    + ". Retry or choose another area."
                )
        finally:
            state["busy"] = False
            detect.disabled = preview.disabled = False

    def go_default(_):
        for field, value in zip(fields, DEFAULT_BOUNDS):
            field.value = value
        Map.center, Map.zoom = (44.628, -63.5625), 14

    draw = DrawControl(
        rectangle={"shapeOptions": {"color": "#ff9900"}},
        polygon={},
        polyline={},
        circle={},
        circlemarker={},
        marker={},
    )

    def drawn(_, action, geo_json):
        clear_results()
        if action == "deleted":
            return
        coords = np.asarray(geo_json["geometry"]["coordinates"][0])
        bounds = [coords[:, 0].min(), coords[:, 1].min(), coords[:, 0].max(), coords[:, 1].max()]
        for field, value in zip(fields, bounds):
            field.value = float(value)
        with status:
            clear_output(wait=True)
            print("Selection updated. Click Detect ships.")

    draw.on_draw(drawn)
    Map.add_control(draw)

    def map_clicked(**event):
        if event.get("type") != "click":
            return
        lat, lon = event["coordinates"]
        if not pick.value:
            details.value = f"Selected location | {lat:.5f}, {lon:.5f} | Enable Pick area on map to select a detection area."
            return
        if Map.zoom < 12:
            details.value = "Zoom to level 12 or closer, then click to select a detection area."
            return
        dx = 0.009 / math.cos(math.radians(lat))
        for field, value in zip(fields, [lon - dx, lat - 0.009, lon + dx, lat + 0.009]):
            field.value = value
        pick.value = False

    Map.on_interaction(map_clicked)

    def moved(_):
        if state["task"] and not state["task"].done():
            state["task"].cancel()
        if not auto.value or Map.zoom < 15 or state["busy"]:
            return

        async def after_pause():
            await asyncio.sleep(1.0)
            if not auto.value or Map.zoom < 15:
                return
            (south, west), (north, east) = Map.bounds
            for field, value in zip(fields, [west, south, east, north]):
                field.value = value
            run(True)

        state["task"] = asyncio.get_running_loop().create_task(after_pause())

    Map.observe(moved, names="bounds")
    detect.on_click(lambda _: run(True))
    preview.on_click(lambda _: run(False))
    canada.on_click(lambda _: (setattr(Map, "center", (58, -96)), setattr(Map, "zoom", 3)))
    default_example.on_click(go_default)

    def export_current(_):
        from google.colab import files

        suffix = {"GeoJSON": ".geojson", "CSV": ".csv", "PNG": ".png", "Metadata": ".json"}[
            download.value
        ]
        if state.get("output_stem"):
            files.download(str(project / "results" / (state["output_stem"] + suffix)))

    download_button.on_click(export_current)

    saved_paths = sorted((project / "results").glob("ships_*.geojson"))
    saved = widgets.Dropdown(
        options=[("Select saved prediction", "")] + [(p.stem, p.stem) for p in saved_paths],
        description="Saved run:",
    )

    def show_saved(change):
        if not change["new"]:
            return
        clear_results()
        stem = change["new"]
        data = json.loads((project / "results" / f"{stem}.geojson").read_text())
        metadata = json.loads((project / "results" / f"{stem}.json").read_text())
        layer = GeoJSON(
            data=data,
            name="Saved experimental predictions",
            style={
                "color": "#ff3636",
                "weight": 2,
                "fillOpacity": 0.1,
                "bubblingMouseEvents": False,
            },
        )

        def inspect_saved(**event):
            prop = event.get("feature", {}).get("properties", event.get("properties", {}))
            if "confidence" in prop:
                details.value = (
                    f"Archived prediction #{prop.get('detection_id', '')} | ship | "
                    f"confidence {prop['confidence']:.3f} | acquired {metadata['acquired_utc']}"
                )

        layer.on_click(inspect_saved)
        Map.add_layer(layer)
        state["layers"].append(layer)
        # Keep last=None: archived output must not masquerade as current-settings inference.
        state["output_stem"] = stem
        download_button.disabled = False
        count.value = f"<b>Saved predictions:</b> {len(data['features'])} | " + html.escape(
            metadata["acquired_utc"]
        )
        details.value = (
            "Archived run; dates, area and confidence come from its metadata, not current controls."
        )
        update_summary(data["features"], metadata)
        bounds = metadata.get("bounds_wgs84")
        if bounds:
            Map.center = ((bounds[1] + bounds[3]) / 2, (bounds[0] + bounds[2]) / 2)
            Map.zoom = 14
        with output:
            clear_output(wait=True)
            image_path = project / "results" / f"{stem}.png"
            if image_path.exists():
                with Image.open(image_path) as image:
                    image.thumbnail((700, 550))
                    display(image.copy())

    saved.observe(show_saved, names="value")
    for widget in [preset, province, subtype, search, port_select, start, end, saved, download]:
        widget.layout.width = "100%"
        widget.style.description_width = "90px"
    for field in fields:
        field.layout.width = "100%"
        field.style.description_width = "90px"
    for widget in [threshold, cloud_max]:
        widget.layout.width = "100%"
        widget.style.description_width = "90px"
    detect.button_style = "primary"
    detect.icon = "search"
    preview.icon = "image"
    download_button.icon = "download"
    canada.icon = "globe"
    default_example.icon = "map-marker"
    pick.layout.width = "100%"
    auto.layout.width = "100%"
    coordinate_toggle = widgets.ToggleButton(description="Area coordinates", icon="crosshairs")
    coordinate_fields = widgets.VBox(fields, layout=widgets.Layout(display="none"))
    coordinate_toggle.observe(
        lambda change: setattr(
            coordinate_fields.layout, "display", "" if change["new"] else "none"
        ),
        names="value",
    )
    coordinates = widgets.VBox([coordinate_toggle, coordinate_fields])
    analysis = widgets.VBox(
        [
            summary,
            preset,
            widgets.HTML('<div class="sp-label">Satellite observation</div>'),
            start,
            end,
            threshold,
            cloud_max,
            coordinates,
            widgets.HBox([preview, detect], layout=widgets.Layout(flex_flow="row wrap", gap="8px")),
            pick,
            auto,
        ],
        layout=widgets.Layout(gap="8px"),
    )
    places = widgets.VBox(
        [province, subtype, search, port_select, ports, reference_count],
        layout=widgets.Layout(gap="10px"),
    )
    exports = widgets.VBox(
        [
            saved,
            download,
            download_button,
            widgets.HTML(
                '<p class="sp-muted">Saved runs use their original acquisition date, area and confidence threshold.</p>'
            ),
            output,
        ],
        layout=widgets.Layout(gap="12px"),
    )
    tabs = widgets.ToggleButtons(options=["Analyse", "Ports", "Results"], value="Analyse")
    tabs.layout.width = "100%"
    tabs.style.button_width = "88px"
    sections = widgets.VBox([analysis])

    def switch_section(change):
        sections.children = (
            {"Analyse": analysis, "Ports": places, "Results": exports}[change["new"]],
        )

    tabs.observe(switch_section, names="value")
    sidebar = widgets.VBox(
        [widgets.HTML("<h3>Ship analysis</h3>"), tabs, sections],
        layout=widgets.Layout(
            width="330px", min_width="300px", max_height="710px", overflow="auto", padding="18px"
        ),
    )
    sidebar.add_class("sp-sidebar")
    scene_info.add_class("sp-scene")
    details.add_class("sp-details")
    run_details = widgets.VBox([count, status], layout=widgets.Layout(display="none"))
    main = widgets.VBox(
        [
            widgets.HBox(
                [canada, default_example], layout=widgets.Layout(gap="8px", flex_flow="row wrap")
            ),
            scene_info,
            Map,
            details,
            run_details,
        ],
        layout=widgets.Layout(flex="1 1 330px", min_width="300px", padding="14px", gap="10px"),
    )
    project_button = widgets.Button(
        description="Ships and ports",
        icon="ship",
        button_style="primary",
        layout=widgets.Layout(width="185px", height="42px"),
    )
    project_button.on_click(
        lambda _: (clear_results(), setattr(Map, "center", (58, -96)), setattr(Map, "zoom", 3))
    )
    footer = widgets.HBox(
        [widgets.HTML('<span class="sp-label">Project</span>'), project_button],
        layout=widgets.Layout(gap="16px", align_items="center", padding="12px 20px"),
    )
    footer.add_class("sp-footer")
    css = widgets.HTML("""<style>
    .sp-dashboard{background:#f2f5f6;border:1px solid #d4dfe2;border-radius:14px;
      color:#162f3c;font-family:Inter,Arial,sans-serif;overflow:hidden}
    .sp-dashboard h2,.sp-dashboard h3{color:#162f3c;margin:0}
    .sp-dashboard h2{font-size:24px;font-weight:650}
    .sp-dashboard h3{font-size:18px;margin-bottom:12px}
    .sp-sidebar{background:white;border-right:1px solid #dce5e8}
    .sp-dashboard .widget-tab>.p-TabBar .p-TabBar-tab.p-mod-current{border-bottom:3px solid #167a83}
    .sp-dashboard .widget-button.mod-primary{background:#126d79;color:white;border:0;border-radius:6px}
    .sp-dashboard .widget-button{border-radius:6px;min-height:32px}
    .sp-dashboard .widget-button,.sp-dashboard .widget-toggle-button{
      background:#e7eff1;color:#24414e;border:1px solid #d2dfe3}
    .sp-dashboard .widget-toggle-button.mod-active{background:#126d79;color:white}
    .sp-dashboard input,.sp-dashboard select{background:white!important;color:#24414e!important;border-color:#cbd9df!important}
    .sp-dashboard .widget-readout{color:#405b68!important}
    .sp-dashboard .widget-label{color:#405b68}
    .sp-dashboard .widget-html-content{line-height:1.5;color:#24414e}
    .sp-stats{display:grid;grid-template-columns:1fr 1fr;gap:12px;margin:8px 0 18px}
    .sp-stats>div{background:#edf5f5;border:1px solid #d6e6e7;border-radius:9px;padding:12px}
    .sp-stats strong{display:block;font-size:28px;line-height:1.2;color:#126d79}
    .sp-stats span{display:block;font-size:11px;color:#47616d;margin-top:6px}
    .sp-label{font-size:11px;letter-spacing:.08em;text-transform:uppercase;font-weight:700;color:#526e7a}
    .sp-muted{color:#58717b;font-size:12px}
    .sp-bar-row{display:grid;grid-template-columns:65px 1fr 20px;align-items:center;gap:9px;font-size:11px;margin:7px 0;color:#405b68}
    .sp-track{background:#e7eef0;border-radius:5px;overflow:hidden;height:7px}
    .sp-track i{display:block;background:#258b96;height:7px;border-radius:5px}
    .sp-scene{font-size:12px;color:#4d6672}
    .sp-details{background:white;border:1px solid #dce5e8;padding:9px;border-radius:6px;font-size:12px}
    .sp-footer{background:#e8eff1;border-top:1px solid #d3dfe3}
    .sp-dashboard .leaflet-container{border-radius:9px}
    </style>""")
    header = widgets.HBox(
        [
            widgets.HTML('<div class="sp-label">OSS4008A · Canada</div><h2>Ships and ports</h2>'),
            widgets.HTML(
                f'<span class="sp-muted">{"Model loaded" if model is not None else "Load demo files to enable AI"}'
                " · 10 m Sentinel-2</span>"
            ),
        ],
        layout=widgets.Layout(
            justify_content="space-between",
            align_items="center",
            padding="18px 22px",
            flex_flow="row wrap",
        ),
    )
    panel = widgets.VBox(
        [
            css,
            header,
            widgets.HBox(
                [sidebar, main], layout=widgets.Layout(width="100%", flex_flow="row wrap")
            ),
            footer,
        ],
        layout=widgets.Layout(width="100%", max_width="1400px"),
    )
    panel.add_class("sp-dashboard")
    return panel, {
        "map": Map,
        "run": run,
        "state": state,
        "fields": fields,
        "threshold": threshold,
        "go_default": go_default,
        "auto": auto,
        "draw_callback": drawn,
        "port_layer": national_layer,
        "ports": ports,
        "pick": pick,
        "details": details,
        "preset": preset,
        "province": province,
        "subtype": subtype,
        "search": search,
        "port_select": port_select,
        "national_layer": national_layer,
        "cloud_max": cloud_max,
        "saved": saved,
        "download_button": download_button,
        "summary": summary,
        "scene_info": scene_info,
        "project_button": project_button,
        "tabs": tabs,
    }
