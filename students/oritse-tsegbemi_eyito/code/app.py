"""Shared Ships and Ports dashboard. Launch with streamlit run code/app.py."""

import base64
import html
import json
import logging
import math
import os
import re
import traceback
from datetime import date, timedelta
from pathlib import Path

import folium
import streamlit as st
from folium.plugins import Draw, MarkerCluster
from streamlit_folium import st_folium

from ships_ports import (
    CONFIG,
    DEFAULT_LOCATION,
    PRESETS,
    PROVINCES,
    ChatUnavailable,
    ask_assistant,
    drawing_bounds,
    filter_ports,
    finish_assistant_request,
    load_model,
    map_overlay,
    read_map_references,
    result_context,
    run_live,
    validate_selection,
)

PROJECT = Path(__file__).resolve().parents[1]
st.set_page_config(page_title="Ships and ports in Canada", page_icon="⚓", layout="wide")


def setting(name, default=""):
    value = os.environ.get(name)
    if value is not None:
        return value
    try:
        return st.secrets.get(name, default)
    except (FileNotFoundError, KeyError):
        return default


@st.cache_data
def references():
    return read_map_references(PROJECT)


@st.cache_resource
def detector():
    return load_model(PROJECT)


@st.cache_data
def preview_overlay(stem, image, metadata, brightness, contrast, sharpen):
    return map_overlay({"files": {"png": image, "image_png": image}, "metadata": metadata},
                       brightness, contrast, sharpen)


def clear_chat():
    st.session_state.messages = []
    st.session_state.pop("chat_model", None)


def assistant_context():
    matching = filter_ports(references(), st.session_state.province,
                            st.session_state.facility, st.session_state.port_query)
    context = result_context(
        st.session_state.result,
        len(matching),
        st.session_state.province,
        st.session_state.port_query,
        st.session_state.selection,
    )
    first, last = st.session_state.analysis_dates
    context["analysis_settings"] = {
        "start": first.isoformat(), "end_inclusive": last.isoformat(),
        "confidence": st.session_state.analysis_confidence,
        "cloud_max": st.session_state.analysis_clouds,
    }
    context["display_settings"] = {key: st.session_state[key] for key in
        ["image_brightness", "image_contrast", "image_sharpen", "layer_facilities",
         "layer_predictions", "layer_imagery", "layer_labels"]}
    context["matching_facilities"] = [
        {key: row[key] for key in ["reference_id", "name", "province"]} for row in matching[:20]
    ]
    return context


def run_assistant_analysis(state):
    """Use host-owned credentials and the same pipeline as the manual form."""
    secret = setting("EE_SERVICE_ACCOUNT_JSON")
    if not secret and os.environ.get("ALLOW_COLAB_AUTH") != "1":
        raise ValueError("Live analysis is awaiting the host's Earth Engine connection")
    model, device = detector()
    first, last = state["analysis_dates"]
    return run_live(
        PROJECT, model, device, state["selection"], first.isoformat(),
        (last + timedelta(days=1)).isoformat(), state["analysis_confidence"],
        state["analysis_clouds"], setting("EE_PROJECT", "fluent-edition-509318-a6"), secret,
    )


if "result" not in st.session_state:
    st.session_state.update(
        result=None,
        selection=PRESETS[DEFAULT_LOCATION].copy(),
        map_revision=0,
        map_center=None,
        drawing_signature=None,
        messages=[],
        province="All",
        port_query="",
        facility="All",
        preset=DEFAULT_LOCATION,
    )

# Initialize new controls for both fresh and existing browser sessions.
for name, default in {
    "analysis_dates": (date.fromisoformat(CONFIG["dates"]["start"]),
                       date.fromisoformat(CONFIG["dates"]["end_exclusive"]) - timedelta(days=1)),
    "analysis_confidence": 0.55, "analysis_clouds": 30,
    "image_brightness": 1.0, "image_contrast": 1.0, "image_sharpen": True,
    "layer_labels": False, "layer_facilities": True, "layer_predictions": True,
    "layer_imagery": True, "prepared_exports": {},
}.items():
    if name not in st.session_state:
        st.session_state[name] = default

# Discard a precomputed result retained by an older browser session.
if st.session_state.result and st.session_state.result.get("kind") != "live":
    st.session_state.result = None

if "pending_chat" in st.session_state:
    pending = st.session_state.pop("pending_chat")
    response = pending["response"]
    try:
        with st.spinner("Applying assistant commands…"):
            def continue_request(conversation, completed):
                return ask_assistant(
                    pending["prompt"], st.session_state.messages, assistant_context(),
                    setting("OPENROUTER_API_KEY"), continuation=conversation,
                    completed_commands=completed,
                )

            answer, response["model"] = finish_assistant_request(
                st.session_state, response, references(), run_assistant_analysis,
                continue_request if setting("OPENROUTER_API_KEY") else None,
            )
    except (ChatUnavailable, ValueError) as error:
        answer = str(error)
    st.session_state.messages.extend(
        [{"role": "user", "content": pending["prompt"]}, {"role": "assistant", "content": answer}]
    )
    st.session_state.messages = st.session_state.messages[-24:]
    st.session_state.chat_model = response["model"]

st.markdown(
    """
<style>
.stApp {background:#f2f6f7;color:#17323f}
.block-container {padding-top:1.5rem;padding-bottom:calc(6rem + env(safe-area-inset-bottom));max-width:1600px}
.project-bar {
    position:fixed;left:0;right:0;bottom:0;z-index:20;
    padding-bottom:env(safe-area-inset-bottom);
    background:#f2f6f7;color:#17323f;border-top:1px solid #dce7e9;
    box-shadow:0 -4px 16px #17323f12;
}
.project-tabs {
    display:flex;align-items:center;gap:.4rem;max-width:1600px;margin:0 auto;
    overflow-x:auto;scrollbar-width:thin;padding:.5rem .75rem;
    padding-inline:max(.75rem, env(safe-area-inset-left)) max(.75rem, env(safe-area-inset-right));
}
.project-tabs:focus-visible {outline:2px solid #126d79;outline-offset:-2px}
.project-tab {
    flex:none;display:inline-flex;align-items:center;min-height:2.5rem;padding:0 .8rem;
    white-space:nowrap;border:1px solid #dce7e9;border-radius:.5rem;
    font:inherit;font-size:.875rem;
}
.project-tab[aria-current="page"] {
    background:#126d79;color:#fff;border-color:#126d79;font-weight:600;
}
.project-tab:disabled {background:#fff;color:#526b74;opacity:1;cursor:default}
h1,h2,h3 {color:#17323f}
[data-testid="stMetricValue"] {color:#126d79}
button[kind="primary"] {background:#126d79;border-color:#126d79}
[data-testid="stChatMessage"] {background:#fff;border:1px solid #dce7e9;border-radius:12px}
.project-label {font-size:.8rem;letter-spacing:.12em;color:#52717c;margin-bottom:.3rem}
</style>
""",
    unsafe_allow_html=True,
)

st.markdown('<div class="project-label">OSS4008A · CANADA</div>', unsafe_allow_html=True)
st.title("Ships and ports")
st.caption("Explore Canadian facilities, inspect satellite predictions, and ask about the results.")

controls, map_column = st.columns([0.38, 0.62], gap="large")
records = references()
with controls:
    assistant_tab, analysis_tab, ports_tab, downloads_tab = st.tabs(
        ["Assistant", "Analyse", "Ports", "Downloads"]
    )

    with ports_tab:
        st.selectbox(
            "Province or territory",
            ["All"] + sorted({row["province"] for row in records}),
            key="province",
            format_func=lambda code: next(
                name for name, value in PROVINCES.items() if value == code
            ),
        )
        st.selectbox(
            "Facility type", ["All"] + sorted({row["subtype"] for row in records}), key="facility"
        )
        st.text_input("Port or marina name", key="port_query", max_chars=100)
        rows = filter_ports(
            records,
            st.session_state.province,
            st.session_state.facility,
            st.session_state.port_query,
        )
        st.caption(f"{len(rows):,} of {len(records):,} published references")
        reference_by_id = {row["reference_id"]: row for row in rows}
        port = st.selectbox(
            "Select a reference",
            [""] + list(reference_by_id),
            format_func=lambda key: (
                "Choose a facility"
                if not key
                else reference_by_id[key]["name"] + " · " + reference_by_id[key]["province"]
            ),
        )
        if st.button("Go to facility", disabled=not port, use_container_width=True):
            row = reference_by_id[port]
            lat, lon = float(row["latitude"]), float(row["longitude"])
            dx = 0.009 / math.cos(math.radians(lat))
            st.session_state.selection = [lon - dx, lat - 0.009, lon + dx, lat + 0.009]
            st.session_state.map_center = [lat, lon]
            st.session_state.map_revision += 1
            st.rerun()
        show_references = st.checkbox("Show facility references", key="layer_facilities")
        st.caption(
            "Contains information licensed under the Open Government Licence – Canada. "
            "Blue markers identify published facilities. Source coverage varies."
        )

    displayed = st.session_state.result
    metadata = displayed["metadata"] if displayed else {}
    features = displayed["geojson"]["features"] if displayed else []
    scores = [float(feature["properties"]["confidence"]) for feature in features]

    with analysis_tab:
        first, second = st.columns(2)
        first.metric("Predicted ships", len(features) if displayed else "—")
        second.metric("Mean confidence", f"{sum(scores) / len(scores):.0%}" if scores else "—")
        st.caption(
            "These scores summarize the displayed run. Independent Canadian validation is pending."
        )
        with st.expander("Image display"):
            brightness = st.slider("Image brightness", 0.5, 1.5, step=0.05, key="image_brightness")
            contrast = st.slider("Image contrast", 0.5, 1.5, step=0.05, key="image_contrast")
            sharpen = st.checkbox("Light sharpening", key="image_sharpen")
            show_scores = st.checkbox("Show confidence labels", key="layer_labels")
            show_imagery = st.checkbox("Show satellite imagery", key="layer_imagery")
            show_predictions = st.checkbox("Show predictions", key="layer_predictions")
            st.caption("Display adjustments do not change detections. Source detail remains 10 m per pixel.")
        st.selectbox("Live analysis area", list(PRESETS), key="preset")
        if st.button("Use this area", use_container_width=True):
            st.session_state.selection = PRESETS[st.session_state.preset].copy()
            st.session_state.map_center = None
            st.session_state.map_revision += 1
            st.rerun()
        ee_project = setting("EE_PROJECT", "fluent-edition-509318-a6")
        ee_secret = setting("EE_SERVICE_ACCOUNT_JSON")
        live_enabled = bool(ee_secret) or os.environ.get("ALLOW_COLAB_AUTH") == "1"
        with st.form("live_analysis"):
            # The range slider controls the dates sent to Earth Engine.
            start, last_day = st.slider(
                "Acquisition date range",
                min_value=date(2015, 6, 23),
                max_value=date.today(),
                key="analysis_dates",
                format="YYYY-MM-DD",
            )
            end = last_day + timedelta(days=1)
            st.caption("Both selected dates are included in the search.")
            confidence = st.slider("Minimum confidence", 0.05, 0.95, step=0.05, key="analysis_confidence")
            clouds = st.slider("Maximum scene cloud percentage", 0, 100, key="analysis_clouds")
            st.caption(
                "Draw a rectangle on the map or edit the coordinates below. "
                "The selection may cover up to 16 km²."
            )
            west, south, east, north = st.session_state.selection
            with st.expander("Area coordinates"):
                west = st.number_input("West", value=west, format="%.5f")
                south = st.number_input("South", value=south, format="%.5f")
                east = st.number_input("East", value=east, format="%.5f")
                north = st.number_input("North", value=north, format="%.5f")
            submitted = st.form_submit_button(
                "Detect ships", type="primary", use_container_width=True, disabled=not live_enabled
            )
        if not live_enabled:
            st.info(
                "Live analysis will become available after the host connects Earth Engine. Facility references are available now."
            )
        if submitted:
            stage = "area validation"
            try:
                bounds = validate_selection([west, south, east, north])
                if start >= end:
                    raise ValueError("Choose an end date after the start date.")
                with st.spinner("Selecting a clear satellite scene and detecting ships…"):
                    stage = "loading the detector"
                    model, device = detector()
                    stage = "satellite retrieval and inference"
                    result = run_live(
                        PROJECT,
                        model,
                        device,
                        bounds,
                        start.isoformat(),
                        end.isoformat(),
                        confidence,
                        clouds,
                        ee_project,
                        ee_secret,
                    )
                st.session_state.result = result
                st.session_state.prepared_exports = {}
                st.session_state.selection = bounds
                st.session_state.map_center = None
                st.session_state.map_revision += 1
                st.rerun()
            except ValueError as error:
                st.error(str(error))
            except Exception as error:
                frames = [
                    (frame.filename, frame.lineno, frame.name)
                    for frame in traceback.extract_tb(error.__traceback__)
                ]
                logging.error(
                    "Live processing failure during %s (%s), frames=%s",
                    stage,
                    type(error).__name__,
                    frames,
                )
                if type(error).__name__ == "EEException":
                    reason = re.sub(r"https?://\S+", "[request URL omitted]", str(error))
                    reason = re.sub(r"eyJ[A-Za-z0-9_.-]{40,}", "[token omitted]", reason)
                    logging.error("Earth Engine API reason: %s", reason[:800])
                st.error(
                    f"Live processing could not finish during {stage} ({type(error).__name__}). "
                    "Your previously displayed result is still available."
                )

    with assistant_tab:
        st.subheader("Ask about the map")
        api_key = setting("OPENROUTER_API_KEY")
        st.caption(
            "Uses OpenRouter's free models. Your question and the displayed result summary "
            "are sent to the model provider."
        )
        if not api_key:
            st.info("AI chat is awaiting the host's OpenRouter connection.")
        with st.container(height=340):
            if not st.session_state.messages:
                st.markdown(
                    "Try asking **How many ships are shown?**, **What does confidence mean?**, "
                    "or **Go to Halifax, analyse July 2025, then show confidence labels**."
                )
            for message in st.session_state.messages:
                with st.chat_message(message["role"]):
                    st.markdown(message["content"])
        prompt = st.chat_input(
            "Ask about ships, ports, or this result", disabled=not bool(api_key), max_chars=2000
        )
        if prompt:
            context = assistant_context()
            try:
                with st.spinner("Checking the displayed results…"):
                    response = ask_assistant(prompt, st.session_state.messages, context, api_key)
                # Port widgets were rendered earlier in this run. Apply their new values
                # at the next run's start, before those widgets are constructed.
                st.session_state.pending_chat = {"prompt": prompt, "response": response}
                st.rerun()
            except ChatUnavailable as error:
                st.warning(str(error))
        for fmt, export in st.session_state.prepared_exports.items():
            st.download_button(export["label"], export["data"], file_name=export["filename"],
                               mime=export["mime"], key="assistant_export_" + fmt)
        if st.session_state.get("chat_model"):
            st.caption("Last answer · " + st.session_state.chat_model)
        st.button("Clear conversation", on_click=clear_chat)
        with st.expander("Project guide"):
            st.write(
                "Open Analyse to select an area and run detection. Use Ports to filter "
                "the national reference layer. Draw a rectangle to select a live analysis area. "
                "Click a red prediction to inspect its score. Downloads exports the displayed result. "
                "The assistant can navigate, set dates and thresholds, run detection, adjust imagery "
                "and layers, rank detections and prepare downloads. You can combine those requests."
            )

    with downloads_tab:
        if displayed:
            st.write(displayed["label"])
            st.caption(
                "Acquired "
                + metadata["acquired_utc"]
                + f" · confidence threshold {metadata['threshold']:.0%}"
            )
            for extension, label, mime in [
            ("png", "Download annotated image", "image/png"),
                ("csv", "Download table", "text/csv"),
                ("geojson", "Download map features", "application/geo+json"),
                ("json", "Download run details", "application/json"),
            ]:
                st.download_button(
                    label,
                    displayed["files"][extension],
                    file_name=displayed["stem"] + "." + extension,
                    mime=mime,
                    use_container_width=True,
                )
            st.image(
                displayed["files"].get("image_png", displayed["files"]["png"]),
                caption="Satellite image; prediction boxes are shown on the map",
            )
            if "image_png" in displayed["files"]:
                st.download_button("Download clean image", displayed["files"]["image_png"],
                                   file_name=displayed["stem"] + "_image.png", mime="image/png")
        else:
            st.info("Run detection to create downloadable results.")

with map_column:
    left, right = st.columns([3, 1])
    left.subheader(displayed["label"] if displayed else "Select an area and run detection")
    if right.button("Canada", use_container_width=True):
        st.session_state.map_center = [58, -96]
        st.session_state.map_revision += 1
        st.rerun()
    if displayed:
        st.caption(
            f"{metadata['acquired_utc'][:10]} · Sentinel-2 · 10 m · "
            f"threshold {metadata['threshold']:.0%} · {len(features)} predictions"
        )
    center = st.session_state.map_center
    mapping = folium.Map(
        location=center or [58, -96],
        zoom_start=3 if center == [58, -96] else 13,
        tiles="OpenStreetMap",
        control_scale=True,
    )
    if displayed:
        if show_imagery:
            clean_image = displayed["files"].get("image_png")
            if clean_image is None:
                st.info("Run detection again to get the clearer image display.")
            image, overlay_bounds = preview_overlay(
                displayed["stem"], clean_image or displayed["files"]["png"], metadata,
                brightness, contrast, sharpen,
            )
            folium.raster_layers.ImageOverlay(
                "data:image/png;base64," + base64.b64encode(image).decode("ascii"),
                bounds=overlay_bounds,
                name="Satellite imagery",
                pixelated=True,
                opacity=1,
            ).add_to(mapping)
        if show_predictions:
            folium.GeoJson(
                displayed["geojson"],
                name="Predicted ships",
                style_function=lambda feature: {"color": "#ed4c59", "weight": 2, "fillOpacity": 0},
                tooltip=folium.GeoJsonTooltip(
                    fields=["detection_id", "confidence"], aliases=["Prediction", "Model confidence"]
                )
                if features
                else None,
                popup=folium.GeoJsonPopup(
                    fields=["detection_id", "confidence", "acquired_utc"],
                    aliases=["Prediction", "Confidence", "Acquired"],
                )
                if features
                else None,
            ).add_to(mapping)
            if show_scores:
                labels = folium.FeatureGroup(name="Confidence labels")
                for feature in features:
                    ring = feature["geometry"]["coordinates"][0][:-1]
                    lon = sum(point[0] for point in ring) / len(ring)
                    lat = max(point[1] for point in ring)
                    score = float(feature["properties"]["confidence"])
                    folium.Marker(
                        [lat, lon],
                        icon=folium.DivIcon(
                            html=(f'<span style="background:white;color:#92212d;border:1px solid #92212d;'
                                  f'border-radius:3px;padding:1px 4px;font:600 12px sans-serif;'
                                  f'white-space:nowrap">{score:.2f}</span>'),
                            icon_size=(40, 20), icon_anchor=(20, 24),
                        ),
                    ).add_to(labels)
                labels.add_to(mapping)
    if show_references:
        cluster = MarkerCluster(name="Published port and marina references").add_to(mapping)
        for row in rows:
            popup = (
                html.escape(str(row["name"]))
                + "<br>"
                + html.escape(str(row["province"]))
                + "<br>"
                + html.escape(str(row["subtype"]))
            )
            folium.CircleMarker(
                [float(row["latitude"]), float(row["longitude"])],
                radius=4,
                color="#2b789e",
                fill=True,
                fill_opacity=0.7,
                tooltip=html.escape(str(row["name"])),
                popup=popup,
            ).add_to(cluster)
    west, south, east, north = st.session_state.selection
    folium.Rectangle(
        [[south, west], [north, east]],
        color="#e39a30",
        fill=False,
        tooltip="Requested detection area",
    ).add_to(mapping)
    Draw(
        export=False,
        draw_options={
            "polyline": False,
            "polygon": False,
            "circle": False,
            "circlemarker": False,
            "marker": False,
            "rectangle": {"shapeOptions": {"color": "#e39a30"}},
        },
        edit_options={"edit": False, "remove": True},
    ).add_to(mapping)
    folium.LayerControl(collapsed=True).add_to(mapping)
    if center is None:
        mapping.fit_bounds([[south, west], [north, east]])
    response = st_folium(
        mapping,
        height=620,
        use_container_width=True,
        key="map_" + str(st.session_state.map_revision),
        returned_objects=["all_drawings", "last_clicked"],
    )
    drawings = response.get("all_drawings")
    if drawings:
        signature = json.dumps(drawings[-1], sort_keys=True)
        if signature != st.session_state.drawing_signature:
            try:
                st.session_state.selection = drawing_bounds(drawings[-1])
                st.session_state.drawing_signature = signature
                st.rerun()
            except (ValueError, TypeError, KeyError):
                st.warning("Choose a rectangle of at most 16 km² inside the Canadian map extent.")
    clicked = response.get("last_clicked")
    if clicked:
        st.caption(f"Selected location · {clicked['lat']:.5f}, {clicked['lng']:.5f}")
    st.caption(
        "Orange outlines the requested area. Red boxes show predictions from the displayed run. "
        "Small vessels may be unresolved at 10 m."
    )


# Course project destinations can be added here when the shared dashboard is connected.
other_projects = (
    "Wildland–urban interface",
    "Major factories",
    "Oil and pipelines",
    "Railways and subways",
    "Hospitals",
    "Airports and airplanes",
    "Lakes, rivers, and ponds",
    "Real estate",
    "Farms",
    "Disaster change detection",
    "Wildfire history",
    "Flood history",
)
project_tabs = "".join(
    f'<button type="button" class="project-tab" disabled>{html.escape(title)}</button>'
    for title in other_projects
)
st.html(
    '<nav class="project-bar" aria-label="Course projects">'
    '<div class="project-tabs" tabindex="0" role="group" aria-label="Project tabs">'
    '<span class="project-tab" aria-current="page">Ships and Ports</span>'
    f"{project_tabs}</div></nav>"
)
