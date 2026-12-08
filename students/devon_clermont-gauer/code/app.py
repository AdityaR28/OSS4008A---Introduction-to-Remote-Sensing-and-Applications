"""
Project 11 (OSS4008A): Water Bodies of Canada - local web app (Streamlit).

Same AI as the Colab dashboard, run on your own computer:
    streamlit run app.py
Uses the shared modules in this folder: water_ai (U-Net detection), water_classify
(lakes / rivers / ponds), water_search (chat search) and water_layers (reference layers).
Setup steps are in the README (Local web app).
"""
import base64, io, math, os, time
import numpy as np
import streamlit as st
import folium
from folium.plugins import Draw
from branca.element import MacroElement
from jinja2 import Template
from streamlit_folium import st_folium
from PIL import Image
from scipy import ndimage as ndi
import ee

import water_ai
from water_classify import classify_water, summary_text, LAKE, RIVER, POND, COLORS
from water_search import parse_request, find_place, crop_to_part, HELP_TEXT

# --- Settings ---
EE_PROJECT = os.environ.get('EE_PROJECT', 'YOUR-PROJECT-ID')   # your Earth Engine Cloud project
HERE = os.path.dirname(os.path.abspath(__file__))
MODEL_PATH = os.path.join(HERE, 'models', 'unet_resnet34_best.pth')   # downloaded on first run (not in GitHub)
MODEL_ID = '1ZvIHmtM5tdOvZHpJC5JdmKNEVgkQbkL4'                         # Google Drive file ID of the model
STATS_PATH = os.path.join(HERE, 'band_stats.json')

LIMIT_KM2 = 20000         # largest area the AI will scan
CLASSIFY_KM2 = 1600       # classification needs 10-20 m resolution (up to ~1,600 km²)
SEARCH_KM2 = 400          # large places are scanned around their centre at full 10 m detail
MAX_RESULTS = 20          # results kept on the map (oldest removed first)
MAP_W, MAP_H = 1100, 620  # approximate map size in pixels (used to pick the zoom for searches)
TYPE_CODES = {'lakes': LAKE, 'rivers': RIVER, 'ponds': POND}
FILTERS = {'All types': (LAKE, RIVER, POND), 'Only lakes': (LAKE,), 'Only rivers': (RIVER,), 'Only ponds': (POND,)}
ESRI = 'https://server.arcgisonline.com/ArcGIS/rest/services'

st.set_page_config(page_title='Water Bodies of Canada', page_icon='💧', layout='wide')


# --- Start-up (runs once, then cached) ---
@st.cache_resource(show_spinner='Connecting to Earth Engine and loading the AI model...')
def start_up():
    ee.Initialize(project=EE_PROJECT)
    if not os.path.exists(MODEL_PATH):
        import gdown
        os.makedirs(os.path.dirname(MODEL_PATH), exist_ok=True)
        gdown.download(id=MODEL_ID, output=MODEL_PATH, quiet=False)
    water_ai.load_model(MODEL_PATH, STATS_PATH)
    return water_ai._device


PROVINCES = {'alberta', 'british columbia', 'manitoba', 'new brunswick', 'newfoundland and labrador',
             'nova scotia', 'ontario', 'prince edward island', 'quebec', 'québec', 'saskatchewan',
             'northwest territories', 'nunavut', 'yukon'}
PROVINCE_LAYER = 'FAO/GAUL_SIMPLIFIED_500m/2015/level1'      # province and territory boundaries


def province_shape(lat, lon):
    """Boundary of the Canadian province or territory containing this point."""
    return (ee.FeatureCollection(PROVINCE_LAYER).filter(ee.Filter.eq('ADM0_NAME', 'Canada'))
            .filterBounds(ee.Geometry.Point([lon, lat])).geometry())


@st.cache_data(ttl=3 * 3600, show_spinner=False)
def reference_tiles(name, province=None):
    """Earth Engine tile URL for a reference layer (cached; Earth Engine tile links expire after a few hours).
    province: (name, lat, lon) to show the layer only inside that province, with its outline."""
    from water_layers import get_overview_layer, get_rivers_layer
    img, vis, label = {'All water (reference)': get_overview_layer,
                       'Rivers (reference)': get_rivers_layer}[name]()
    if not province:
        return [img.getMapId(vis)['tile_fetcher'].url_format], label
    shape = province_shape(province[1], province[2])
    inside = img.clip(shape) if isinstance(img, ee.Image) else img.filterBounds(shape)   # province only
    outline = ee.Image().byte().paint(ee.FeatureCollection([ee.Feature(shape)]), 1, 2)   # white border
    return [inside.getMapId(vis)['tile_fetcher'].url_format,
            outline.getMapId({'palette': ['ffffff']})['tile_fetcher'].url_format], f'{label}, {province[0]}'



# --- Session state (one per browser tab) ---
ss = st.session_state
defaults = {'chat': [('assistant', "Hi! Ask me about water anywhere in Canada, e.g. *lakes in Algonquin Park* "
                                   "or *rivers near Winnipeg*. You can also pan to an area and click **Scan view**, "
                                   "or draw a box with the square tool and click **Scan drawn box**.")],
            'results': [], 'center': [60.0, -95.0], 'zoom': 4, 'view': None, 'drawn': None,
            'auto': False, 'filter': 'All types', 'reference': 'Base map', 'now': ([60.0, -95.0], 4)}
REFERENCES = ['Base map', 'All water (reference)', 'Rivers (reference)']
for k, v in defaults.items():
    ss.setdefault(k, v)


def say(text):
    ss.chat.append(('assistant', text))


# --- Area helpers (boxes are (south, west, north, east)) ---
def box_km2(b):
    s, w, n, e = b
    return (n - s) * 111 * (e - w) * 111 * math.cos(math.radians((s + n) / 2))

def overlap(a, b):
    """Fraction of box b that lies inside box a."""
    s, w, n, e = max(a[0], b[0]), max(a[1], b[1]), min(a[2], b[2]), min(a[3], b[3])
    return 0.0 if n <= s or e <= w else box_km2((s, w, n, e)) / box_km2(b)

def expected_res(b):
    return min(60, max(10, 10 * math.sqrt(box_km2(b) / 400)))

_y = lambda la: math.log(math.tan(math.pi / 4 + math.radians(la) / 2))       # Web Mercator y
_lat = lambda y: math.degrees(2 * math.atan(math.exp(y)) - math.pi / 2)

def map_px():
    """Size of the map on screen in pixels (measured from the last view; estimate until then)."""
    return ss.get('map_px', (MAP_W, MAP_H))

def zoom_for(b):
    """Map centre and the closest zoom that shows the whole box."""
    s, w, n, e = b
    px_w, px_h = map_px()
    z_lon = math.log2(360 * px_w / (256 * max(e - w, 1e-6)))
    z_lat = math.log2(2 * math.pi * px_h / (256 * max(_y(n) - _y(s), 1e-9)))
    return [(s + n) / 2, (w + e) / 2], max(3, min(15, int(min(z_lon, z_lat))))

def screen_box(center, zoom):
    """The area the map shows at this centre and zoom, as (south, west, north, east)."""
    px_w, px_h = map_px()
    dlon = 360 * px_w / (256 * 2 ** zoom) / 2
    dy = 2 * math.pi * px_h / (256 * 2 ** zoom) / 2
    yc = _y(center[0])
    return (_lat(yc - dy), center[1] - dlon, _lat(yc + dy), center[1] + dlon)


# --- Drawing results ---
FILL_ALPHA, EDGE_ALPHA, MAX_SIDE_PX = 130, 235, 3000

def render_layers(classes, colors, show):
    """Smooth, semi-transparent water shapes with darker outlines (same as the Colab dashboard)."""
    h, w = classes.shape
    f = max(1, min(3, int(MAX_SIDE_PX / max(h, w))))           # enlarge small scans for smoother curves
    rgba = np.zeros((h * f, w * f, 4), np.uint8)
    for k in show:
        mask = classes == k
        if not mask.any():
            continue
        big = ndi.zoom(mask.astype(np.float32), f, order=1)
        big = ndi.gaussian_filter(big, sigma=0.6 * f + 0.4)     # round off the pixel stair-steps
        shape = big > 0.5
        edge = shape & ~ndi.binary_erosion(shape, iterations=max(1, f // 2 + 1))
        r, g, b = colors[k]
        rgba[shape] = (r, g, b, FILL_ALPHA)
        rgba[edge] = (int(r * 0.55), int(g * 0.55), int(b * 0.55), EDGE_ALPHA)
    return rgba

def overlay_url(res, types):
    """PNG data URL for one result under the current filter (cached on the result)."""
    key = ('img', types)
    if key not in res:
        if res['classes'] is not None:
            rgba = render_layers(res['classes'], COLORS, types)
        else:                                                    # rough scan: all water in cyan
            rgba = render_layers(res['water'].astype(np.uint8), {1: COLORS[RIVER]}, (1,))
        buf = io.BytesIO()
        Image.fromarray(rgba).save(buf, format='PNG', compress_level=1)
        res[key] = 'data:image/png;base64,' + base64.b64encode(buf.getvalue()).decode()
    return res[key]


# --- Scanning ---
def run_scan(b, where):
    """Run the AI on box b, classify it if detailed enough, and add it to the map.
    A newer interaction (moving the map, a new search) stops this scan at its next progress update."""
    km2 = box_km2(b)
    if km2 > LIMIT_KM2:
        say(f'The {where} is about {km2:,.0f} km²: too large for AI detection (limit {LIMIT_KM2:,} km²). Zoom in or draw a smaller box.')
        return
    bar = progress_slot.progress(0.0, text=f'Scanning the {where}...')
    water_ai.progress_hook = lambda stage, frac: bar.progress(
        (0.6 * frac) if stage == 'download' else (0.6 + 0.35 * frac),
        text=f"{'Downloading imagery' if stage == 'download' else 'AI detecting water'} ({where})...")
    t = time.time()
    try:
        region = ee.Geometry.Rectangle([b[1], b[0], b[3], b[2]])
        water, bounds, water_km2, res = water_ai.detect_water_ai(region, max_km2=LIMIT_KM2)
        bar.progress(0.97, text='Sorting into lakes, rivers and ponds...')
        classified = classify_water(water, res, lake_hint=water_ai.last_lake_hint)
    except Exception as e:
        bar.empty()
        say(f'Could not analyse the {where}: {e}')
        return
    finally:
        water_ai.progress_hook = None
    bar.empty()
    # Replace earlier results that this scan mostly covers, so overlapping layers don't stack and look darker
    ss.results = [r for r in ss.results if overlap(b, r['box']) < 0.5]
    ss.results.append({'box': b, 'bounds': bounds, 'res': res, 'water': water, 'time': time.time(),
                       'classes': classified[0] if classified else None})
    newest = sorted(ss.results, key=lambda r: r['time'])[-MAX_RESULTS:]          # keep the newest results
    ss.results = sorted(newest, key=lambda r: -r['res'])                       # finer scans drawn on top
    msg = f'AI found {water_km2:.2f} km² of water in the {where} at {res} m resolution ({time.time() - t:.0f} s).'
    if classified:
        msg += f'  \n{summary_text(classified[1])}.'
    else:
        msg += ' Shown as all water (rough): zoom in closer (≤ ~1,600 km²) to sort it into lakes, rivers and ponds.'
    say(msg)

def covered(b):
    """True if an earlier result already covers this view at the same or finer detail."""
    return any(overlap(r['box'], b) > 0.9 and r['res'] <= expected_res(b) + 0.5 for r in ss.results)


# --- Chat ---
def handle_chat(text):
    ss.chat.append(('user', text))
    req = parse_request(text)
    if req['command'] == 'help':
        say(HELP_TEXT.replace('<i>', '*').replace('</i>', '*').replace('<br>', '  \n'))
        return
    if req['command'] == 'clear':
        ss.results = []
        say('Cleared the AI results.')
        return
    if req['types']:
        ss.filter = ss.filter_w = {('lakes',): 'Only lakes', ('rivers',): 'Only rivers',
                     ('ponds',): 'Only ponds'}.get(tuple(req['types']), 'All types')
    if req['command'] == 'scan' or (not req['place'] and not req['types']):
        if req['command'] != 'scan':
            say("I didn't catch a place or water type. Type *help* for examples.")
            return
        if ss.view:
            run_scan(ss.view, 'current view')
        return
    if not req['place']:
        say(f"Showing {' and '.join(req['types'])}.")
        return

    place = find_place(req['place'])
    if place is None:
        say(f"I couldn't find \"{req['place']}\" in Canada. Try a different spelling or a nearby town.")
        return
    short = place['name'].split(',')[0]
    b = crop_to_part(place['south'], place['west'], place['north'], place['east'], req.get('part'),
                     place['lat'], place['lon'])
    if req.get('part') == 'centre':
        short = f'downtown {short}'
    elif req.get('part'):
        short = f"{req['part']} {short}"
    area = box_km2(b)
    if area > LIMIT_KM2 and short.lower() in PROVINCES:
        # Province or territory: too large for the AI, so show a reference layer for just that province
        layer = 'Rivers (reference)' if req['types'] == ['rivers'] else 'All water (reference)'
        ss.reference = ss.ref_w = layer
        ss.province = (short, place['lat'], place['lon'])
        ss.center, ss.zoom = zoom_for(b)
        ss.goto = True
        say(f'{short} is about {area:,.0f} km², too large for AI detection (limit {LIMIT_KM2:,} km²), so I am '
            f'showing the {layer[:-12].lower()} reference layer for {short} ({"HydroSHEDS" if "Rivers" in layer else "JRC"}, '
            'not AI output). Zoom in and click Scan view for AI detection; switch Reference to '
            'Base map first if you want to see only the AI results.')
        return
    if area > LIMIT_KM2:
        ss.center, ss.zoom = zoom_for(b)
        ss.goto = True
        say(f'{short} is about {area:,.0f} km², too large to scan at once. I zoomed there: '
            'zoom in on a part of it and click Scan view.')
        return
    # Zoom to the place, closer if needed so the screen is small enough to classify (<= ~1,600 km²),
    # then scan exactly what the screen shows, so the scan always fills the view.
    center, zoom = zoom_for(b)
    if not req.get('part'):
        center = [place['lat'], place['lon']]              # main point (e.g. downtown) rather than box middle
    while zoom < 15 and box_km2(screen_box(center, zoom)) > CLASSIFY_KM2:
        zoom += 1
    view = screen_box(center, zoom)
    ss.center, ss.zoom, ss.goto = center, zoom, True       # move the map to the searched place
    run_scan(view, short)
    if overlap(view, b) < 0.9:                             # the place is bigger than the screen
        say(f'{short} is about {area:,.0f} km², so I scanned the ~{box_km2(view):,.0f} km² on screen around its '
            'centre. Pan around and click Scan view (or turn on Auto AI) to see more.')


# ============================ Page ============================
st.markdown("""<style>
  #MainMenu, header[data-testid="stHeader"], footer {visibility: hidden; height: 0;}
  .block-container {padding: 1rem 1.5rem 0.5rem 1.5rem; max-width: 100%;}
  .app-title {display:flex; align-items:baseline; gap:14px; margin:0 0 0.6rem 0;}
  .app-title h1 {font-size:1.7rem; font-weight:700; margin:0; padding:0;}
  .app-title .sub {opacity:0.65; font-size:0.95rem;}
  .group-label {font-size:0.95rem; font-weight:600; margin:0 0 2px 0;}
  .legend {display:flex; gap:14px; align-items:center; font-size:0.9rem; margin-top:4px;}
  .legend i {display:inline-block; width:13px; height:13px; border-radius:3px; margin-right:5px; vertical-align:-1px;}
  .footnote {opacity:0.55; font-size:0.75rem; margin-top:0.3rem;}
</style>""", unsafe_allow_html=True)

try:
    device = start_up()
except Exception as e:
    st.error(f'Start-up failed: {e}\n\nCheck EE_PROJECT and that you ran `earthengine authenticate` (see README).')
    st.stop()

st.markdown('<div class="app-title"><h1>Water Bodies of Canada</h1>'
            '<span class="sub">Project 11 · AI detection of lakes, rivers and ponds from Sentinel-2 imagery</span></div>',
            unsafe_allow_html=True)

# Layout: top row = chat history | map (same height); bottom row = chat input | map buttons
CHAT_RATIO = [1, 2.9]
chat_col, map_col = st.columns(CHAT_RATIO, gap='medium')
with chat_col:
    chat_box = st.container(border=True, height=MAP_H)
with map_col:
    map_slot = st.container()
    progress_slot = st.empty()
input_col, toolbar = st.columns(CHAT_RATIO, gap='medium', vertical_alignment='top')
with input_col:
    prompt = st.chat_input('e.g. lakes in Algonquin Park')

if prompt:
    handle_chat(prompt)                      # may set the filter, zoom to a place and scan it

# --- Map buttons: reference layers | AI | filter + legend ---
ss.setdefault('ref_w', ss.reference)
ss.setdefault('filter_w', ss.filter)
with toolbar:
    c1, c2, c3 = st.columns([1.1, 1.7, 1.9], gap='large', vertical_alignment='top')
    with c1:
        old_reference = ss.reference
        ss.reference = st.radio('Reference', REFERENCES, key='ref_w')
        if ss.reference != old_reference:
            ss.province = None                   # chosen by hand: show the layer for all of Canada
    with c2:
        st.markdown('<div class="group-label">AI</div>', unsafe_allow_html=True)
        a1, a2 = st.columns(2)
        scan_view = a1.button('Scan view', use_container_width=True)
        scan_box = a2.button('Scan drawn box', use_container_width=True)
        a3, a4 = st.columns(2, vertical_alignment='center')
        ss.auto = a3.toggle('Auto AI', value=ss.auto, help='Scan automatically when you stop moving the map '
                                                           '(close-up views up to ~1,600 km²).')
        clear = a4.button('Clear', use_container_width=True)
    with c3:
        ss.filter = st.radio('Filter', list(FILTERS), key='filter_w', horizontal=True)
        st.markdown('<div class="legend">'
                    + ''.join(f'<span><i style="background:rgb{COLORS[c]}"></i>{n}</span>'
                              for n, c in (('Lakes', LAKE), ('Rivers', RIVER), ('Ponds', POND)))
                    + '</div>', unsafe_allow_html=True)
        st.caption(f"AI running on {'GPU' if device == 'cuda' else 'CPU (slower; tiles not overlapped)'}.")

# --- Buttons ---
if clear:
    ss.results = []
    say('Cleared the AI results.')
if scan_view and ss.view:
    run_scan(ss.view, 'current view')
if scan_box:
    if ss.drawn:
        run_scan(ss.drawn, 'drawn box')
    else:
        say('Draw a box first with the square tool on the left of the map.')

# --- Map ---
# The map is rebuilt when its layers change (new result, filter, reference layer). It is rebuilt at the
# current view, except after a search, which moves it to the place found.
layers_sig = (ss.reference, ss.get('province'), ss.filter, tuple(r['time'] for r in ss.results))
if ss.pop('goto', False):
    pass
elif layers_sig != ss.get('layers_sig'):
    ss.center, ss.zoom = ss.now
ss.layers_sig = layers_sig
m = folium.Map(location=ss.center, zoom_start=ss.zoom, tiles=None, control_scale=True, max_zoom=18)
folium.TileLayer(f'{ESRI}/World_Imagery/MapServer/tile/{{z}}/{{y}}/{{x}}', attr='Esri, Maxar, Earthstar Geographics',
                 name='Base map').add_to(m)
if ss.reference != 'Base map':
    try:
        urls, label = reference_tiles(ss.reference, ss.get('province'))
        for url in urls:                         # the layer, plus the province outline if one was searched
            folium.TileLayer(url, attr='Google Earth Engine (JRC / HydroSHEDS / FAO GAUL)', name=label,
                             overlay=True).add_to(m)
    except Exception as e:
        st.toast(f'Reference layer unavailable: {e}')
folium.map.CustomPane('labels', z_index=650, pointer_events=False).add_to(m)   # place names above the water
folium.TileLayer(f'{ESRI}/Reference/World_Boundaries_and_Places/MapServer/tile/{{z}}/{{y}}/{{x}}',
                 attr='Esri', name='Labels', overlay=True, pane='labels').add_to(m)
Draw(draw_options={'rectangle': {'shapeOptions': {'color': '#ffcc00'}}, 'polyline': False, 'polygon': False,
                   'circle': False, 'marker': False, 'circlemarker': False},
     edit_options={'edit': False}).add_to(m)
class BoxSizeColours(MacroElement):
    """Colours a drawn box by size and labels it with its area:
    green = classified (lakes / rivers / ponds), orange = rough water only, red = too large to scan."""
    _template = Template('''{% macro script(this, kwargs) %}
        {{ this._parent.get_name() }}.on('draw:created', function (e) {
            var b = e.layer.getBounds(), s = b.getSouth(), n = b.getNorth();
            var km2 = (n - s) * 111 * (b.getEast() - b.getWest()) * 111 * Math.cos((s + n) / 2 * Math.PI / 180);
            var c = km2 > {{ this.limit }} ? '#e53935' : (km2 > {{ this.classify }} ? '#fb8c00' : '#2e7d32');
            var note = km2 > {{ this.limit }} ? 'too large to scan' :
                       (km2 > {{ this.classify }} ? 'rough water only' : 'lakes / rivers / ponds');
            e.layer.setStyle({color: c, fillColor: c, fillOpacity: 0.12, weight: 3});
            e.layer.bindTooltip(Math.round(km2).toLocaleString() + ' km²: ' + note,
                                {permanent: true, direction: 'center'}).openTooltip();
        });
    {% endmacro %}''')

    def __init__(self, limit, classify):
        super().__init__()
        self.limit, self.classify = limit, classify

BoxSizeColours(LIMIT_KM2, CLASSIFY_KM2).add_to(m)

types = FILTERS[ss.filter]
for r in ss.results:                                         # AI results, finer scans on top
    folium.raster_layers.ImageOverlay(overlay_url(r, types), bounds=[list(r['bounds'][0]), list(r['bounds'][1])],
                                      interactive=False, name='Water (AI)').add_to(m)

with map_slot:
    # A new key whenever the layers change makes the map redraw at once (reusing one key showed
    # the previous filter until the next click)
    out = st_folium(m, height=MAP_H, use_container_width=True, key=f'map_{abs(hash(layers_sig))}',
                    returned_objects=['bounds', 'center', 'zoom', 'last_active_drawing'])

# --- Read the map back ---
if out and out.get('bounds') and (out['bounds'].get('_southWest') or {}).get('lat') is not None:
    sw, ne = out['bounds']['_southWest'], out['bounds']['_northEast']
    new_view = (sw['lat'], sw['lng'], ne['lat'], ne['lng'])
    moved = ss.view is None or overlap(ss.view, new_view) < 0.95 or abs(box_km2(ss.view) / box_km2(new_view) - 1) > 0.1
    ss.view = new_view
    if out.get('center') and out.get('zoom'):
        ss.now = ([out['center']['lat'], out['center']['lng']], out['zoom'])
        z = 256 * 2 ** out['zoom']                         # measure the map's real size on screen
        ss.map_px = (round((new_view[3] - new_view[1]) / 360 * z),
                     round((_y(new_view[2]) - _y(new_view[0])) / (2 * math.pi) * z))
    if moved and ss.auto and box_km2(new_view) <= CLASSIFY_KM2 and not covered(new_view):
        run_scan(new_view, 'current view')                  # Auto AI: scan where the map stopped
        st.rerun()
drawing = (out or {}).get('last_active_drawing')
if drawing and drawing.get('geometry', {}).get('type') == 'Polygon':
    pts = drawing['geometry']['coordinates'][0]
    lons, lats = [p[0] for p in pts], [p[1] for p in pts]
    box = (min(lats), min(lons), max(lats), max(lons))
    if box != ss.drawn:
        km2 = box_km2(box)
        say(f'Box drawn: about {km2:,.0f} km². ' + (
            f'That is over the {LIMIT_KM2:,} km² limit: draw a smaller box.' if km2 > LIMIT_KM2 else
            f'Over ~{CLASSIFY_KM2:,} km², so it will show all water (rough), not lakes / rivers / ponds. Click Scan drawn box.'
            if km2 > CLASSIFY_KM2 else 'Small enough to sort into lakes, rivers and ponds. Click Scan drawn box.'))
    ss.drawn = box

with chat_box:
    st.markdown('<div class="group-label">Assistant</div>', unsafe_allow_html=True)
    for role, text in ss.chat:
        with st.chat_message(role, avatar='💧' if role == 'assistant' else '🧑'):
            st.markdown(text, unsafe_allow_html=True)

st.markdown('<div class="footnote">Imagery: Copernicus Sentinel-2 (ESA). Base map and labels: Esri. '
            'Search: © OpenStreetMap contributors (ODbL). Lake hint: HydroLAKES (CC BY 4.0). '
            'Water detection by the project U-Net; reference layers are not AI output.</div>',
            unsafe_allow_html=True)
