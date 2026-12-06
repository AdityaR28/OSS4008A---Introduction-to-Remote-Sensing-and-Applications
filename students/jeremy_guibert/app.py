"""Canadian Railway Mapping Project - single-page Streamlit app."""
import json
import streamlit as st
import ee
import geemap.foliumap as geemap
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
m = geemap.Map(center=[57, -100], zoom=4, draw_export=False)
m.add_basemap("SATELLITE")
summary, fc_for_zoom = [], None

if not provs:
    st.warning("Select at least one province or territory in the sidebar.")
elif view == "Railway network":
    fc = ee.FeatureCollection(ASSETS + "NRWN_Canada_Combined").filter(ee.Filter.inList('province', provs))
    if statuses and len(statuses) < len(STATUSES): fc = fc.filter(ee.Filter.inList('STATUS', statuses))
    if uses and len(uses) < len(USES): fc = fc.filter(ee.Filter.inList('USETYPE', uses))
    if query:
        fc = fc.filter(search_filter(query, ['TRACKNAME', 'SUBDI1NAME', 'OPERATOENA', 'TRKUSR1ENA', 'TRKUSR2ENA']))
    m.addLayer(fc.style(color='FF0000', width=width), {}, "Railways")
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
            m.addLayer(sel.style(color=col, width=max(width, w)), {}, f"{name} priority")
    m.add_legend(title="Maintenance priority", legend_dict={
        'Low': '2ECC71', 'Moderate': 'F1C40F', 'High': 'E67E22', 'Critical': 'C0392B'})
    fc_for_zoom = fc
    summary = [("Scored operational track", f"{facts[(facts.province.isin(provs)) & (facts.status == 'Operational')].length_km.sum():,.0f} km")]

if fc_for_zoom is not None and (len(provs) < len(PROVINCES) or query):
    try:
        m.center_object(fc_for_zoom)
    except Exception:
        pass

# ------------------------------------------------------------------ layout
st.markdown("### Canadian Railway Mapping Project")
map_col, chat_col = st.columns([2, 1], gap="medium")

with map_col:
    if summary:
        cols = st.columns(len(summary) + 1)
        for c, (label, val) in zip(cols, summary): c.metric(label, val)
        cols[-1].metric("View", view)
    m.to_streamlit(height=620)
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
