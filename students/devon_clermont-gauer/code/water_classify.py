"""
Project 11 (OSS4008A): water body classification.

Takes the AI's water mask (True = water) and labels water as lake, river or pond.
Rivers are the only water that is narrow over a long distance, so classification
works on the WIDTH of the water at each point, not only on whole water bodies:

 1. Split water into WIDE parts and NARROW parts (narrower than 300 m).
    (A morphological opening: wide parts are those a 300 m-wide disc fits inside.)
 2. NARROW parts:
      - River: long (>= 500 m), thin (length >= 8x width) and connected like a river:
        it leaves the scanned area or links two wide water bodies. A thin body with no
        other water attached is a stream only if very thin (length >= 15x width);
        otherwise it is a narrow lake (common on the Canadian Shield).
      - A narrow arm with a dead end, attached to one lake, is a bay (part of that lake),
        unless it is very thin (length >= 15x width): then it is a river whose upstream
        part is too narrow for the AI to detect.
      - Short narrow bits (lake edges, small inlets) join the lake they touch.
      - Small standalone round bits are ponds/lakes by area.
      - Thin pieces within 150 m of a river are fragments of that river (the AI often
        misses short stretches of a winding river).
      - A wide part joined to two or more river channels (or one, with its other end off
        the edge of the scan), and no wider than a wide river, is a widening of that river.
      - A very wide part that is long and evenly wide, crosses the scanned area and has
        2+ river channels flowing into it is a major river (e.g. the St. Lawrence).
 3. WIDE parts:
      - River: long and evenly wide (wide rivers, typical width <= 500 m),
        measured with islands filled in.
      - Otherwise lake (>= 2 ha) or pond (< 2 ha; Biggs et al., 2005).

So a river flowing into a lake is split: the channel is a river, the lake a lake.

Optional lake hint (HydroLAKES, mapped lakes >= 10 ha): water that lies mostly inside a
mapped lake is labelled lake, overriding the shape rules (fixes lake chains, straits and
lakes cut off by the scan edge). The hint only LABELS water the AI found: it never adds,
removes or reshapes water. Separate bodies under 2 ha are never changed (ponds stay ponds).
Classification only runs at 10-20 m resolution (coarser scans break rivers apart).

Pure numpy + scipy + scikit-image: works the same in Colab and the web app.
"""
import numpy as np
from scipy import ndimage as ndi
from skimage.measure import label
from skimage.morphology import skeletonize

# Class codes used in the class map (0 = not water / too small to classify)
LAKE, RIVER, POND = 1, 2, 3
NAMES = {LAKE: 'lakes', RIVER: 'rivers', POND: 'ponds'}
COLORS = {LAKE: (30, 110, 255),      # blue
          RIVER: (0, 229, 255),      # cyan
          POND: (255, 62, 200)}      # magenta: stands out from green terrain

# Rules (tune in water_classification.ipynb)
NARROW_M = 300             # water narrower than this is "narrow" (possible river)
RIVER_MIN_LENGTH_M = 500   # a narrow part must be at least this long to be a river...
RIVER_MIN_LW = 8           # ...and at least this many times longer than it is wide (connected to other water)
STREAM_MIN_LW = 15         # a narrow part with no other water attached must be even longer and thinner
GAP_M = 150                # river pieces split by gaps up to this size (AI missed a stretch) are rejoined
FRAGMENT_MIN_LW = 3        # a nearby piece must be at least this elongated to count as a river fragment
WIDE_RIVER_ELONGATION = 10 # wide parts: elongation (length² / area) at or above this...
WIDE_RIVER_RATIO = 4       # ...and widest point at most this many times its typical width...
WIDE_RIVER_MAX_M = 500     # ...and typical width at most this many metres = wide river
POND_MAX_M2 = 20_000       # ponds are under 2 ha (20,000 m²)
MAX_RES_M = 20             # only classify at 10-20 m resolution
HINT_MIN_FRACTION = 0.5    # a wide part mostly (>= 50%) inside a mapped lake is labelled lake
HINT_TOLERANCE_M = 60      # water this close to a mapped lake outline counts as inside it
MIN_PIXELS = 3             # ignore specks smaller than this (likely noise)


def _neighbour_pairs(a, b):
    """All (label in a, label in b) pairs that touch (8-connected), both non-zero."""
    pairs = []
    h, w = a.shape
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            if dy == 0 and dx == 0:
                continue
            a_part = a[max(dy, 0):h + min(dy, 0), max(dx, 0):w + min(dx, 0)]
            b_part = b[max(-dy, 0):h + min(-dy, 0), max(-dx, 0):w + min(-dx, 0)]
            keep = (a_part > 0) & (b_part > 0)
            pairs.append(np.stack([a_part[keep], b_part[keep]], axis=1))
    pairs = np.concatenate(pairs)
    return np.unique(pairs, axis=0) if len(pairs) else pairs.reshape(0, 2)


def _touches_edge(labels):
    """True/False per label: does it touch the edge of the scanned area?"""
    edge = np.zeros(labels.max() + 1, bool)
    for side in (labels[0, :], labels[-1, :], labels[:, 0], labels[:, -1]):
        edge[np.unique(side)] = True
    edge[0] = False
    return edge


def classify_water(water, res, lake_hint=None):
    """Label water in a water mask as lake, river or pond.

    water: 2-D True/False array from the AI (True = water)
    res:   pixel size in metres (10 m = full detail)
    lake_hint: optional True/False array, same shape: inside a mapped lake (HydroLAKES)

    Returns (class_map, summary), or None if res is too coarse to classify.
      class_map: same shape as water; 0 = none, 1 = lake, 2 = river, 3 = pond
      summary:   {'lakes': {'count', 'km2'}, 'rivers': ..., 'ponds': ..., 'partial': n}
                 'partial' = water bodies touching the edge of the scanned area
    """
    if res > MAX_RES_M:
        return None
    water = water.astype(bool)
    class_map = np.zeros(water.shape, np.uint8)
    empty = {name: {'count': 0, 'km2': 0.0} for name in NAMES.values()}
    if not water.any():
        return class_map, {**empty, 'partial': 0}

    # 1. Split into wide and narrow water (opening with a disc NARROW_M wide, via distance transforms)
    r = NARROW_M / 2 / res                                       # disc radius in pixels
    core = ndi.distance_transform_edt(water) > r                 # centres where the disc fits
    wide = water & (ndi.distance_transform_edt(~core) <= r)      # everything the disc can reach
    wide = water & (ndi.distance_transform_edt(~wide) <= 2)      # absorb thin pixel fringes along lake shores
    narrow = water & ~wide

    wide_lab = label(wide, connectivity=2)
    narrow_lab = label(narrow, connectivity=2)
    n_w, n_n = int(wide_lab.max()), int(narrow_lab.max())

    # 2. Wide parts: wide river if long and evenly wide; otherwise lake / pond by area
    wide_cls = np.zeros(n_w + 1, np.uint8)
    if n_w:
        filled = ndi.binary_fill_holes(wide)
        f_lab = label(filled, connectivity=2)
        centre = skeletonize(filled)
        f_area = np.bincount(f_lab.ravel())
        f_len = np.bincount(f_lab[centre], minlength=len(f_area))
        f_elong = f_len.astype(float) ** 2 / np.maximum(f_area, 1)
        width = 2 * ndi.distance_transform_edt(filled)
        ids = np.arange(len(f_area))
        on_centre = np.where(centre, f_lab, 0)
        w_max = np.nan_to_num(np.asarray(ndi.maximum(width, on_centre, ids), float))
        w_med = np.nan_to_num(np.asarray(ndi.median(width, on_centre, ids), float))
        f_river = ((f_elong >= WIDE_RIVER_ELONGATION)
                   & (w_max / np.maximum(w_med, 1) <= WIDE_RIVER_RATIO)
                   & (w_med * res <= WIDE_RIVER_MAX_M))

        outline_of = np.zeros(n_w + 1, int)                      # filled outline of each wide part
        outline_of[wide_lab[wide]] = f_lab[wide]
        area = np.bincount(wide_lab.ravel(), minlength=n_w + 1) * res * res
        wide_cls[1:] = np.where(f_river[outline_of[1:]], RIVER,
                                np.where(area[1:] < POND_MAX_M2, POND, LAKE))

    # 3. Narrow parts: rivers, bays, lake edges or small standalone ponds
    narrow_cls = np.zeros(n_n + 1, np.uint8)
    if n_n:
        n_area_px = np.bincount(narrow_lab.ravel(), minlength=n_n + 1)
        n_len_m = np.bincount(narrow_lab[skeletonize(narrow)], minlength=n_n + 1) * res
        n_edge = _touches_edge(narrow_lab)

        # which wide parts each narrow part touches
        pairs = _neighbour_pairs(narrow_lab, wide_lab)
        n_contacts = np.bincount(pairs[:, 0], minlength=n_n + 1) if len(pairs) else np.zeros(n_n + 1, int)
        touched = {}                                              # narrow label -> first wide label touched
        for nl, wl in pairs:
            touched.setdefault(int(nl), int(wl))

        # length / width of each narrow part (length² / area ≈ length / typical width)
        n_lw = (n_len_m / res) ** 2 / np.maximum(n_area_px, 1)
        long_enough = n_len_m >= RIVER_MIN_LENGTH_M
        connected = n_edge | (n_contacts >= 2)                  # leaves the scan or links two water bodies
        standalone = (n_contacts == 0) & ~n_edge                 # a separate thin water body
        dead_end = (n_contacts == 1) & ~n_edge                  # attached to one water body only
        river_shaped = ((connected & (n_lw >= RIVER_MIN_LW))
                        | ((standalone | dead_end) & (n_lw >= STREAM_MIN_LW)))   # very thin: a river whose
                                                                                 # upstream part is too narrow to see
        for i in range(1, n_n + 1):
            if long_enough[i] and river_shaped[i]:
                narrow_cls[i] = RIVER
            elif n_contacts[i] >= 1:
                narrow_cls[i] = wide_cls[touched[i]]              # bay / lake edge: same type as its lake
            else:
                narrow_cls[i] = POND if n_area_px[i] * res * res < POND_MAX_M2 else LAKE

    # 3a. Broken rivers: the AI often misses short stretches of a winding river, leaving
    #     separate pieces that would be called ponds. A thin standalone piece within GAP_M
    #     of a river is a fragment of that river. Repeated so a chain of pieces is rejoined.
    if n_n:
        ids_n = np.arange(n_n + 1)
        candidates = standalone & (n_lw >= FRAGMENT_MIN_LW) & (narrow_cls != RIVER)
        candidates[0] = False
        for _ in range(5):
            river_now = np.isin(narrow_lab, np.flatnonzero(narrow_cls == RIVER)) & (narrow_lab > 0)
            if not river_now.any() or not candidates.any():
                break
            gap = np.asarray(ndi.minimum(ndi.distance_transform_edt(~river_now), narrow_lab, ids_n), float)
            join = candidates & (gap * res <= GAP_M)
            if not join.any():
                break
            narrow_cls[join] = RIVER
            candidates &= ~join

    # 3b. Widenings in a river: a wide part joined to 2+ river channels, and not much wider
    #     than a wide river (<= WIDE_RIVER_MAX_M typical width), is part of that river
    if n_w and n_n:
        river_pairs = pairs[narrow_cls[pairs[:, 0]] == RIVER] if len(pairs) else pairs
        river_links = np.bincount(river_pairs[:, 1], minlength=n_w + 1) if len(river_pairs) else np.zeros(n_w + 1, int)
        typical_m = w_med[outline_of] * res
        w_edge = _touches_edge(wide_lab)
        # joined to 2+ river channels, or to 1 river channel and the edge of the scan (its other end is off-screen)
        widest_m = w_max[outline_of] * res
        widening = (((river_links + w_edge) >= 2) & (river_links >= 1) & (typical_m <= WIDE_RIVER_MAX_M)
                    & (widest_m <= 2 * WIDE_RIVER_MAX_M))   # a widening is modest: big lakes with narrow arms are not
        # Major rivers (e.g. the St. Lawrence, 1-3 km wide): long and evenly wide, crossing the
        # scanned area, with 2+ river channels flowing into them. Lakes rarely meet all three.
        major = ((f_elong[outline_of] >= WIDE_RIVER_ELONGATION)
                 & (w_max[outline_of] / np.maximum(w_med[outline_of], 1) <= WIDE_RIVER_RATIO)
                 & w_edge & (river_links >= 2))
        widening |= major
        widening[0] = False
        wide_cls[widening] = RIVER

    # 3c. Lake hint (wide parts): a wide part mostly inside a mapped lake is a lake
    big = None
    if lake_hint is not None and lake_hint.shape == water.shape and lake_hint.any():
        bodies0 = label(water, connectivity=2)
        body_m2 = np.bincount(bodies0.ravel()) * res * res
        big = water & (body_m2[bodies0] >= POND_MAX_M2)       # only bodies of 2 ha or more (ponds untouched)
        if n_w:
            total = np.bincount(np.where(big, wide_lab, 0).ravel(), minlength=n_w + 1)
            inside = np.bincount(np.where(big & lake_hint, wide_lab, 0).ravel(), minlength=n_w + 1)
            mapped = (total > 0) & (inside >= HINT_MIN_FRACTION * np.maximum(total, 1))
            mapped[0] = False
            wide_cls[mapped] = LAKE

    # 4. Paint classes, drop specks
    class_map[wide] = wide_cls[wide_lab[wide]]
    class_map[narrow] = narrow_cls[narrow_lab[narrow]]

    # Lake hint (pixels): water inside a mapped lake, or within HINT_TOLERANCE_M of one
    # (mapped outlines are coarser than 10 m detection), is lake. Channels between lakes,
    # which lie outside the mapped outlines, keep their rule-based class.
    if big is not None:
        near_lake = ndi.distance_transform_edt(~lake_hint.astype(bool)) * res <= HINT_TOLERANCE_M
        class_map[big & near_lake] = LAKE
    bodies = label(water, connectivity=2)
    body_px = np.bincount(bodies.ravel())
    class_map[body_px[bodies] < MIN_PIXELS] = 0

    # 5. Summary: count connected pieces of each class
    summary = {}
    for k, name in NAMES.items():
        pieces = label(class_map == k, connectivity=2)
        summary[name] = {'count': int(pieces.max()),
                         'km2': float((class_map == k).sum() * res * res / 1e6)}
    edge = _touches_edge(bodies)
    summary['partial'] = int(edge[np.unique(bodies[class_map > 0])].sum())
    return class_map, summary


def class_rgba(class_map, show=(LAKE, RIVER, POND), alpha=200):
    """Colour picture of the classes in `show` (others transparent), as an RGBA array."""
    rgba = np.zeros((*class_map.shape, 4), np.uint8)
    for k in show:
        rgba[class_map == k] = (*COLORS[k], alpha)
    return rgba


def summary_text(summary):
    """One-line description of a summary, e.g. '12 lakes (40.1 km²), 3 rivers (5.2 km²), 40 ponds (0.3 km²)'."""
    parts = [f"{s['count']} {name} ({s['km2']:.1f} km²)"
             for name, s in summary.items() if name != 'partial']
    text = ', '.join(parts)
    if summary['partial']:
        text += f"; {summary['partial']} extend beyond the scanned area, so their type may be less reliable"
    return text
