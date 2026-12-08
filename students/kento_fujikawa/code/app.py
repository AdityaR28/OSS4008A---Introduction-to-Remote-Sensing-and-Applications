"""Shared History of floods dashboard. Launch with: streamlit run code/app.py

The map is built the same way as the other course dashboards: a plain OpenStreetMap base,
layers made from local data, a Draw rectangle for satellite areas, and an Earth Engine call
only when the user asks for it. Nothing here needs Earth Engine or geopandas to load.
"""

import html
import json
import logging
import math
import os
import re
import sys
from importlib import metadata
from pathlib import Path

import folium
import pandas as pd
import streamlit as st
from folium.plugins import Draw, HeatMap
from streamlit_folium import st_folium

# The first Streamlit command must set the page, so it comes before anything that can fail.
st.set_page_config(page_title="History of floods in Canada", page_icon="🌊", layout="wide")

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:                     # make sure floods.py next to this file is importable
    sys.path.insert(0, str(HERE))
try:
    from floods import (
        CAUSES, EE_PROJECT, IMPACTS, MAX_AOI_KM2, PROVINCES, SAR_DEFAULTS, VIEW_MODES, YEAR_MAX, YEAR_MIN,
        ask_assistant, bounds_from_point, build_export, current_period, default_state,
        density_grid, drawing_bounds, event_label, event_locations, event_table, events_geojson,
        events_per_year, filter_events, finish_request, heat_points, initialize_imagery, legend_html,
        load_floods, locations_geojson, make_periods, period_label, public_result, rank_events,
        sar_candidates, sar_flood_extent, state_events, summarize, validate_aoi,
    )
except ModuleNotFoundError as error:
    if error.name != "floods":                    # a real missing package: let Streamlit show it
        raise
    st.error("The file **floods.py** was not found next to app.py. Upload `code/floods.py` to the same GitHub "
             "folder as `app.py`, then reboot the app.")
    st.write({"app.py is in": str(HERE), "files found there": sorted(p.name for p in HERE.iterdir())})
    st.stop()

PROJECT = Path(__file__).resolve().parents[1]
CANADA = [58, -96]


def setting(name, default=""):
    """Read a host setting from the environment or Streamlit secrets."""
    value = os.environ.get(name)
    if value is not None:
        return value
    try:
        return st.secrets.get(name, default)
    except (FileNotFoundError, KeyError):
        return default


@st.cache_resource(show_spinner="Loading flood records...")
def flood_data():
    return load_floods(PROJECT)


@st.cache_resource(show_spinner="Connecting to Earth Engine...")
def start_imagery(project_id, service_account):
    initialize_imagery(project_id, service_account)
    return True


def safe_reason(error):
    """Remove links and tokens from an error before it is logged."""
    text = re.sub(r"https?://\S+", "[URL omitted]", str(error))
    return re.sub(r"eyJ[A-Za-z0-9_.-]{40,}", "[token omitted]", text)[:600]


def zoom_for(west, south, east, north):
    """A zoom level that fits a bounding box in a map about 800 px wide."""
    span = max(east - west, (north - south) * 1.6, 0.01)
    return int(max(3, min(13, math.floor(math.log2(1125 / span)))))


def focus_on(west, south, east, north):
    """Recentre the map. A new revision remounts the map component, like the other dashboards."""
    st.session_state.map_center = [float((south + north) / 2), float((west + east) / 2)]
    st.session_state.map_zoom = zoom_for(west, south, east, north)
    st.session_state.map_revision += 1


def focus_event(data, event_id):
    row = data.events[data.events["event_id"] == event_id]
    if not row.empty:
        r = row.iloc[0]
        focus_on(r["west"] - 0.05, r["south"] - 0.05, r["east"] + 0.05, r["north"] + 0.05)


def run_sar_analysis(data, event_id, bounds, settings):
    """Run Sentinel-1 flood mapping. Returns an error message, or None on success."""
    event = data.events[data.events["event_id"] == event_id].iloc[0]
    try:
        start_imagery(setting("EE_PROJECT", EE_PROJECT), setting("EE_SERVICE_ACCOUNT_JSON"))
        end = None if pd.isna(event["end"]) else event["end"].date()
        result = sar_flood_extent(bounds, event["start"].date(), end, settings)
    except ValueError as error:                       # readable problems (no images, bad area)
        return str(error)
    except Exception as error:  # noqa: BLE001 - keep the dashboard alive
        logging.error("Earth Engine failure %s: %s", type(error).__name__, safe_reason(error))
        return (f"Satellite processing could not finish ({type(error).__name__}). Try a smaller area "
                "or another event. Your previous result, if any, is still shown.")
    st.session_state.sar_result = {"event_id": event_id, "result": result}
    st.session_state.aoi = bounds
    focus_on(*bounds)
    return None


@st.cache_resource
def event_labels():
    """One readable label per event, built once."""
    return {r["event_id"]: event_label(r) for _, r in flood_data().events.iterrows()}


try:
    data = flood_data()
except FileNotFoundError as error:
    st.error(str(error))
    st.stop()

# ---- session defaults ---------------------------------------------------------------------------
for name, default in {**default_state(), "messages": [], "chat_model": "local rules", "pending": None,
                      "map_center": None, "map_zoom": 3, "map_revision": 0, "aoi": None,
                      "drawing_signature": "", "sar_result": None, "export_signature": None,
                      "assistant_input": ""}.items():
    if name not in st.session_state:
        st.session_state[name] = default

# ---- apply the previous assistant reply BEFORE any widget is created -----------------------------
if st.session_state.pending:
    pending, st.session_state.pending = st.session_state.pending, None
    before = st.session_state.selected_event
    answer = finish_request(st.session_state, pending["response"], data)
    st.session_state.messages = (st.session_state.messages + [
        {"role": "user", "content": pending["prompt"]}, {"role": "assistant", "content": answer}])[-24:]
    st.session_state.chat_model = pending["response"]["model"]
    if st.session_state.selected_event and st.session_state.selected_event != before:
        focus_event(data, st.session_state.selected_event)
    kept_exports = any(c["name"] == "prepare_export" for c in pending["response"]["commands"])
    if any(c["name"] == "reset_filters" for c in pending["response"]["commands"]):
        st.session_state.update(map_center=None, map_zoom=3, aoi=None)
        st.session_state.map_revision += 1
else:
    kept_exports = False

if st.session_state.run_sar_requested:                    # set by the assistant's satellite command
    st.session_state.run_sar_requested = False
    chosen = data.events[data.events["event_id"] == st.session_state.selected_event]
    if chosen.empty or not (setting("EE_SERVICE_ACCOUNT_JSON") or os.environ.get("ALLOW_COLAB_AUTH") == "1"):
        st.session_state.messages.append({"role": "assistant", "content":
            "Satellite analysis needs the host's Earth Engine connection, which is not configured here."})
    else:
        first_place = event_locations(data, chosen.iloc[0]["event_id"]).iloc[0]
        with st.spinner("Mapping flooding with Sentinel-1..."):
            problem = run_sar_analysis(data, chosen.iloc[0]["event_id"],
                                       validate_aoi(bounds_from_point(first_place["lon"], first_place["lat"], 8)),
                                       SAR_DEFAULTS)
        st.session_state.messages.append({"role": "assistant", "content": problem or "Sentinel-1 flood mapping finished."})

# Keep the slider position valid when the range or view changes.
if st.session_state.view_mode != "Total range":
    n_periods = len(make_periods(st.session_state.view_mode, *st.session_state.years))
    if st.session_state.period_index >= n_periods:
        st.session_state.period_index = 0

state = st.session_state
events = state_events(data, state)
first, last = current_period(state)
ranked = rank_events(events, 10)
state.event_refs = {f"E{i}": row["event_id"] for i, (_, row) in enumerate(ranked.iterrows(), 1)}

signature = (first, last, state.province, state.cause, state.impact, state.query)
if state.export_signature != signature:                   # exports describe the selection they were made for
    if not kept_exports:
        state.prepared_exports = {}
    state.export_signature = signature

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
.project-tab[aria-current="page"] {background:#126d79;color:#fff;border-color:#126d79;font-weight:600}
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
st.title("History of floods")
st.caption("Explore 330 years of reported floods, ask about them, and map new flooding from radar satellites.")

controls, map_column = st.columns([0.38, 0.62], gap="large")

with controls:
    assistant_tab, explore_tab, event_tab, satellite_tab, downloads_tab = st.tabs(
        ["Assistant", "Explore", "Event", "Satellite", "Downloads"])

    # ------------------------------------------------------------------ Explore
    with explore_tab:
        st.slider("Years (first to last)", YEAR_MIN, YEAR_MAX, key="years")
        st.radio("View", VIEW_MODES, key="view_mode", horizontal=True)
        if state.view_mode != "Total range":
            periods = make_periods(state.view_mode, *state.years)
            st.select_slider("Period shown on the map", options=list(range(len(periods))),
                             format_func=lambda i: period_label(periods[i]), key="period_index")
        left, right = st.columns(2)
        left.selectbox("Province or territory", list(PROVINCES), key="province")
        right.selectbox("Cause", ["All"] + CAUSES, key="cause")
        left.selectbox("Impact", IMPACTS, key="impact")
        right.text_input("Word in event summary", key="query", max_chars=100)
        st.caption("Layers")
        a, b, c, d = st.columns(4)
        a.checkbox("Events", key="layer_points")
        b.checkbox("Density", key="layer_density")
        c.checkbox("Heat", key="layer_heat")
        d.checkbox("Satellite", key="layer_sar")
        summary = summarize(events, first, last)
        m1, m2, m3 = st.columns(3)
        m1.metric("Events", f"{summary['events']:,}")
        m2.metric("With deaths", summary["with_deaths"])
        m3.metric("Evacuations", summary["with_evacuations"])
        scope = filter_events(data.events, state.years, state.province, state.cause, state.impact, state.query)
        st.caption(f"Events per year, {state.years[0]}–{state.years[1]}")
        st.bar_chart(events_per_year(scope, *state.years), height=170)
        if len(events):
            st.dataframe(event_table(events, 200), height=260, hide_index=True)
        st.caption("Counts show what was reported, not a census of floods. An event in two provinces counts in both.")

    # ------------------------------------------------------------------ Event
    with event_tab:
        st.markdown("**Most serious events in the current view** (ask the assistant about E1, E2, ...)")
        if len(ranked):
            st.dataframe(pd.DataFrame({"Ref": list(state.event_refs),
                                       "Event": [event_label(r) for _, r in ranked.iterrows()],
                                       "Deaths": ranked["death"].to_list(), "Places": ranked["n_locations"].to_list()}),
                         hide_index=True)
        options = [""] + list(rank_events(events, 200)["event_id"])
        if state.selected_event and state.selected_event not in options:
            options.insert(1, state.selected_event)
        labels = event_labels()
        st.selectbox("Select an event", options, key="selected_event",
                     format_func=lambda eid: "None" if not eid else labels.get(eid, eid))
        chosen = data.events[data.events["event_id"] == state.selected_event]
        if not chosen.empty:
            row = chosen.iloc[0]
            st.markdown(f"**{event_label(row)}**")
            st.caption(f"{row['n_locations']} places · deaths: {row['death']} · evacuations: {row['evacuation']} · source: {row['source']}")
            st.write(re.sub(r"^This event happened in \d+ location\(s\);\s*", "", row["summary"]))
            if isinstance(row["precip_url"], str):
                st.markdown(f"[Precipitation analysis]({row['precip_url']})")
            if st.button("Zoom to this event"):
                focus_event(data, row["event_id"])
                st.rerun()
            places = event_locations(data, row["event_id"])
            st.dataframe(places[["locality", "province", "intensity", "rainfall_mm"]].head(300), height=200, hide_index=True)

    # ------------------------------------------------------------------ Satellite
    with satellite_tab:
        st.subheader("Map new flooding with Sentinel-1")
        live_enabled = bool(setting("EE_SERVICE_ACCOUNT_JSON")) or os.environ.get("ALLOW_COLAB_AUTH") == "1"
        st.caption("Compares radar images from before and after the selected event. Open water is dark to radar, "
                   "so newly flooded ground shows a drop in backscatter. Screening estimate, not a surveyed extent.")
        if not live_enabled:
            st.info("Satellite analysis is awaiting the host's Earth Engine connection. Everything else works without it.")
        eligible = set(sar_candidates(data.events)["event_id"])
        chosen = data.events[data.events["event_id"] == state.selected_event]
        if chosen.empty:
            st.info("Select an event in the Event tab. Events from 2015 onward with a day-level start date can be analysed.")
        elif state.selected_event not in eligible:
            st.warning("This event cannot be analysed: it needs a day-level start date in 2015 or later.")
        else:
            places = event_locations(data, state.selected_event).drop_duplicates("locality")
            places = places[places["locality"] != ""].head(300).reset_index(drop=True)
            with st.form("satellite_form"):
                use_drawn = False
                if state.aoi:
                    use_drawn = st.checkbox("Use the rectangle drawn on the map")
                place_index = st.selectbox("Area around", list(range(len(places))) or [0],
                                           format_func=lambda i: places.loc[i, "locality"] if len(places) else "event centre")
                half_km = st.slider("Half-width (km)", 1, 12, 8)
                before_days = st.slider("Baseline length before the event (days)", 15, 90, SAR_DEFAULTS["before_days"])
                drop_db = st.slider("Minimum backscatter drop (dB)", 1.0, 6.0, SAR_DEFAULTS["drop_db"], 0.5)
                st.caption(f"Up to {MAX_AOI_KM2} km²; you can also draw a rectangle on the map.")
                go = st.form_submit_button("Map flooding", type="primary", disabled=not live_enabled)
            if go:
                try:
                    if use_drawn and state.aoi:
                        bounds = validate_aoi(state.aoi)
                    elif len(places):
                        bounds = validate_aoi(bounds_from_point(places.loc[place_index, "lon"], places.loc[place_index, "lat"], half_km))
                    else:
                        r = chosen.iloc[0]
                        bounds = validate_aoi(bounds_from_point(r["lon"], r["lat"], half_km))
                    with st.spinner("Mapping flooding with Sentinel-1..."):
                        problem = run_sar_analysis(data, state.selected_event, bounds,
                                                   {**SAR_DEFAULTS, "before_days": before_days, "drop_db": drop_db})
                    st.error(problem) if problem else st.rerun()
                except ValueError as error:
                    st.error(str(error))
        shown = state.sar_result
        if shown:
            result = shown["result"]
            k1, k2, k3 = st.columns(3)
            k1.metric("Flooded area", f"{result['flooded_area_km2']:.2f} km²")
            k2.metric("Orbit pass", result["orbit_pass"].title())
            k3.metric("Images", f"{result['before']['images']} / {result['after']['images']}")
            st.caption(f"Before: {result['before']['start']} to {result['before']['end']} · "
                       f"After: {result['after']['start']} to {result['after']['end']} · Area {result['aoi_area_km2']} km²")
            with st.expander("Images used"):
                st.write({"before": result["before"]["dates"], "after": result["after"]["dates"]})
            st.download_button("Download satellite result (JSON)", json.dumps(public_result(result), indent=2).encode(),
                               "flood_extent.json", "application/json")

    # ------------------------------------------------------------------ Downloads
    with downloads_tab:
        st.subheader("Downloads")
        st.caption("Files describe the selection currently shown on the map.")
        for fmt, label in [("csv", "event table (CSV)"), ("geojson", "map features (GeoJSON)"),
                           ("json", "run details (JSON)"), ("chart", "chart (PNG)")]:
            if st.button(f"Prepare {label}", key=f"prep_{fmt}"):
                state.prepared_exports[fmt] = build_export(fmt, data, state)
        if state.prepared_exports:
            for fmt, item in state.prepared_exports.items():
                st.download_button(item["label"], item["data"], item["filename"], item["mime"], key=f"dl_{fmt}")
        else:
            st.info("Prepare a file to create its download button.")
        with st.expander("Diagnostics (for the course team)"):
            def installed(name):
                try:
                    return metadata.version(name)
                except metadata.PackageNotFoundError:
                    return "not installed"
            st.write({"streamlit": installed("streamlit"), "streamlit-folium": installed("streamlit-folium"),
                      "folium": installed("folium"), "pandas": installed("pandas"),
                      "earthengine-api": installed("earthengine-api"), "data file": str(data.path),
                      "events loaded": len(data.events), "places loaded": len(data.locations)})

    # ------------------------------------------------------------------ Assistant (last: it may rerun)
    with assistant_tab:
        st.subheader("Ask about the floods")
        api_key = setting("OPENROUTER_API_KEY")
        st.caption("Answers come from the flood database using local rules. If the host adds an OpenRouter key, "
                   "a free model rewrites them; it only sees computed facts, never raw records.")
        with st.container(height=340):
            if not state.messages:
                st.markdown("Try: *How many floods in Nova Scotia since 2000?*, *Which province has the most floods?*, "
                            "*Show deadly floods by decade*, or *Tell me about E1*.")
            for message in state.messages:
                with st.chat_message(message["role"]):
                    st.markdown(message["content"])
        quick = None
        q1, q2, q3 = st.columns(3)
        if q1.button("Nova Scotia since 2000"):
            quick = "How many floods in Nova Scotia since 2000?"
        if q2.button("Most floods"):
            quick = "Which province has the most floods?"
        if q3.button("Deadly floods"):
            quick = "Show deadly floods by decade"
        prompt = st.chat_input("Ask about floods, or say what to show on the map") or quick
        if prompt:
            snapshot = {key: state[key] for key in default_state()}
            snapshot["event_refs"] = dict(state.event_refs)
            with st.spinner("Working..."):
                response = ask_assistant(prompt, state.messages, snapshot, data, api_key)
            state.pending = {"prompt": prompt, "response": response}
            st.rerun()
        st.caption(f"Answered by: {state.chat_model}")

# ---- map -------------------------------------------------------------------------------------------
with map_column:
    head, reset = st.columns([3, 1])
    head.subheader(f"Floods {period_label((first, last))}")
    if reset.button("Canada"):
        state.map_center, state.map_zoom = None, 3
        state.map_revision += 1
        st.rerun()
    st.caption(f"{len(events):,} events · {state.province} · {state.cause} · impact: {state.impact}")

    mapping = folium.Map(location=state.map_center or CANADA, zoom_start=state.map_zoom if state.map_center else 3,
                         tiles="OpenStreetMap", control_scale=True)
    if state.layer_density and len(events):
        grid, vmax = density_grid(data, events)
        folium.GeoJson(grid, name="Flood density (events per cell)",
                       style_function=lambda f: {"fillColor": f["properties"]["color"], "color": "#ffffff",
                                                 "weight": 0.4, "fillOpacity": 0.55},
                       tooltip=folium.GeoJsonTooltip(fields=["events"], aliases=["Events in cell"])).add_to(mapping)
        mapping.get_root().html.add_child(folium.Element(
            "<div style='position:fixed;bottom:28px;left:12px;z-index:9999;background:#fff;padding:6px 10px;"
            "border:1px solid #ccc;border-radius:6px;width:190px'>" + legend_html(vmax) + "</div>"))
    if state.layer_heat and len(events):
        HeatMap(heat_points(data, events), name="Heat map", radius=9, blur=12, min_opacity=0.3).add_to(mapping)
    if state.layer_points and len(events):
        folium.GeoJson(
            events_geojson(events), name="Flood events",
            marker=folium.CircleMarker(radius=5, weight=1, fill=True, fill_opacity=0.8),
            style_function=lambda f: {"color": f["properties"]["color"], "fillColor": f["properties"]["color"]},
            tooltip=folium.GeoJsonTooltip(fields=["start", "provinces", "cause"], aliases=["Start", "Provinces", "Cause"]),
            popup=folium.GeoJsonPopup(
                fields=["start", "provinces", "cause", "deaths", "evacuations", "places", "summary"],
                aliases=["Start", "Provinces", "Cause", "Deaths", "Evacuations", "Places", "Summary"], max_width=340),
        ).add_to(mapping)
    if state.selected_event:
        places = event_locations(data, state.selected_event)
        if len(places):
            folium.GeoJson(locations_geojson(places), name="Selected event places",
                           marker=folium.CircleMarker(radius=6, weight=2, color="#000000", fill=True,
                                                      fill_color="#ffd400", fill_opacity=0.95),
                           tooltip=folium.GeoJsonTooltip(fields=["locality", "province"], aliases=["Place", "Province"])).add_to(mapping)
    shown = state.sar_result
    if shown and state.layer_sar:
        attribution = "Google Earth Engine · Copernicus Sentinel-1"
        folium.TileLayer(tiles=shown["result"]["tiles"]["flood"], attr=attribution, name="Sentinel-1 flooding",
                         overlay=True, control=True, opacity=0.85).add_to(mapping)
        for key, label in (("before", "Radar before event"), ("after", "Radar after event")):
            folium.TileLayer(tiles=shown["result"]["tiles"][key], attr=attribution, name=label,
                             overlay=True, control=True, show=False, opacity=0.9).add_to(mapping)
    if state.aoi:
        west, south, east, north = state.aoi
        folium.Rectangle([[south, west], [north, east]], color="#e39a30", fill=False,
                         tooltip="Satellite analysis area").add_to(mapping)
    Draw(export=False, draw_options={"polyline": False, "polygon": False, "circle": False, "circlemarker": False,
                                     "marker": False, "rectangle": {"shapeOptions": {"color": "#e39a30"}}},
         edit_options={"edit": False, "remove": True}).add_to(mapping)
    folium.LayerControl(collapsed=True).add_to(mapping)
    response = st_folium(mapping, height=640, use_container_width=True, key="map_" + str(state.map_revision),
                         returned_objects=["all_drawings", "last_clicked"])
    drawings = (response or {}).get("all_drawings")
    if drawings:
        drawn = json.dumps(drawings[-1], sort_keys=True)
        if drawn != state.drawing_signature:
            state.drawing_signature = drawn
            try:
                state.aoi = drawing_bounds(drawings[-1])
                st.rerun()
            except (ValueError, TypeError, KeyError):
                st.warning(f"Draw a rectangle of 1 to 25 km per side (at most {MAX_AOI_KM2} km²) inside Canada.")
    clicked = (response or {}).get("last_clicked")
    if clicked:
        st.caption(f"Selected location · {clicked['lat']:.5f}, {clicked['lng']:.5f}")
    st.caption("Dots are events coloured by cause. Click one for its summary. Draw an orange rectangle to choose a satellite area.")

# Course project destinations; the shared dashboard connects these later.
other_projects = ("Wildland–urban interface", "Major factories", "Oil and pipelines", "Railways and subways",
                  "Hospitals", "Airports and airplanes", "Ships and ports", "Lakes, rivers, and ponds",
                  "Real estate", "Farms", "Disaster change detection", "Wildfire history")
project_tabs = "".join(f'<button type="button" class="project-tab" disabled>{html.escape(t)}</button>'
                       for t in other_projects)
st.html('<nav class="project-bar" aria-label="Course projects"><div class="project-tabs" tabindex="0" '
        'role="group" aria-label="Project tabs"><span class="project-tab" aria-current="page">Flood history</span>'
        f"{project_tabs}</div></nav>")
