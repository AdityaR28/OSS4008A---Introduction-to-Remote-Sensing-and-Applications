"""Canada Flood Dashboard (Streamlit).

Entry point for deployment: code/app.py

Secrets (set in Streamlit Cloud -> App -> Settings -> Secrets):
    OPENROUTER_API_KEY       key for the chat assistant
    EE_PROJECT               Google Cloud project ID registered for Earth Engine
    EE_SERVICE_ACCOUNT_JSON  complete service-account JSON (optional if using another auth method)

Data: put historical_flood_event_en.gpkg in data/ (next to code/).
"""

import json
import os
import time
import unicodedata
from pathlib import Path

import folium
import geopandas as gpd
import numpy as np
import pandas as pd
import requests
import streamlit as st
from streamlit_folium import st_folium


# --------------------------------------------------------------------------
# Config
# --------------------------------------------------------------------------
START, END = 1980, 2025
LAYER = "historical_flood_location_0"
ROOT = Path(__file__).resolve().parent.parent
DATA_CANDIDATES = [
    ROOT / "data" / "historical_flood_event_en.gpkg",
    ROOT / "historical_flood_event_en.gpkg",
    Path("historical_flood_event_en.gpkg"),
]
CHAT_MODEL = "openrouter/free"
OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"

st.set_page_config(
    page_title="Canada Flood Dashboard",
    page_icon="🌊",
    layout="wide",
)


def secret(name, default=None):
    """Read a Streamlit secret, with an environment-variable fallback."""
    try:
        return st.secrets.get(name, os.environ.get(name, default))
    except Exception:
        return os.environ.get(name, default)


def norm(value: str) -> str:
    value = str(value).split("/")[0]
    value = (
        unicodedata.normalize("NFKD", value)
        .encode("ascii", "ignore")
        .decode()
        .lower()
    )
    return value.replace(" territory", "").strip()


# --------------------------------------------------------------------------
# Data loading
# --------------------------------------------------------------------------
@st.cache_data(show_spinner="Loading flood records…")
def load_floods() -> pd.DataFrame:
    path = next((candidate for candidate in DATA_CANDIDATES if candidate.exists()), None)
    if path is None:
        return pd.DataFrame()

    gdf = gpd.read_file(path, layer=LAYER)
    gdf = gdf[(gdf["year"] >= START) & (gdf["year"] <= END)].copy()
    gdf["_key"] = gdf["province_territory_description"].map(norm)

    if gdf.geometry is not None and not gdf.geometry.isna().all():
        # The source data may use a projected coordinate system. Convert to WGS84
        # before extracting latitude/longitude for Folium.
        points = gdf.to_crs(4326).geometry
        gdf["lat"], gdf["lon"] = points.y, points.x

    return pd.DataFrame(gdf.drop(columns="geometry"))


def initialize_earth_engine():
    """Initialize Earth Engine using the configured service account or project."""
    import ee

    project = secret("EE_PROJECT")
    service_account_json = secret("EE_SERVICE_ACCOUNT_JSON")

    if not project:
        raise RuntimeError(
            "EE_PROJECT is missing. Add your Google Cloud project ID to Streamlit Secrets."
        )

    if service_account_json:
        info = (
            json.loads(service_account_json)
            if isinstance(service_account_json, str)
            else dict(service_account_json)
        )
        credentials = ee.ServiceAccountCredentials(
            info["client_email"],
            key_data=json.dumps(info),
        )
        ee.Initialize(credentials, project=project)
    else:
        ee.Initialize(project=project)

    return ee


@st.cache_resource(show_spinner="Connecting to Earth Engine…")
def _fetch_provinces():
    """Retrieve Canadian province/territory boundaries from Earth Engine."""
    ee = initialize_earth_engine()

    feature_collection = (
        ee.FeatureCollection("FAO/GAUL/2015/level1")
        .filter(ee.Filter.eq("ADM0_NAME", "Canada"))
        .map(lambda feature: feature.simplify(5000))
    )
    return feature_collection.getInfo()


@st.cache_resource(show_spinner="Preparing Earth Engine satellite layer…")
def _fetch_satellite_tile_url():
    """Create a Sentinel-2 RGB tile URL from Earth Engine."""
    ee = initialize_earth_engine()

    canada = ee.Geometry.Rectangle([-141, 41, -52, 84])

    # A cloud-filtered summer composite. This is satellite imagery, not a
    # flood-risk prediction or a live image.
    image = (
        ee.ImageCollection("COPERNICUS/S2_SR_HARMONIZED")
        .filterBounds(canada)
        .filterDate("2024-06-01", "2025-09-01")
        .filter(ee.Filter.lt("CLOUDY_PIXEL_PERCENTAGE", 30))
        .median()
        .select(["B4", "B3", "B2"])
    )

    visualization = {
        "min": 0,
        "max": 3000,
        "gamma": 1.3,
    }
    map_id = image.getMapId(visualization)
    return map_id["tile_fetcher"].url_format


def load_provinces():
    """Return province polygons, or None while recording the connection error."""
    try:
        st.session_state.pop("ee_error", None)
        return _fetch_provinces()
    except Exception as error:  # noqa: BLE001
        st.session_state["ee_error"] = f"{type(error).__name__}: {error}"
        return None


def load_satellite_tiles():
    """Return the Earth Engine tile URL, or None if imagery setup fails."""
    try:
        st.session_state.pop("ee_satellite_error", None)
        return _fetch_satellite_tile_url()
    except Exception as error:  # noqa: BLE001
        st.session_state["ee_satellite_error"] = (
            f"{type(error).__name__}: {error}"
        )
        return None


floods = load_floods()

if floods.empty:
    st.error(
        "Flood data was not found or could not be read. "
        "Place `historical_flood_event_en.gpkg` in the project's `data/` folder "
        "and confirm that its layer is named `historical_flood_location_0`."
    )
    st.stop()

provinces = load_provinces()
satellite_tile_url = load_satellite_tiles()

if provinces:
    gaul_names = sorted(
        {
            feature["properties"]["ADM1_NAME"]
            for feature in provinces.get("features", [])
        }
    )
else:
    gaul_names = sorted(
        floods["province_territory_description"]
        .dropna()
        .map(lambda value: str(value).split("/")[0].strip())
        .unique()
    )

if not gaul_names:
    st.error("No province or territory names were found in the flood dataset.")
    st.stop()

gaul_by_norm = {norm(name): name for name in gaul_names}
floods["province"] = floods["_key"].map(gaul_by_norm)


# --------------------------------------------------------------------------
# Helpers: counts and likelihood model
# --------------------------------------------------------------------------
def counts_for(y0, y1) -> dict:
    subset = floods[(floods.year >= y0) & (floods.year <= y1)]
    province_counts = subset["province"].value_counts()
    return {name: int(province_counts.get(name, 0)) for name in gaul_names}


def likelihood(province: str, horizon: int):
    """Estimate P(at least one recorded flood) using a Poisson rate model."""
    years = np.arange(START, END + 1)
    province_rows = floods[floods.province == province].groupby("year").size()
    annual_counts = np.array(
        [province_rows.get(year, 0) for year in years],
        dtype=float,
    )

    weights = 0.5 ** ((END - years) / 10.0)
    weighted_rate = float((annual_counts * weights).sum() / weights.sum())
    long_run_rate = float(annual_counts.mean())
    recent_rate = float(annual_counts[-10:].mean())

    probability = lambda rate: 1 - np.exp(-rate * horizon)
    low, high = sorted(
        [probability(long_run_rate), probability(recent_rate)]
    )

    return {
        "p": float(probability(weighted_rate)),
        "low": float(low),
        "high": float(high),
        "rate": weighted_rate,
        "years_with_events": int((annual_counts > 0).sum()),
        "total": int(annual_counts.sum()),
        "series": pd.Series(annual_counts, index=years),
    }


# --------------------------------------------------------------------------
# AI: OpenRouter chat
# --------------------------------------------------------------------------
def build_context(province, y0, y1) -> str:
    rows = floods[
        (floods.province == province) & (floods.year.between(y0, y1))
    ]
    records_by_year = rows.groupby("year").size().to_dict()
    columns = [
        column
        for column in rows.columns
        if column not in (
            "_key",
            "province",
            "lat",
            "lon",
            "province_territory_description",
        )
    ]
    sample = rows[columns].head(25).to_csv(index=False)

    return (
        f"Selected province: {province}\n"
        f"Period: {y0}-{y1}\n"
        f"Records in period: {len(rows)}\n"
        f"Records per year: {records_by_year}\n"
        f"Sample of records (CSV, max 25):\n{sample}"
    )


def ask_ai(messages, context, prediction_text):
    key = secret("OPENROUTER_API_KEY")
    if not key:
        return None, (
            "OPENROUTER_API_KEY is not set in the host's private settings."
        )

    system_message = (
        "You are a flood-data assistant inside a dashboard of historical flood "
        "records for Canada. Answer using ONLY the dashboard context below plus "
        "well-established general knowledge. You have no web access: never "
        "invent event names, dates, damages or casualties. If the records do "
        "not contain something, say so. Be concise (under 150 words unless "
        "asked). The likelihood figure is a simple statistical estimate from "
        "recorded events, not a forecast.\n\n"
        f"{context}\n\n{prediction_text}"
    )

    payload = {
        "model": CHAT_MODEL,
        "temperature": 0.3,
        "messages": [
            {"role": "system", "content": system_message}
        ] + messages[-10:],
    }
    headers = {
        "Authorization": f"Bearer {key}",
        "Content-Type": "application/json",
    }

    error_message = ""
    for attempt in range(3):
        try:
            response = requests.post(
                OPENROUTER_URL,
                headers=headers,
                json=payload,
                timeout=60,
            )
            if response.status_code == 200:
                return response.json()["choices"][0]["message"]["content"], None

            error_message = f"Provider returned {response.status_code}."
            if response.status_code not in (429, 500, 502, 503, 504):
                break
        except requests.RequestException as error:
            error_message = f"Network error: {error}"

        time.sleep(1.5 * (attempt + 1))

    return (
        None,
        error_message
        + " The free provider may be busy; the records and prediction above still work.",
    )


# --------------------------------------------------------------------------
# Sidebar controls
# --------------------------------------------------------------------------
st.title("🌊 Canada Historical Flood Dashboard")
st.caption(
    f"Flood records {START}–{END} · click a province on the map "
    "or pick one in the sidebar"
)

with st.sidebar:
    st.header("Controls")

    view = st.radio(
        "View",
        ["Total counts", "By decade", "By 5 years", "By year"],
    )

    if view == "Total counts":
        y0, y1 = st.slider(
            "Years",
            START,
            END,
            (START, END),
        )
    else:
        step = {
            "By decade": 10,
            "By 5 years": 5,
            "By year": 1,
        }[view]

        if view == "By decade":
            periods = [
                (1980, 1989),
                (1990, 1999),
                (2000, 2009),
                (2010, 2019),
                (2020, 2025),
            ]
        else:
            periods = [
                (start, min(start + step - 1, END))
                for start in range(START, END + 1, step)
            ]

        labels = [
            str(start) if start == end else f"{start}–{end}"
            for start, end in periods
        ]
        selected_period = st.select_slider(
            "Period",
            options=labels,
            value=labels[0],
        )
        y0, y1 = periods[labels.index(selected_period)]

    if "province" not in st.session_state or st.session_state.province not in gaul_names:
        st.session_state.province = gaul_names[0]

    province_choice = st.selectbox(
        "Province / territory",
        gaul_names,
        index=gaul_names.index(st.session_state.province),
    )
    st.session_state.province = province_choice

    horizon = st.select_slider(
        "Prediction horizon (years)",
        [1, 3, 5, 10],
        value=1,
    )

    with st.expander("Earth Engine status", expanded=not bool(provinces)):
        if provinces:
            st.success("Earth Engine province boundaries connected.")
        else:
            st.error(st.session_state.get("ee_error", "Province boundaries unavailable."))

        if satellite_tile_url:
            st.success("Earth Engine satellite imagery ready.")
        else:
            st.warning(
                st.session_state.get(
                    "ee_satellite_error",
                    "Earth Engine satellite imagery unavailable.",
                )
            )

        st.caption(
            "Check EE_PROJECT, EE_SERVICE_ACCOUNT_JSON, Earth Engine API access, "
            "and service-account permissions in Streamlit Secrets."
        )


province = st.session_state.province
counts = counts_for(y0, y1)


# --------------------------------------------------------------------------
# Layout: map | details
# --------------------------------------------------------------------------
left, right = st.columns([3, 2], gap="large")

with left:
    st.subheader(
        f"Flood records, {y0}–{y1}"
        if y0 != y1
        else f"Flood records, {y0}"
    )

    # Start without a default basemap, then add explicit selectable layers.
    # OpenStreetMap is the fallback; the Earth Engine Sentinel-2 layer is
    # available when Earth Engine authentication and tile creation succeed.
    map_object = folium.Map(
        location=[56.1, -96],
        zoom_start=3,
        tiles=None,
        control_scale=True,
    )

    folium.TileLayer(
        tiles="OpenStreetMap",
        name="Street map",
        overlay=False,
        control=True,
        show=True,
    ).add_to(map_object)

    if satellite_tile_url:
        folium.TileLayer(
            tiles=satellite_tile_url,
            attr="Google Earth Engine · Sentinel-2",
            name="Google Earth Engine satellite",
            overlay=False,
            control=True,
            show=False,
            max_zoom=18,
        ).add_to(map_object)

    vmax = max(max(counts.values()), 1)

    if provinces:
        import branca.colormap as cm

        color_map = cm.LinearColormap(
            ["#ffffcc", "#fd8d3c", "#bd0026"],
            vmin=0,
            vmax=vmax,
            caption="Flood records",
        )

        def province_style(feature):
            name = feature["properties"]["ADM1_NAME"]
            number_of_records = counts.get(name, 0)
            is_selected = name == province

            return {
                "fillColor": color_map(number_of_records),
                "color": "#000000" if is_selected else "#555555",
                "weight": 3 if is_selected else 0.7,
                "fillOpacity": 0.65,
            }

        folium.GeoJson(
            provinces,
            name="Flood records by province",
            style_function=province_style,
            tooltip=folium.GeoJsonTooltip(
                fields=["ADM1_NAME"],
                aliases=["Province:"],
            ),
        ).add_to(map_object)

        color_map.add_to(map_object)

    else:
        # Fallback: plot geocoded historical flood records when EE boundaries
        # are unavailable. This does not require Earth Engine.
        if {"lat", "lon"}.issubset(floods.columns):
            subset = floods[
                floods.year.between(y0, y1)
            ].dropna(subset=["lat", "lon"])

            for _, record in subset.head(1500).iterrows():
                folium.CircleMarker(
                    location=[record["lat"], record["lon"]],
                    radius=3,
                    color="#bd0026",
                    fill=True,
                    fill_opacity=0.8,
                    tooltip=str(record.get("year", "Flood event")),
                ).add_to(map_object)

            st.info(
                "Earth Engine province boundaries are unavailable. "
                "Showing geocoded flood-event points where coordinates exist."
            )
        else:
            st.warning(
                "Earth Engine province boundaries are unavailable, and the "
                "flood dataset has no latitude/longitude columns to plot."
            )

    folium.LayerControl(collapsed=False).add_to(map_object)

    # Explicit width and a stable key help the Streamlit-Folium component
    # render consistently in hosted Streamlit deployments.
    map_output = st_folium(
        map_object,
        width=900,
        height=520,
        key="canada_flood_map",
        returned_objects=["last_active_drawing"],
    )

    clicked_province = (
        ((map_output or {}).get("last_active_drawing") or {})
        .get("properties", {})
        .get("ADM1_NAME")
    )

    if clicked_province and clicked_province in gaul_names:
        if clicked_province != province:
            st.session_state.province = clicked_province
            st.rerun()


with right:
    st.subheader(province)

    selected_count = counts.get(province, 0)
    metric_col1, metric_col2 = st.columns(2)

    metric_col1.metric("Records in period", selected_count)
    metric_col2.metric(
        "Rank among provinces",
        f"{sorted(counts.values(), reverse=True).index(selected_count) + 1} / {len(counts)}",
    )

    prediction_tab, records_tab = st.tabs(
        ["Flood likelihood", "Records"]
    )

    with prediction_tab:
        st.write(
            "Estimate how likely this area is to have a recorded flood event, "
            "based on its history."
        )

        if st.button(
            "🔮 Predict flood likelihood",
            type="primary",
            use_container_width=True,
        ):
            st.session_state.pred = (province, horizon)

        if st.session_state.get("pred", (None,))[0] == province:
            selected_horizon = st.session_state.pred[1]
            result = likelihood(province, selected_horizon)

            st.metric(
                f"Chance of at least one recorded flood in the next "
                f"{selected_horizon} year(s)",
                f"{result['p'] * 100:.0f}%",
            )
            st.progress(min(result["p"], 1.0))

            st.caption(
                f"Plausible range: {result['low'] * 100:.0f}%–"
                f"{result['high'] * 100:.0f}% "
                f"(long-run vs last-10-year rate) · {result['total']} records, "
                f"{result['years_with_events']} of {END - START + 1} years with events"
            )
            st.bar_chart(result["series"], height=160)

            st.session_state.pred_text = (
                f"Likelihood estimate: {result['p'] * 100:.0f}% chance of "
                f">=1 recorded flood in {selected_horizon} year(s) "
                f"(range {result['low'] * 100:.0f}-"
                f"{result['high'] * 100:.0f}%), from {result['total']} records."
            )

            with st.expander("How this is calculated"):
                st.markdown(
                    "- Counts recorded flood events per year for the province, 1980–2025.\n"
                    "- Rate = exponentially weighted average (half-life 10 years), "
                    "so recent years count more.\n"
                    "- Probability = 1 − e^(−rate × horizon), a Poisson assumption.\n"
                    "- This is a **statistical summary of historical records**, "
                    "not a hydrological forecast. Reporting practices changed "
                    "over time and affect counts."
                )

    with records_tab:
        rows = floods[
            (floods.province == province)
            & floods.year.between(y0, y1)
        ]
        display_rows = rows.drop(
            columns=[
                column
                for column in ("_key", "province")
                if column in rows.columns
            ]
        )

        st.dataframe(
            display_rows,
            height=300,
            use_container_width=True,
        )
        st.download_button(
            "Download records (CSV)",
            display_rows.to_csv(index=False).encode(),
            f"{province}_{y0}-{y1}_floods.csv",
            "text/csv",
        )


# --------------------------------------------------------------------------
# Chat
# --------------------------------------------------------------------------
st.divider()
st.subheader("💬 Flood assistant")
st.caption(
    "Knows the province, period and prediction you have selected. "
    "Answers come from the records, not live web search. Verify before citing."
)

if "chat" not in st.session_state:
    st.session_state.chat = []

context_key = (province, y0, y1)
if st.session_state.get("chat_ctx") != context_key:
    st.session_state.chat_ctx = context_key
    st.session_state.chat.append(
        {
            "role": "assistant",
            "content": (
                f"Now looking at **{province}**, {y0}–{y1} "
                f"({counts.get(province, 0)} records). Ask me anything."
            ),
        }
    )

chat_columns = st.columns(3)
suggestions = [
    "Summarize the flood history here",
    "Which years were worst?",
    "What does the likelihood mean?",
]
quick_question = None

for column, suggestion in zip(chat_columns, suggestions):
    if column.button(suggestion, use_container_width=True):
        quick_question = suggestion

for message in st.session_state.chat[-30:]:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])

user_question = (
    st.chat_input("Ask about floods in the selected area…")
    or quick_question
)

if user_question:
    st.session_state.chat.append(
        {"role": "user", "content": user_question}
    )

    with st.chat_message("user"):
        st.markdown(user_question)

    with st.chat_message("assistant"):
        with st.spinner("Thinking…"):
            history = [
                message
                for message in st.session_state.chat
                if message["role"] in ("user", "assistant")
            ]
            reply, error = ask_ai(
                history,
                build_context(province, y0, y1),
                st.session_state.get(
                    "pred_text",
                    "No prediction run yet.",
                ),
            )

        if reply:
            st.markdown(reply)
            st.session_state.chat.append(
                {"role": "assistant", "content": reply}
            )
        else:
            st.warning(error)

if st.sidebar.button("Clear chat"):
    st.session_state.chat = []
    st.rerun()
