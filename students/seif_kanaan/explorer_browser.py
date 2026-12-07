"""Python in the browser for chat-driven updates to the existing map."""

import json

from view_assistant import CAPTURE_QUESTION


WORKSPACE_SCRIPT = """
from browser import document, window

chat_frame = document["assistant-chat"]
map_frame = document["map-view"]
seen_comparisons = set()
last_catalog = ""


def sync_catalog(event=None):
    global last_catalog
    page = map_frame.contentDocument
    marker = page.getElementById("catalog-selection") if page else None
    if not marker:
        return
    satellite = page.querySelector("iframe.satellite")
    if satellite and (not satellite.contentDocument or not satellite.contentDocument.getElementById("comparison-settings")):
        return
    key = marker.getAttribute("data-key")
    if key == last_catalog:
        return
    chat = chat_frame.contentDocument
    draft = chat.getElementById("question") if chat else None
    if not draft or not draft.value:
        last_catalog = key
        chat_frame.src = marker.href


def show_comparison(event=None):
    chat = chat_frame.contentDocument
    if not chat:
        return
    link = chat.getElementById("comparison-update")
    if not link:
        return
    comparison_id = link.getAttribute("data-comparison-id")
    if not comparison_id or comparison_id in seen_comparisons:
        return
    if link.origin != window.location.origin:
        return
    seen_comparisons.add(comparison_id)
    map_frame.src = link.href


chat_frame.bind("load", show_comparison)
map_frame.bind("load", sync_catalog)
window.setInterval(sync_catalog, 900)
sync_catalog()
show_comparison()
""".strip()


WORKSPACE_PANEL_SCRIPT = """
workspace = document["explorer-workspace"]
toggle = document["toggle-assistant"]


def close_panel_on_escape(event):
    if event.key == "Escape" and toggle.checked:
        toggle.checked = False
        toggle.focus()


def bind_assistant_escape(event=None):
    chat = chat_frame.contentDocument
    if chat:
        chat.addEventListener("keydown", close_panel_on_escape)


toggle.checked = not window.matchMedia("(max-width: 900px)").matches
workspace.setAttribute("data-assistant-ready", "")
document.bind("keydown", close_panel_on_escape)
chat_frame.bind("load", bind_assistant_escape)
bind_assistant_escape()
""".strip()


CHAT_VIEW_SCRIPT = """
from browser import document, window


composer = document.select_one(".composer")
visual_question = window.RegExp.new(__CAPTURE_PATTERN__, "i")


def map_metadata(frame, page, case_map):
    params = window.URLSearchParams.new()
    params.set("id", window.URL.new(frame.src).searchParams.get("comparison") or "")
    for key in ("area-label", "source-label", "legend-title", "map-date-a", "map-date-b", "status"):
        node = page.getElementById(key)
        if node and node.textContent:
            params.set(key, node.textContent[:160])
    if case_map:
        labels = [el.closest("label").textContent.strip() for el in page.querySelectorAll(".leaflet-control-layers input:checked")]
        params.set("source-label", " · ".join(labels)[:160])
        params.set("legend-title", "Case-study layers")
        params.set("mode", "single")
        active_map = window.Reflect.get(frame.contentWindow, case_map.id)
    else:
        map_workspace = page.getElementById("map-workspace")
        if map_workspace:
            for side in ("a", "b"):
                params.set("layer-" + side, map_workspace.getAttribute("data-layer-" + side) or "")
        pressed = page.querySelector('button[data-mode][aria-pressed="true"]')
        if pressed:
            mode = pressed.getAttribute("data-mode")
            params.set("mode", mode)
            if mode == "swipe":
                params.set("swipe", page.getElementById("swipe").value)
        maps = frame.contentWindow.maps
        active_map = maps.a if maps else None
    if active_map:
        bounds = active_map.getBounds()
        params.set("bounds", ",".join(str(round(v, 5)) for v in
                   (bounds.getWest(), bounds.getSouth(), bounds.getEast(), bounds.getNorth())))
    return params


def map_canvas(frame, page, case_map, params):
    stage = case_map or page.getElementById("map-stage")
    if not stage:
        return None
    rect = stage.getBoundingClientRect()
    if not rect.width or not rect.height:
        return None
    mode = params.get("mode")
    single_b = bool(page.getElementById("map-workspace") and page.getElementById("map-workspace").classList.contains("single-b"))
    sides = (("b",) if single_b else ("a",)) if mode == "single" else ("a", "b")
    scale = min(800 / rect.width, 500 / rect.height, 1)
    canvas = page.createElement("canvas")
    canvas.setAttribute("width", str(max(1, round(rect.width * scale))))
    canvas.setAttribute("height", str(max(1, round(rect.height * scale))))
    ctx = canvas.getContext("2d")
    drawn = []
    divider = rect.left + rect.width * int(params.get("swipe") or 50) / 100
    for side in sides:
        area = case_map or page.getElementById("map-" + side)
        if not area:
            continue
        box = area.getBoundingClientRect()
        left, right, top, bottom = max(rect.left, box.left), min(rect.right, box.right), max(rect.top, box.top), min(rect.bottom, box.bottom)
        if mode == "swipe":
            if side == "a":
                right = min(right, divider)
            else:
                left = max(left, divider)
        if right <= left or bottom <= top:
            continue
        ctx.save()
        ctx.beginPath()
        ctx.rect((left - rect.left) * scale, (top - rect.top) * scale, (right - left) * scale, (bottom - top) * scale)
        ctx.clip()
        ctx.fillStyle = frame.contentWindow.getComputedStyle(area).backgroundColor
        ctx.fillRect(0, 0, canvas.width, canvas.height)
        if case_map:
            selector = ".leaflet-overlay-pane img.leaflet-image-layer"
        elif params.get("layer-" + side) in ("sentinel", "nbr", "dnbr", "ndwi", "sar", "sar-vh-difference", "sar-vv-repeat"):
            selector = ".leaflet-overlay-pane img.leaflet-image-layer, .leaflet-overlay-pane canvas.leaflet-tile-loaded, .leaflet-satellite-pane img.leaflet-tile-loaded"
        else:
            selector = ".leaflet-satellite-pane img.leaflet-tile-loaded, .leaflet-overlay-pane img.leaflet-image-layer"
        # Leaflet panes use z-index and can appear in a different order in the DOM.
        tiles = list(area.querySelectorAll(".leaflet-reference-pane canvas"))
        tiles += list(area.querySelectorAll(selector))
        for tile in tiles:
            tile_box = tile.getBoundingClientRect()
            if tile_box.right <= left or tile_box.left >= right or tile_box.bottom <= top or tile_box.top >= bottom:
                continue
            if tile.tagName == "IMG":
                if not tile.complete or not tile.naturalWidth:
                    continue
                src = window.URL.new(tile.src)
                if src.protocol != "data:" and src.origin != window.location.origin and not tile.hasAttribute("crossorigin"):
                    continue
            ctx.drawImage(tile, (tile_box.left - rect.left) * scale, (tile_box.top - rect.top) * scale,
                          tile_box.width * scale, tile_box.height * scale)
            if side not in drawn and tile.matches(selector):
                drawn.append(side)
        ctx.restore()
    if drawn:
        params.set("observed", ",".join(drawn))
    else:
        params.set("observed", "reference")
    return canvas


def encode_map(canvas, limit, compact=False):
    sizes = (.40, .30, .23, .17, .12) if compact else (1, .8, .6)
    for factor in sizes:
        thumb = document.createElement("canvas")
        thumb.setAttribute("width", str(max(1, round(canvas.width * factor))))
        thumb.setAttribute("height", str(max(1, round(canvas.height * factor))))
        thumb.getContext("2d").drawImage(canvas, 0, 0, thumb.width, thumb.height)
        jpeg = thumb.toDataURL("image/jpeg", .45 if compact else .77).split(",", 1)[1]
        if len(jpeg) <= limit:
            return jpeg
    return ""


def submit_capture(field, params, canvas, jpeg):
    upload = window.URLSearchParams.new()
    for key in ("session", "nonce"):
        upload.set(key, composer.elements.namedItem(key).value)
    upload.set("comparison", params.get("id") or "")
    upload.set("jpeg", jpeg)
    request = window.XMLHttpRequest.new()

    def finish(event=None):
        try:
            if request.status == 200 and request.response and request.response.capture:
                params.set("capture", request.response.capture)
            else:
                # The hosted Colab proxy can reject POST. Its GET chat can carry a small image.
                compact = encode_map(canvas, 3100, compact=True)
                if compact:
                    params.set("jpeg", compact)
            field.value = params.toString()
        finally:
            composer.submit()

    request.open("POST", "api/map-capture")
    request.responseType = "json"
    request.timeout = 2500
    request.setRequestHeader("Content-Type", "application/x-www-form-urlencoded;charset=UTF-8")
    request.addEventListener("loadend", finish)
    composer.setAttribute("data-capture-pending", "")
    try:
        request.send(upload.toString())
    except Exception:
        composer.removeAttribute("data-capture-pending")
        raise
    document["question"].readOnly = True
    document.select_one(".send-question").disabled = True


def read_view(event):
    if composer.hasAttribute("data-capture-pending"):
        event.preventDefault()
        return
    field = document["viewer"]
    field.value = ""
    try:
        wrapper = window.parent.document.getElementById("map-view").contentDocument
        frame = wrapper.querySelector("iframe.satellite")
        page = frame.contentDocument
        case_map = page.querySelector(".folium-map")
        params = map_metadata(frame, page, case_map)
        field.value = params.toString()
        if field.getAttribute("data-vision") != "yes":
            return
        canvas = map_canvas(frame, page, case_map, params)
        if not canvas:
            return
        jpeg = encode_map(canvas, 84_000)
        if not jpeg:
            return
        if composer.method.lower() == "post":
            params.set("jpeg", jpeg)
            field.value = params.toString()
        else:
            submit_capture(field, params, canvas, jpeg)
            event.preventDefault()
    except Exception as error:
        window.console.debug("Map capture unavailable: " + str(error))


composer.bind("submit", read_view)


def ask_about_view(event):
    document["question"].value = event.currentTarget.getAttribute("data-view-prompt")
    composer.requestSubmit()


for button in document.select("[data-view-prompt]"):
    button.bind("click", ask_about_view)
document["view-prompts"].hidden = False
""".strip().replace("__CAPTURE_PATTERN__", json.dumps(CAPTURE_QUESTION))


def python_bridge(script):
    """Emit the vendored runtime and a static Python program for the browser."""
    return (
        '<script src="vendor/brython.min.js"></script>'
        f'<script type="text/python">\n{script}\n</script>'
    )
