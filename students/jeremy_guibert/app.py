"""Canadian Railway Mapping Project - single-page Streamlit app."""
import json
import streamlit as st
import ee
import folium
from streamlit_folium import st_folium
from chatbot import free_answer, facts, PROVINCES, BREAKS, METHOD_TEXT

st.set_page_config(page_title="Canadian Railway Mapping", page_icon="🚆", layout="wide")

PROJECT = "remote-sensing-course-project"
ASSETS = f"projects/{PROJECT}/assets/"
FACTORS = ['f_flood', 'f_slope', 'f_veg', 'f_freeze', 'f_fire']
STATUSES = ['Operational', 'Discontinued', 'Under Construction', 'Unknown']
USES = ['Freight', 'Freight and Passenger', 'Freight and Tourist', 'Passenger', 'Tourist', 'Unknown']


@st.cache_resource(show_spinner="Connecting to Google Earth Engine...")
def init_ee():
    info = dict(st.secrets["gcp_service_account"])
    creds = ee.ServiceAccountCredentials(info["client_email"], key_data=json.dumps(info))
    ee.Initialize(creds, project=PROJECT)
    return True


init_ee()


def search_filter(query, fields):
    variants = {query, query.lower(), query.upper(), query.title()}   # stringContains is case-sensitive
    return ee.Filter.Or(*[ee.Filter.stringContains(f, v) for f in fields for v in variants])


# ------------------------------------------------------------------ sidebar
with st.sidebar:
    st.title("🚆 Canadian Railways")
    view = st.radio("Map view", ["Railway network", "Maintenance priority"])
    provs = st.multiselect("Provinces / territories", list(PROVINCES), default=list(PROVINCES),
                           format_func=lambda c: f"{c} – {PROVINCES[c]}")
    query = st.text_input("Search", placeholder="Track, subdivision or operator (e.g. Kitchener, CN)").strip()
    if query.lower() == "cn": query = "Canadian National"
    if query.lower() == "cp": query = "Canadian Pacific"
    width = st.slider("Line width", 1, 8, 2)

    if view == "Railway network":
        statuses = st.multiselect("Status", STATUSES, default=STATUSES)
        uses = st.multiselect("Use type", USES, default=USES)
        weights, levels = None, None
    else:
        statuses, uses = None, None
        levels = st.multiselect("Show priority levels", ["Low", "Moderate", "High", "Critical"],
                                default=["Low", "Moderate", "High", "Critical"])
        with st.expander("Hazard weights (advanced)"):
            weights = {
                'f_flood': st.slider("Flood / water", 0.0, 1.0, 0.30, 0.05),
                'f_slope': st.slider("Slope", 0.0, 1.0, 0.20, 0.05),
                'f_veg': st.slider("Vegetation", 0.0, 1.0, 0.20, 0.05),
                'f_freeze': st.slider("Freeze-thaw", 0.0, 1.0, 0.15, 0.05),
                'f_fire': st.slider("Wildfire", 0.0, 1.0, 0.15, 0.05),
            }
            st.caption("Class breaks are calibrated to the default weights, so levels shift if you change them.")

# ------------------------------------------------------------------ map
def add_ee_layer(fmap, ee_image, name):
    """Draw an Earth Engine image as a folium tile layer."""
    tiles = ee_image.getMapId({})["tile_fetcher"].url_format
    folium.TileLayer(tiles=tiles, attr="Google Earth Engine", name=name, overlay=True, control=True).add_to(fmap)


def add_legend(fmap, title, entries):
    rows = "".join(
        f'<div><span style="background:#{c};display:inline-block;width:14px;height:14px;'
        f'margin-right:6px;border:1px solid #333"></span>{n}</div>' for n, c in entries.items())
    html = (f'<div style="position:fixed;bottom:30px;left:30px;z-index:9999;background:white;color:#222;'
            f'padding:8px 12px;border-radius:6px;font-size:13px;box-shadow:0 0 6px rgba(0,0,0,.4)">'
            f'<b>{title}</b>{rows}</div>')
    fmap.get_root().html.add_child(folium.Element(html))


def fit_to(fmap, fc):
    """Zoom the map to a feature collection (silently skip if empty or slow)."""
    try:
        ring = fc.geometry().bounds().getInfo()["coordinates"][0]
        lons, lats = [p[0] for p in ring], [p[1] for p in ring]
        fmap.fit_bounds([[min(lats), min(lons)], [max(lats), max(lons)]])
    except Exception:
        pass


m = folium.Map(location=[57, -100], zoom_start=4, tiles=None)
folium.TileLayer(
    tiles="https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
    attr="Esri, Maxar, Earthstar Geographics", name="Esri World Imagery").add_to(m)
summary, fc_for_zoom = [], None

if not provs:
    st.warning("Select at least one province or territory in the sidebar.")
elif view == "Railway network":
    fc = ee.FeatureCollection(ASSETS + "NRWN_Canada_Combined").filter(ee.Filter.inList('province', provs))
    if statuses and len(statuses) < len(STATUSES): fc = fc.filter(ee.Filter.inList('STATUS', statuses))
    if uses and len(uses) < len(USES): fc = fc.filter(ee.Filter.inList('USETYPE', uses))
    if query:
        fc = fc.filter(search_filter(query, ['TRACKNAME', 'SUBDI1NAME', 'OPERATOENA', 'TRKUSR1ENA', 'TRKUSR2ENA']))
    add_ee_layer(m, fc.style(color='FF0000', width=width), "Railways")
    fc_for_zoom = fc
    # length from the saved table (instant); not available when searching by text
    t = facts[facts.province.isin(provs) & facts.status.isin(statuses or STATUSES) & facts.use_type.isin(uses or USES)]
    summary = [("Length", f"{t.length_km.sum():,.0f} km")] if not query else [("Length", "see map")]
else:
    fc = (ee.FeatureCollection(ASSETS + "NRWN_Maintenance_Scores")
          .filter(ee.Filter.inList('province', provs)).filter(ee.Filter.notNull(FACTORS)))
    if query:
        fc = fc.filter(search_filter(query, ['TRACKNAME', 'SUBDI1NAME', 'OPERATOENA']))
    total_w = sum(weights.values()) or 1.0

    def add_priority(f):
        h = ee.Number(0)
        for k, w in weights.items():
            h = h.add(ee.Number(f.get(k)).multiply(w))
        return f.set('priority', h.divide(total_w).multiply(ee.Number(f.get('exposure'))).multiply(100))

    pf = fc.map(add_priority)
    bands = {'Low': (-1, BREAKS[0], '2ECC71', 1), 'Moderate': (BREAKS[0], BREAKS[1], 'F1C40F', 2),
             'High': (BREAKS[1], BREAKS[2], 'E67E22', 3), 'Critical': (BREAKS[2], 1000, 'C0392B', 4)}
    for name, (lo, hi, col, w) in bands.items():
        if name in levels:
            sel = pf.filter(ee.Filter.And(ee.Filter.gte('priority', lo), ee.Filter.lt('priority', hi)))
            add_ee_layer(m, sel.style(color=col, width=max(width, w)), f"{name} priority")
    add_legend(m, "Maintenance priority", {
        'Low': '2ECC71', 'Moderate': 'F1C40F', 'High': 'E67E22', 'Critical': 'C0392B'})
    fc_for_zoom = fc
    summary = [("Scored operational track", f"{facts[(facts.province.isin(provs)) & (facts.status == 'Operational')].length_km.sum():,.0f} km")]

if fc_for_zoom is not None and (len(provs) < len(PROVINCES) or query):
    fit_to(m, fc_for_zoom)

# ------------------------------------------------------------------ layout
st.markdown("### Canadian Railway Mapping Project")
map_col, chat_col = st.columns([2, 1], gap="medium")

with map_col:
    if summary:
        cols = st.columns(len(summary) + 1)
        for c, (label, val) in zip(cols, summary): c.metric(label, val)
        cols[-1].metric("View", view)
    folium.LayerControl(collapsed=True).add_to(m)
    st_folium(m, height=620, use_container_width=True, returned_objects=[])
    if view == "Maintenance priority":
        st.caption("Screening index from satellite and climate proxies – not an inspection result.")


@st.fragment
def chat_panel():
    st.subheader("Railway assistant")
    if "msgs" not in st.session_state:
        st.session_state.msgs = [{"role": "assistant", "content":
            "Hi! Ask me about railway lengths, operators, or maintenance priority. "
            "For example: *Which three subdivisions in BC are highest priority?*"}]
    box = st.container(height=540)
    q = st.chat_input("Ask about the railway network...")
    if q:
        st.session_state.msgs.append({"role": "user", "content": q})
        st.session_state.msgs.append({"role": "assistant", "content": free_answer(q)})
    with box:
        for msg in st.session_state.msgs:
            st.chat_message(msg["role"]).markdown(msg["content"])


with chat_col:
    chat_panel()

with st.expander("How the maintenance priority score works"):
    st.markdown(METHOD_TEXT)
    st.caption("Data: Natural Resources Canada, National Railway Network (NRWN). "
               "No Prince Edward Island or Nunavut data in the dataset.")
