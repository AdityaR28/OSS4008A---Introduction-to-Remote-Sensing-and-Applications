"""
Project 11 (OSS4008A): chat search for water.

Turns a chat message into a request and finds places in Canada:
  parse_request("show lakes in Algonquin Park")
      -> {'command': None, 'types': ['lakes'], 'place': 'algonquin park'}
  find_place("algonquin park")
      -> {'name': 'Algonquin Provincial Park, ...', 'south': .., 'west': .., 'north': .., 'east': ..}

Place search uses OpenStreetMap's Nominatim geocoder (free; limited to Canada; at most
about one request per second, which a chat easily respects). Works for provinces,
cities, towns, parks, lakes and other named places.

No widgets here: the Colab dashboard and the web app both use this module unchanged.
"""
import math
import re
import requests

NOMINATIM_URL = 'https://nominatim.openstreetmap.org/search'
USER_AGENT = 'OSS4008A-water-bodies-project (student course project)'   # required by Nominatim

TYPE_WORDS = {'lake': 'lakes', 'lakes': 'lakes',
              'river': 'rivers', 'rivers': 'rivers', 'stream': 'rivers', 'streams': 'rivers',
              'pond': 'ponds', 'ponds': 'ponds'}
FILLER = {'show', 'me', 'find', 'all', 'the', 'only', 'display', 'where', 'are', 'is', 'any',
          'scan', 'detect', 'search', 'water', 'waters', 'bodies', 'body', 'of', 'please',
          'can', 'you', 'i', 'want', 'to', 'see', 'look', 'for', 'and', 'what', 'map', 'zoom',
          'go', 'take', 'there', 'just', 'some', 'a', 'an', 'in', 'near', 'at', 'around', 'within'}
PLACE_AFTER = re.compile(r'\b(?:in|near|at|around|within|of|on)\s+(.+)$')
TRAILING = {'area', 'region', 'please', 'thanks', 'thank', 'now', 'today', 'too', 'pls', 'like'}
CENTRE_WORDS = {'downtown', 'central', 'centre', 'center', 'core'}   # "downtown ottawa" -> centre of Ottawa
CENTRE_KM = 10            # "downtown X" scans a 10 x 10 km box around the centre of X
MIN_KM = 5                # searches never scan less than 5 x 5 km (tiny matches like a single building)
PARTS = {'north': 'north', 'northern': 'north', 'south': 'south', 'southern': 'south',
         'east': 'east', 'eastern': 'east', 'west': 'west', 'western': 'west'}
SIDE_WORDS = re.compile(r'\b(?:the\s+)?(?:north|south|east|west)(?:ern)?\s+(?:side|part|end|half|shore)\s+of\s+')


def parse_request(text):
    """Split a chat message into a command, water types and a place name.

    command: 'clear', 'help', 'scan' or None
    types:   list of 'lakes' / 'rivers' / 'ponds' asked for (empty = all water)
    place:   place name to search for, or None
    part:    'north' / 'south' / 'east' / 'west' half, 'centre' (downtown), or None
    """
    t = text.lower().strip().rstrip('?.!')
    words = re.findall(r"[a-zà-ÿ'\-]+", t)

    if not words or t in {'help', '?'} or 'what can you do' in t:
        return {'command': 'help', 'types': [], 'place': None, 'part': None}
    if words[0] in {'clear', 'reset'}:
        return {'command': 'clear', 'types': [], 'place': None, 'part': None}

    # "south side of toronto", "the northern part of ..." -> part = south, then drop those words
    part = None
    side = SIDE_WORDS.search(t)
    if side:
        part = PARTS[re.match(r'(?:the\s+)?(\w+)', side.group(0)).group(1)]
        t = t[:side.start()] + 'in ' + t[side.end():]
        words = re.findall(r"[a-zà-ÿ'\-]+", t)

    types = sorted({TYPE_WORDS[w] for w in words if w in TYPE_WORDS})

    # Place: the text after "in / near / at / around", otherwise whatever is left
    m = PLACE_AFTER.search(t)
    if m:
        place = m.group(1).strip()
    else:
        rest = [w for w in words if w not in FILLER and w not in TYPE_WORDS]
        place = ' '.join(rest) if rest else None
    if place:
        kept = [w for w in place.split() if w not in {'the'}]
        while kept and kept[-1] in TRAILING:                 # "muskoka area please" -> "muskoka"
            kept.pop()
        while kept and kept[0] in FILLER:                    # "the water in ..." leftovers
            kept.pop(0)
        if kept and kept[0] in CENTRE_WORDS:                 # "downtown ottawa" -> centre of "ottawa"
            kept.pop(0)
            part = part or 'centre'
        if kept and kept[-1] in {'downtown', 'centre', 'center', 'core'}:   # "ottawa downtown"
            kept.pop()
            part = part or 'centre'
        place = ' '.join(kept).strip(' ,') or None

    command = 'scan' if (not place and ('scan' in words or 'detect' in words)) else None
    return {'command': command, 'types': types, 'place': place, 'part': part}


def _box_around(lat, lon, km):
    """A km x km box (south, west, north, east) centred on lat, lon."""
    dlat = km / 2 / 111
    dlon = km / 2 / (111 * math.cos(math.radians(lat)))
    return lat - dlat, lon - dlon, lat + dlat, lon + dlon


def crop_to_part(south, west, north, east, part, lat=None, lon=None):
    """Keep part of a bounding box: north / south / east / west half, or 'centre'
    (a CENTRE_KM box around the place's main point lat/lon, for "downtown"; the
    middle of the box if not given). None = whole box.
    The result is never smaller than MIN_KM x MIN_KM."""
    mid_lat, mid_lon = (south + north) / 2, (west + east) / 2
    if part == 'centre':
        return _box_around(lat if lat is not None else mid_lat,
                           lon if lon is not None else mid_lon, CENTRE_KM)
    box = _half(south, west, north, east, part, mid_lat, mid_lon)
    s_, w_, n_, e_ = box
    height_km = (n_ - s_) * 111
    width_km = (e_ - w_) * 111 * math.cos(math.radians((s_ + n_) / 2))
    if height_km < MIN_KM or width_km < MIN_KM:              # tiny match (a building, a street)
        return _box_around((s_ + n_) / 2, (w_ + e_) / 2, MIN_KM)
    return box


def _half(south, west, north, east, part, mid_lat, mid_lon):
    if part == 'north':
        return mid_lat, west, north, east
    if part == 'south':
        return south, west, mid_lat, east
    if part == 'east':
        return south, mid_lon, north, east
    if part == 'west':
        return south, west, north, mid_lon
    return south, west, north, east


def find_place(name, timeout=10):
    """Look a place up in Canada. Returns a dict with its name and bounding box
    (south, west, north, east in degrees), or None if nothing was found."""
    r = requests.get(NOMINATIM_URL,
                     params={'q': name, 'format': 'json', 'limit': 8, 'countrycodes': 'ca'},
                     headers={'User-Agent': USER_AGENT}, timeout=timeout)
    r.raise_for_status()
    hits = r.json()
    if not hits:
        return None
    # Prefer a result whose name contains every word searched for (e.g. "Ottawa" really in it),
    # then the one ranked most important; avoids a street named "Ottawa St" in another city
    words = [w for w in re.findall(r"[a-zà-ÿ]+", name.lower()) if len(w) > 2]
    def score(h):
        n = h['display_name'].lower()
        main = n.split(',')[0]
        return (all(w in n for w in words), all(w in main for w in words), float(h.get('importance') or 0))
    best = max(hits, key=score)
    south, north, west, east = (float(v) for v in best['boundingbox'])
    return {'name': best['display_name'], 'south': south, 'west': west,
            'north': north, 'east': east,
            'lat': float(best['lat']), 'lon': float(best['lon'])}   # the place's main point (e.g. downtown)


HELP_TEXT = ('Try: <i>"water in Algonquin Park"</i>, <i>"lakes near Sudbury"</i>, '
             '<i>"rivers in Trois-Rivières"</i>, <i>"downtown Ottawa"</i>, <i>"the south side of Toronto"</i>, '
             '<i>"Manitoba"</i>, '
             '<i>"show only ponds"</i>, '
             '<i>"scan"</i> or <i>"clear"</i>.')
