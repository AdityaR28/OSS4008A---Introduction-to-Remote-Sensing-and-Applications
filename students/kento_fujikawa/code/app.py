"""Canada Flood Dashboard (Streamlit).

Entry point for deployment: code/app.py

Secrets (set in the host's private Streamlit settings, never in GitHub):
    OPENROUTER_API_KEY       key for the chat assistant
    EE_PROJECT               Earth Engine / Google Cloud project id
    EE_SERVICE_ACCOUNT_JSON  full JSON of an Earth Engine service account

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

st.set_page_config(page_title="Canada Flood Dashboard", page_icon="🌊", layout="wide")


def secret(name, default=None):
    try:
        return st.secrets.get(name, os.environ.get(name, default))
    except Exception:
        return os.environ.get(name, default)


def norm(s: str) -> str:
    s = str(s).split("/")[0]
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    return s.replace(" territory", "").strip()


# --------------------------------------------------------------------------
# Data loading
# --------------------------------------------------------------------------
@st.cache_data(show_spinner="Loading flood records…")
def load_floods() -> pd.DataFrame:
    path = next((p for p in DATA_CANDIDATES if p.exists()), None)
    if path is None:
        return pd.DataFrame()
    gdf = gpd.read_file(path, layer=LAYER)
    gdf = gdf[(gdf["year"] >= START) & (gdf["year"] <= END)].copy()
    gdf["_key"] = gdf["province_territory_description"].map(norm)
    if gdf.geometry is not None and not gdf.geometry.isna().all():
        pts = gdf.to_crs(4326).geometry
        gdf["lat"], gdf["lon"] = pts.y, pts.x
    return pd.DataFrame(gdf.drop(columns="geometry"))


@st.cache_resource(show_spinner="Connecting to Earth Engine…")
def _fetch_provinces():
    """Raises on failure, so failures are NOT cached (st.cache_resource skips exceptions)."""
    import ee

    project = secret("EE_PROJECT")
    sa_json = secret("EE_SERVICE_ACCOUNT_JSON")
    if sa_json:
        info = json.loads(sa_json) if isinstance(sa_json, str) else dict(sa_json)
        creds = ee.ServiceAccountCredentials(info["client_email"], key_data=json.dumps(info))
        ee.Initialize(creds, project=project)
    else:
        ee.Initialize(project=project)
    fc = (ee.FeatureCollection("FAO/GAUL/2015/level1")
          .filter(ee.Filter.eq("ADM0_NAME", "Canada"))
          .map(lambda f: f.simplify(5000)))
    return fc.getInfo()


def load_provinces():
    """Province polygons (FAO GAUL) as GeoJSON via Earth Engine. None on failure."""
    try:
        st.session_state.pop("ee_error", None)
        return _fetch_provinces()
    except Exception as e:  # noqa: BLE001
        st.session_state["ee_error"] = f"{type(e).__name__}: {e}"
        return None


floods = load_floods()
provinces = load_provinces()

if floods.empty:
    st.error("Flood data not found. Add `historical_flood_event_en.gpkg` to the `data/` folder.")
    st.stop()

if provinces:
    gaul_names = sorted({f["properties"]["ADM1_NAME"] for f in provinces["features"]})
else:
    gaul_names = sorted(floods["province_territory_description"].dropna().map(lambda s: str(s).split("/")[0].strip()).unique())
gaul_by_norm = {norm(n): n for n in gaul_names}
floods["province"] = floods["_key"].map(gaul_by_norm)

# --------------------------------------------------------------------------
# Helpers: counts, likelihood model
# --------------------------------------------------------------------------
def counts_for(y0, y1) -> dict:
    sub = floods[(floods.year >= y0) & (floods.year <= y1)]
    c = sub["province"].value_counts()
    return {n: int(c.get(n, 0)) for n in gaul_names}


def likelihood(province: str, horizon: int):
    """Probability of >=1 recorded flood event within `horizon` years.

    Poisson model on annual record counts. Rate = exponentially weighted mean
    (half-life 10 years, so recent decades matter more). Range uses the
    long-run mean (low/high of the two) and the last-10-year mean.
    """
    years = np.arange(START, END + 1)
    s = floods[floods.province == province].groupby("year").size()
    y = np.array([s.get(yr, 0) for yr in years], dtype=float)
    w = 0.5 ** ((END - years) / 10.0)
    lam_w = float((y * w).sum() / w.sum())
    lam_all = float(y.mean())
    lam_recent = float(y[-10:].mean())
    p = lambda lam: 1 - np.exp(-lam * horizon)
    lo, hi = sorted([p(lam_all), p(lam_recent)])
    return {"p": float(p(lam_w)), "low": float(lo), "high": float(hi),
            "rate": lam_w, "years_with_events": int((y > 0).sum()), "total": int(y.sum()),
            "series": pd.Series(y, index=years)}


# --------------------------------------------------------------------------
# AI: OpenRouter chat
# --------------------------------------------------------------------------
def build_context(province, y0, y1) -> str:
    rows = floods[(floods.province == province) & (floods.year.between(y0, y1))]
    by_year = rows.groupby("year").size().to_dict()
    cols = [c for c in rows.columns if c not in ("_key", "province", "lat", "lon", "province_territory_description")]
    sample = rows[cols].head(25).to_csv(index=False)
    return (f"Selected province: {province}\nPeriod: {y0}-{y1}\n"
            f"Records in period: {len(rows)}\nRecords per year: {by_year}\n"
            f"Sample of records (CSV, max 25):\n{sample}")


def ask_ai(messages, context, pred_text):
    key = secret("OPENROUTER_API_KEY")
    if not key:
        return None, "OPENROUTER_API_KEY is not set in the host's private settings."
    system = (
        "You are a flood-data assistant inside a dashboard of historical flood records for Canada. "
        "Answer using ONLY the dashboard context below plus well-established general knowledge. "
        "You have no web access: never invent event names, dates, damages or casualties. "
        "If the records do not contain something, say so. Be concise (under 150 words unless asked). "
        "The likelihood figure is a simple statistical estimate from recorded events, not a forecast.\n\n"
        f"{context}\n\n{pred_text}")
    payload = {"model": CHAT_MODEL, "temperature": 0.3,
               "messages": [{"role": "system", "content": system}] + messages[-10:]}
    headers = {"Authorization": f"Bearer {key}", "Content-Type": "application/json"}
    err = ""
    for attempt in range(3):
        try:
            r = requests.post(OPENROUTER_URL, headers=headers, json=payload, timeout=60)
            if r.status_code == 200:
                return r.json()["choices"][0]["message"]["content"], None
            err = f"Provider returned {r.status_code}."
            if r.status_code not in (429, 500, 502, 503, 504):
                break
        except requests.RequestException as e:
            err = f"Network error: {e}"
        time.sleep(1.5 * (attempt + 1))
    return None, err + " The free provider may be busy; the records and prediction above still work."


# --------------------------------------------------------------------------
# Sidebar controls
# --------------------------------------------------------------------------
st.title("🌊 Canada Historical Flood Dashboard")
st.caption(f"Flood records {START}–{END} · click a province on the map or pick one in the sidebar")

with st.sidebar:
    st.header("Controls")
    view = st.radio("View", ["Total counts", "By decade", "By 5 years", "By year"])
    if view == "Total counts":
        y0, y1 = st.slider("Years", START, END, (START, END))
    else:
        step = {"By decade": 10, "By 5 years": 5, "By year": 1}[view]
        if view == "By decade":
            periods = [(1980, 1989), (1990, 1999), (2000, 2009), (2010, 2019), (2020, 2025)]
        else:
            periods = [(s, min(s + step - 1, END)) for s in range(START, END + 1, step)]
        lab = [str(a) if a == b else f"{a}–{b}" for a, b in periods]
        pick = st.select_slider("Period", options=lab, value=lab[0])
        y0, y1 = periods[lab.index(pick)]

    if "province" not in st.session_state:
        st.session_state.province = gaul_names[0]
    prov_choice = st.selectbox("Province / territory", gaul_names,
                               index=gaul_names.index(st.session_state.province))
    st.session_state.province = prov_choice
    horizon = st.select_slider("Prediction horizon (years)", [1, 3, 5, 10], value=1)
    with st.expander("Earth Engine status", expanded=not provinces):
        if provinces:
            st.success("Connected")
        else:
            st.error(st.session_state.get("ee_error", "Not connected"))
            st.caption("Has EE_PROJECT / EE_SERVICE_ACCOUNT_JSON been saved in Secrets? "
                       "Does the service account have the Earth Engine roles?")

province = st.session_state.province
counts = counts_for(y0, y1)

# --------------------------------------------------------------------------
# Layout: map | details
# --------------------------------------------------------------------------
left, right = st.columns([3, 2], gap="large")

with left:
    st.subheader(f"Flood records, {y0}–{y1}" if y0 != y1 else f"Flood records, {y0}")
    m = folium.Map(location=[56.1, -96], zoom_start=3, tiles="cartodbpositron")
    vmax = max(max(counts.values()), 1)
    if provinces:
        import branca.colormap as cm
        cmap = cm.LinearColormap(["#ffffcc", "#fd8d3c", "#bd0026"], vmin=0, vmax=vmax,
                                 caption="Flood records")
        def style(f):
            n = counts.get(f["properties"]["ADM1_NAME"], 0)
            sel = f["properties"]["ADM1_NAME"] == province
            return {"fillColor": cmap(n), "color": "#000" if sel else "#555",
                    "weight": 3 if sel else 0.7, "fillOpacity": 0.75}
        folium.GeoJson(provinces, style_function=style,
                       tooltip=folium.GeoJsonTooltip(fields=["ADM1_NAME"], aliases=["Province:"])
                       ).add_to(m)
        cmap.add_to(m)
    elif "lat" in floods:
        sub = floods[floods.year.between(y0, y1)].dropna(subset=["lat", "lon"])
        for _, r in sub.head(1500).iterrows():
            folium.CircleMarker([r.lat, r.lon], radius=3, color="#bd0026", fill=True).add_to(m)
        st.info("Earth Engine unavailable, showing points instead of province shading.")
    out = st_folium(m, height=520, use_container_width=True, returned_objects=["last_active_drawing"])
    clicked = ((out or {}).get("last_active_drawing") or {}).get("properties", {}).get("ADM1_NAME")
    if clicked and clicked != province:
        st.session_state.province = clicked
        st.rerun()

with right:
    st.subheader(province)
    n_sel = counts.get(province, 0)
    c1, c2 = st.columns(2)
    c1.metric("Records in period", n_sel)
    c2.metric("Rank among provinces", f"{sorted(counts.values(), reverse=True).index(n_sel) + 1} / {len(counts)}")

    tab_pred, tab_data = st.tabs(["Flood likelihood", "Records"])

    with tab_pred:
        st.write("Estimate how likely this area is to have a recorded flood event, based on its history.")
        if st.button("🔮 Predict flood likelihood", type="primary", use_container_width=True):
            st.session_state.pred = (province, horizon)
        if st.session_state.get("pred", (None,))[0] == province:
            h = st.session_state.pred[1]
            res = likelihood(province, h)
            st.metric(f"Chance of at least one recorded flood in the next {h} year(s)",
                      f"{res['p']*100:.0f}%")
            st.progress(min(res["p"], 1.0))
            st.caption(f"Plausible range: {res['low']*100:.0f}%–{res['high']*100:.0f}% "
                       f"(long-run vs last-10-year rate) · {res['total']} records, "
                       f"{res['years_with_events']} of {END-START+1} years with events")
            st.bar_chart(res["series"], height=160)
            st.session_state.pred_text = (
                f"Likelihood estimate: {res['p']*100:.0f}% chance of >=1 recorded flood in {h} year(s) "
                f"(range {res['low']*100:.0f}-{res['high']*100:.0f}%), from {res['total']} records.")
            with st.expander("How this is calculated"):
                st.markdown(
                    "- Counts recorded flood events per year for the province, 1980–2025.\n"
                    "- Rate = exponentially weighted average (half-life 10 years), so recent years count more.\n"
                    "- Probability = 1 − e^(−rate × horizon), a Poisson assumption.\n"
                    "- This is a **statistical summary of historical records**, not a hydrological forecast. "
                    "Reporting practices changed over time and affect counts.")

    with tab_data:
        rows = floods[(floods.province == province) & floods.year.between(y0, y1)]
        show = rows.drop(columns=[c for c in ("_key", "province") if c in rows.columns])
        st.dataframe(show, height=300, use_container_width=True)
        st.download_button("Download records (CSV)", show.to_csv(index=False).encode(),
                           f"{province}_{y0}-{y1}_floods.csv", "text/csv")

# --------------------------------------------------------------------------
# Chat
# --------------------------------------------------------------------------
st.divider()
st.subheader("💬 Flood assistant")
st.caption("Knows the province, period and prediction you have selected. Answers come from the records, "
           "not live web search. Verify before citing.")

if "chat" not in st.session_state:
    st.session_state.chat = []
ctx_key = (province, y0, y1)
if st.session_state.get("chat_ctx") != ctx_key:
    st.session_state.chat_ctx = ctx_key
    st.session_state.chat.append({"role": "assistant",
        "content": f"Now looking at **{province}**, {y0}–{y1} ({counts.get(province, 0)} records). Ask me anything."})

cols = st.columns(3)
suggestions = ["Summarize the flood history here", "Which years were worst?", "What does the likelihood mean?"]
quick = None
for c, s in zip(cols, suggestions):
    if c.button(s, use_container_width=True):
        quick = s

for msg in st.session_state.chat[-30:]:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])

user_q = st.chat_input("Ask about floods in the selected area…") or quick
if user_q:
    st.session_state.chat.append({"role": "user", "content": user_q})
    with st.chat_message("user"):
        st.markdown(user_q)
    with st.chat_message("assistant"):
        with st.spinner("Thinking…"):
            hist = [m for m in st.session_state.chat if m["role"] in ("user", "assistant")]
            reply, err = ask_ai(hist, build_context(province, y0, y1),
                                st.session_state.get("pred_text", "No prediction run yet."))
        if reply:
            st.markdown(reply)
            st.session_state.chat.append({"role": "assistant", "content": reply})
        else:
            st.warning(err)

if st.sidebar.button("Clear chat"):
    st.session_state.chat = []
    st.rerun()
