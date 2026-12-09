"""Browser-side workspace controller, executed by Brython."""
from browser import aio, document, window
import json
from datetime import date

config = json.loads(document["config"].text)
L = window.L
CANADA = [-141, 41.6, -52.5, 83.2]
GOLD, MINT, GRAY = "#f5c66a", "#48d7b0", "#abb6c2"
LABELS = {
    "homes": "Map & detection", "vegetation": "Vegetation", "wui": "WUI proximity",
    "analytics": "Analysis results", "assistant": "Ask assistant",
}


def leaflet_bounds(box):
    west, south, east, north = box
    return [[south, west], [north, east]]


def set_text(id_, text):
    document[id_].textContent = str(text)


def node(tag, text=None):
    element = document.createElement(tag)
    if text is not None:
        element.textContent = str(text)
    return element


async def request_json(url, payload=None):
    if payload is None:
        response = await window.fetch(url)
    else:
        response = await window.fetch(url, {
            "method": "POST", "headers": {"Content-Type": "application/json"},
            "body": json.dumps(payload),
        })
    if "application/json" not in (response.headers.get("Content-Type") or ""):
        raise ValueError("The dashboard server returned an unexpected response.")
    parsed = json.loads(await response.text())
    if not response.ok:
        raise ValueError(parsed.get("error", "Request failed."))
    return parsed


class Workspace:
    def __init__(self):
        self.aoi = self.run = self.run_key = self.veg = self.veg_key = None
        self.generation = self.search_generation = 0
        self.busy = False
        self.chat_history = []
        self.applying_plan = False
        self.region = "Canada"
        self.module = "homes"
        self.map = L.map("map", {"zoomControl": False, "minZoom": 2, "maxZoom": 20, "zoomSnap": .25})
        L.control.zoom({"position": "topright"}).addTo(self.map)
        L.control.scale({"imperial": False}).addTo(self.map)
        self.bases = {
            "aerial": L.tileLayer(
                "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
                {"maxNativeZoom": 19,
                 "attribution": "© Esri, Maxar, Earthstar Geographics and GIS community"},
            ),
            "streets": L.tileLayer(
                "https://tile.openstreetmap.org/{z}/{x}/{y}.png",
                {"maxNativeZoom": 19, "noWrap": True,
                 "attribution": '© <a href="https://www.openstreetmap.org/copyright">OpenStreetMap contributors</a>'},
            ),
            "terrain": L.tileLayer(
                "https://{s}.tile.opentopomap.org/{z}/{x}/{y}.png",
                {"maxNativeZoom": 15, "noWrap": True,
                 "attribution": '© OpenStreetMap, SRTM · <a href="https://opentopomap.org/about">OpenTopoMap</a>'},
            ),
        }
        self.aerial_labels = L.tileLayer(
            "https://server.arcgisonline.com/ArcGIS/rest/services/Reference/World_Boundaries_and_Places/MapServer/tile/{z}/{y}/{x}",
            {"maxNativeZoom": 16, "maxZoom": 20},
        )
        self.basemap = None
        self.selection = L.layerGroup().addTo(self.map)
        self.buildings = L.layerGroup().addTo(self.map)
        self.ndvi = L.layerGroup().addTo(self.map)
        self.drawer = L.Draw.Rectangle.new(self.map, {"shapeOptions": {"color": MINT}})
        self.map.fitBounds(leaflet_bounds(CANADA), {"padding": [14, 14], "animate": False})
        self.set_base("aerial")
        self.bind_controls()
        self.render()

    def bind_controls(self):
        for name, layer in self.bases.items():
            layer.on("tileerror", lambda _, key=name: self.tile_message(key, False))
            layer.on("load", lambda _, key=name: self.tile_message(key, True))
        for radio in document.select("[name=base]"):
            radio.bind("change", lambda event: self.set_base(event.target.value))
        self.map.on("mousemove click", self.inspect)
        self.map.on("draw:created", self.drawn)
        self.map.on("draw:drawstart", lambda _: document["draw"].attrs.__setitem__("aria-pressed", "true"))
        self.map.on("draw:drawstop", lambda _: document["draw"].attrs.__setitem__("aria-pressed", "false"))
        buttons = {
            "canada": self.canada, "header-region": self.canada, "draw": self.draw,
            "pilot": self.pilot, "clear": self.clear_results, "reset": self.reset,
            "detect": self.detect, "vegetation": lambda: self.vegetation(False),
            "wui": lambda: self.vegetation(True),
        }
        for id_, callback in buttons.items():
            document[id_].bind("click", lambda _, action=callback: action())
        document["region"].bind("change", self.choose_region)
        document["archive"].bind("change", lambda event: aio.run(self.archive(event.target.value)))
        document["search-form"].bind("submit", self.submit_search)
        document["chat-form"].bind("submit", self.submit_chat)
        document.bind("click", self.close_search)
        for button in document.select("[data-module]"):
            button.bind("click", lambda _, name=button.attrs["data-module"]: self.choose_module(name))
        for button in document.select("[data-question]"):
            button.bind("click", lambda _, question=button.attrs["data-question"]: aio.run(self.ask(question)))
        for id_ in ("confidence", "opacity", "tiles", "ndvi", "distance"):
            document[id_].bind("input", lambda event, name=id_: self.slider(name, event.target.value))

    def tile_message(self, key, loaded):
        if self.basemap == key:
            # A finished tile batch may contain failed tiles.
            has_tile = bool(document.select("#map .leaflet-tile-loaded"))
            document["tile-status"].hidden = loaded and has_tile

    def set_base(self, name):
        if self.basemap:
            self.bases[self.basemap].remove()
        self.basemap = name
        document["tile-status"].hidden = True
        self.bases[name].addTo(self.map)
        self.aerial_labels.remove()
        if name == "aerial":
            self.aerial_labels.addTo(self.map)

    def inspect(self, event):
        point = event.latlng
        set_text("coordinates", f"{point.lat:.5f}°, {point.lng:.5f}°")

    def navigate(self, box, name):
        self.map.fitBounds(leaflet_bounds(box), {"padding": [24, 24], "maxZoom": 18})
        self.region = name
        set_text("header-region", "All of Canada" if name == "Canada" else name)
        set_text("coordinates", "Move over the map to inspect coordinates")

    def canada(self):
        document["region"].value = ""
        self.navigate(CANADA, "Canada")

    def choose_region(self, event):
        name = event.target.value
        if name:
            self.navigate(config["regions"][name], name)
        else:
            self.canada()

    def clear_results(self):
        self.generation += 1
        self.run = self.run_key = self.veg = self.veg_key = None
        document["archive"].value = ""
        self.status("")
        self.render()

    def select(self, box):
        self.aoi = box
        self.selection.clearLayers()
        if box:
            L.rectangle(leaflet_bounds(box), {
                "color": MINT, "weight": 2, "fillOpacity": .06,
                "dashArray": "7 5", "interactive": False,
            }).addTo(self.selection)
        self.clear_results()

    def draw(self):
        if self.drawer.enabled():
            self.drawer.disable()
        else:
            self.drawer.enable()

    def drawn(self, event):
        rect = event.layer.getBounds()
        self.select([rect.getWest(), rect.getSouth(), rect.getEast(), rect.getNorth()])

    def pilot(self):
        document["region"].value = "Ontario"
        self.select(config["pilot"])
        self.navigate(self.aoi, "Kanata pilot")

    def reset(self):
        self.drawer.disable()
        self.select(None)
        self.canada()
        document.select_one('[name="base"][value="aerial"]').checked = True
        self.set_base("aerial")

    def choose_module(self, name):
        self.module = name
        for button in document.select("[data-module]"):
            button.attrs["aria-pressed"] = str(button.attrs["data-module"] == name).lower()
        for panel in document.select("[data-panel]"):
            panel.hidden = panel.attrs["data-panel"] != name
        document["navigation"].hidden = name != "homes"
        set_text("panel-title", LABELS[name])
        if window.matchMedia("(max-width: 680px)").matches:
            document["panel-title"].scrollIntoView({"block": "start", "behavior": "smooth"})
        self.render()

    def slider(self, name, value):
        formats = {"confidence": "{:.2f}", "ndvi": "{:.2f}", "opacity": "{:.0f}%",
                   "distance": "{:.0f} m", "tiles": "{:.0f}"}
        set_text(name + "-value", formats[name].format(float(value)))
        if name in ("confidence", "opacity"):
            self.render()

    def status(self, message, progress=None, error=False):
        target = document["work-status"]
        target.hidden = not message
        target.class_name = "error" if error else ""
        set_text("status-text", message)
        document["progress"].hidden = progress is None
        if progress is not None:
            document["progress"].value = progress

    def set_busy(self, busy):
        self.busy = busy
        for id_ in ("detect", "vegetation", "wui", "archive"):
            document[id_].disabled = busy

    async def launch(self, endpoint, payload, apply):
        if self.busy:
            return
        self.set_busy(True)
        version = self.generation
        self.status("Preparing analysis", 0)
        try:
            job = (await request_json(endpoint, payload))["job"]
            while True:
                await aio.sleep(.65)
                entry = await request_json("/api/jobs/" + job)
                if entry["state"] == "running":
                    if version == self.generation:
                        self.status(entry["message"], entry["progress"])
                    continue
                if version != self.generation:
                    return
                if entry["state"] == "failed":
                    raise ValueError(entry["error"])
                apply(entry["result"], job)
                self.render()
                self.status("Analysis complete.")
                return True
        except Exception as exc:
            if version == self.generation:
                self.status(str(exc), error=True)
        finally:
            self.set_busy(False)

    def detect(self):
        aio.run(self.detect_async())

    async def detect_async(self):
        if not self.aoi:
            self.status("Use Draw rectangle or select the Kanata pilot area first.", error=True)
            return
        payload = {"aoi": self.aoi, "confidence": float(document["confidence"].value),
                   "tiles": int(document["tiles"].value), "outlines": bool(document["outlines"].checked)}
        return await self.launch("/api/detect", payload, self.apply_detection)

    def apply_detection(self, result, key):
        self.run, self.run_key = result, key
        self.veg = self.veg_key = None
        document["archive"].value = ""

    def vegetation(self, include_buildings):
        aio.run(self.vegetation_async(include_buildings))

    async def vegetation_async(self, include_buildings):
        if not self.aoi:
            self.status("Draw a rectangle or select a study area first.", error=True)
            return
        if include_buildings and not self.run:
            self.status("Run detection or load a recorded case first.", error=True)
            return
        payload = {"aoi": self.aoi, "run": self.run_key, "start": document["start"].value,
                   "end": document["end"].value, "threshold": float(document["ndvi"].value),
                   "distance": int(document["distance"].value)}
        return await self.launch("/api/vegetation", payload, self.apply_vegetation)

    def apply_vegetation(self, result, key):
        self.veg, self.veg_key = result, key

    async def archive(self, choice):
        if not choice or self.busy:
            return
        version = self.generation
        self.set_busy(True)
        try:
            record = await request_json("/api/cases/" + choice)
            if version != self.generation:
                return
            self.select(record["aoi"])
            self.run, self.run_key = record, "archive-" + choice
            document["archive"].value = choice
            document["region"].value = "Ontario"
            self.navigate(self.aoi, "Ottawa / Kanata")
            self.render()
            self.status("Archived predictions loaded. The rectangle is derived from candidate extents.")
            return True
        except Exception as exc:
            if version == self.generation:
                self.status(str(exc), error=True)
        finally:
            self.set_busy(False)

    def render(self):
        opacity = int(document["opacity"].value)/100
        self.buildings.clearLayers()
        self.ndvi.clearLayers()
        if self.veg and self.module != "homes" and opacity:
            L.imageOverlay(self.veg["overlay"], leaflet_bounds(self.veg["overlay_bounds"]),
                           {"opacity": opacity}).addTo(self.ndvi)
        if self.run and opacity:
            proximity = (self.veg or {}).get("proximity", [])
            for index, candidate in enumerate(self.run["buildings"]):
                colour = GOLD
                label = f"Candidate {index+1} · confidence {candidate['confidence']:.2f}"
                if proximity:
                    entry = proximity[index]
                    label += " · " + entry["status"]
                    if entry["distance_m"] is not None:
                        label += f" · {entry['distance_m']} m"
                    if self.module == "wui":
                        colour = {"Near vegetation": MINT, "Unknown": GRAY}.get(entry["status"], GOLD)
                style = {"color": colour, "weight": 2, "opacity": opacity, "fillOpacity": .15*opacity}
                if candidate.get("outline"):
                    layer = L.geoJSON(candidate["outline"], {"style": style})
                else:
                    layer = L.rectangle(leaflet_bounds(candidate["box"]), style)
                layer.bindTooltip(label).addTo(self.buildings)
        self.render_summaries()
        self.analytics()

    def render_summaries(self):
        selection_caption = "ANALYSIS SELECTION · RECTANGLE READY" if self.aoi else "CANADA · DRAW A RECTANGLE TO ANALYZE"
        count, threshold = "—", float(document["confidence"].value)
        if self.run:
            count, threshold = len(self.run["buildings"]), self.run["confidence"]
            category = "ARCHIVED CASE" if self.run.get("archived") else "ANALYSIS SELECTION"
            selection_caption = f"{category} · {count} CANDIDATES"
        set_text("count", count)
        set_text("threshold-output", f"{threshold:.2f}")
        set_text("selection-info", selection_caption)
        document["export-empty"].hidden = bool(self.run or self.veg)
        document["run-summary"].hidden = not (self.run or self.veg)
        params = []
        if self.run_key:
            params.append("run=" + self.run_key)
        if self.veg_key:
            params.append("vegetation=" + self.veg_key)
        document["run-summary"].href = "/api/run-summary?" + "&".join(params)
        for kind in ("csv", "geojson"):
            document[kind].hidden = not self.run
            if self.run:
                version = "?vegetation=" + self.veg_key if self.veg_key else ""
                document[kind].href = f"/api/export/{self.run_key}/{kind}{version}"
        vegetation = "Selection ready. Choose a date range and compute NDVI." if self.aoi else "Draw a rectangle to begin."
        wui = "Load building results and calculate proximity on the same selection."
        if self.veg:
            v = self.veg
            fraction = v["vegetated_cells"]/v["valid_cells"]
            vegetation = (f"NDVI {v['mean_ndvi']:.2f} mean · {fraction:.1%} of valid cells at or above "
                          f"{v['threshold']:.2f} · {v['coverage']:.1%} valid coverage · {v['scenes']} intersecting scenes.")
            states = [item["status"] for item in v["proximity"]]
            if states:
                wui = (f"{states.count('Near vegetation')}/{len(states)} candidates within {v['distance']} m · "
                       f"{states.count('Unknown')} unknown. NDVI cutoff {v['threshold']:.2f}.")
        set_text("vegetation-summary", vegetation)
        set_text("wui-summary", wui)

    def bars(self, panel, title, items):
        panel.appendChild(node("h2", title))
        high = max(1, *(count for _, count in items))
        for label, count in items:
            button = node("button")
            button.class_name = "chart-bar"
            button.type = "button"
            meter = node("meter")
            meter.max = high
            meter.value = count
            meter.attrs["aria-label"] = label
            for part in (node("span", label), meter, node("strong", count)):
                button.appendChild(part)
            button.bind("click", lambda _, text=f"{title} · {label}: {count}": self.status(text))
            panel.appendChild(button)

    def analytics(self):
        panel = document["analytics-content"]
        panel.clear()
        if not self.run and not self.veg:
            panel.textContent = "Run analysis or load a recorded case to explore results."
            return
        if self.run:
            run = self.run
            area = f"{run['area_km2']:.3f} km² selected" if run["area_km2"] is not None else "Area unrecorded"
            panel.appendChild(node("h2", run["source"]))
            panel.appendChild(node("p", f"{len(run['buildings'])} candidates · {run['tiles']} tiles · {run['seconds']} s · {area}."))
            if run.get("partial_tiles"):
                panel.appendChild(node("p", f"{run['partial_tiles']} tiles had incomplete imagery coverage."))
            if "raw" in run:
                panel.appendChild(node("p", f"{run['raw']} raw predictions · {run['raw']-len(run['buildings'])} overlaps suppressed."))
            counts = [0]*5
            for candidate in run["buildings"]:
                counts[min(4, int(candidate["confidence"]*5))] += 1
            self.bars(panel, "Confidence distribution", [(f"{i/5:.1f}–{(i+1)/5:.1f}", count)
                                                           for i, count in enumerate(counts)])
        if self.veg:
            panel.appendChild(node("h2", "Vegetation"))
            panel.appendChild(node("p", document["vegetation-summary"].textContent))
            green, valid = self.veg["vegetated_cells"], self.veg["valid_cells"]
            self.bars(panel, "NDVI cells", [("Vegetated", green), ("Other valid", valid-green)])
            states = [item["status"] for item in self.veg["proximity"]]
            if states:
                self.bars(panel, "Experimental WUI", [(name, states.count(name)) for name in
                                                       ("Near vegetation", "Outside threshold", "Unknown")])

    def submit_search(self, event):
        event.preventDefault()
        self.search_generation += 1
        aio.run(self.search(document["search"].value.strip(), self.search_generation))

    def close_search(self, event):
        if not document["search-form"].contains(event.target):
            document["search-results"].hidden = True

    def go_to(self, lat, lon, name):
        self.map.setView([lat, lon], 13)
        document["region"].value = ""
        self.region = name
        set_text("header-region", "All of Canada")
        set_text("coordinates", f"{lat:.5f}°, {lon:.5f}°")
        document["search-results"].hidden = True

    async def search(self, query, version):
        results = document["search-results"]
        results.clear()
        fields = query.replace(",", " ").split()
        if len(fields) == 2:
            try:
                lat, lon = (float(field) for field in fields)
            except ValueError:
                pass
            else:
                if abs(lat) <= 85 and abs(lon) <= 180:
                    self.go_to(lat, lon, f"{lat}, {lon}")
                else:
                    results.textContent = "Enter latitude ±85° and longitude ±180°."
                    results.hidden = False
                return
        results.textContent = "Searching Canadian places…"
        results.hidden = False
        try:
            places = await request_json("/api/search?q=" + window.encodeURIComponent(query))
            if version != self.search_generation:
                return
            results.clear()
            for place in places:
                button = node("button", place["name"])
                button.type = "button"
                button.bind("click", lambda _, p=place: self.go_to(*p["point"], p["name"]))
                results.appendChild(button)
            if not places:
                results.textContent = "No Canadian places found."
        except Exception as exc:
            if version == self.search_generation:
                results.textContent = str(exc)

    def submit_chat(self, event):
        event.preventDefault()
        question = document["question"].value.strip()
        if question:
            aio.run(self.ask(question))
        document["question"].value = ""

    async def assistant_action(self, question):
        """Interpret explicit commands through the existing dashboard controls."""
        command = " ".join(question.lower().strip(" .!?").split())
        for prefix in ("please ", "can you ", "could you "):
            if command.startswith(prefix):
                command = command[len(prefix):]
        if command in ("help", "what can you do", "show commands"):
            return ("Ask about datasets, WUI, confidence, coverage or exporting. Commands include "
                    "‘show Canada’, ‘switch to streets’, ‘open analytics’, ‘load test 2’, "
                    "‘set proximity distance to 50 m’, ‘compute NDVI’ and ‘run WUI’. "
                    "Ask for one action at a time.")
        if command in ("show canada", "view all canada", "go to canada"):
            self.canada()
            return "Showing the Canada-wide map."
        for prefix in ("switch to ", "change basemap to "):
            if command.startswith(prefix):
                basemap = {"satellite": "aerial", "street": "streets"}.get(command[len(prefix):],
                                                                          command[len(prefix):])
                if basemap in self.bases:
                    document.select_one(f'[name="base"][value="{basemap}"]').checked = True
                    self.set_base(basemap)
                    return f"Switched to {basemap}."
        if command.startswith("open "):
            module = {"homes ai": "homes", "vegetation": "vegetation", "wui": "wui",
                      "wui analysis": "wui", "analytics": "analytics"}.get(command[5:])
            if module:
                self.choose_module(module)
                return f"Opened {LABELS[module]}."
        if command in ("load test 1", "load test 2", "load archived test 1", "load archived test 2"):
            if self.busy:
                return "An analysis is in progress. Try again when it finishes."
            await self.archive(command[-1])
            return document["status-text"].textContent
        if command in ("run wui", "estimate wui proximity", "compute ndvi", "run detection"):
            if self.busy:
                return "An analysis is in progress."
            if command == "run detection":
                self.detect()
            else:
                self.vegetation(command != "compute ndvi")
            return document["status-text"].textContent
        for label, control in (("proximity distance", "distance"), ("ndvi cutoff", "ndvi"),
                               ("confidence", "confidence"), ("opacity", "opacity")):
            prefix = f"set {label} to "
            if command.startswith(prefix):
                slider = document[control]
                raw = command[len(prefix):].rstrip(" m%")
                try:
                    value = float(raw)
                    if not float(slider.min) <= value <= float(slider.max):
                        raise ValueError()
                except ValueError:
                    return f"Choose a {label} between {slider.min} and {slider.max}."
                slider.value = raw
                self.slider(control, slider.value)
                return f"Set {label} to {document[control + '-value'].textContent}."
        return None

    def assistant_controls(self):
        return {name: document[name].value for name in
                ("confidence", "opacity", "tiles", "ndvi", "distance", "start", "end")}

    def assistant_state(self):
        return (self.generation, self.region, self.run_key, self.veg_key, self.module,
                self.basemap, self.assistant_controls())

    async def apply_plan(self, actions, button, feedback, planned_state):
        if self.applying_plan or self.busy:
            feedback.textContent = "An action is still running. Try again after it finishes."
            return
        if planned_state != self.assistant_state():
            button.disabled = True
            feedback.textContent = "The workspace changed. Ask for an updated plan."
            return
        self.applying_plan = True
        button.disabled = True
        completed = []
        try:
            for step in actions:
                label = step["type"].replace("_", " ")
                feedback.textContent = "Applying " + label + "…"
                detail = await self.execute_step(step)
                if detail:
                    label += " (" + detail + ")"
                completed.append(label)
            feedback.textContent = "Completed: " + ", ".join(completed) + "."
        except Exception as exc:
            feedback.textContent = ("Completed: " + ", ".join(completed) + ". " if completed else "") + str(exc)
        finally:
            self.chat_history.append("Action outcome: " + feedback.textContent)
            self.applying_plan = False

    async def execute_step(self, step):
        kind, value = step["type"], step["value"].strip()
        simple = {"canada": self.canada, "draw": self.drawer.enable, "pilot": self.pilot,
                  "clear": self.clear_results, "reset": self.reset}
        if kind in simple:
            simple[kind]()
        elif kind == "region" and value in config["regions"]:
            document["region"].value = value
            self.navigate(config["regions"][value], value)
        elif kind == "basemap" and value in self.bases:
            document.select_one(f'[name="base"][value="{value}"]').checked = True
            self.set_base(value)
        elif kind == "module" and value in LABELS:
            self.choose_module(value)
        elif kind == "search" and value:
            document["search"].value = value
            self.search_generation += 1
            await self.search(value, self.search_generation)
            return "search results shown in the header"
        elif kind == "go_to":
            lat, lon = (float(field) for field in value.split(","))
            if not (abs(lat) <= 85 and abs(lon) <= 180):
                raise ValueError("Coordinates are outside the map limits.")
            self.go_to(lat, lon, value)
        elif kind == "select_bounds":
            w, south, e, north = (float(field) for field in value.split(","))
            if not (-180 <= w < e <= 180 and -85 <= south < north <= 85):
                raise ValueError("Invalid rectangle bounds.")
            self.select([w, south, e, north])
            self.navigate(self.aoi, "Selected area")
        elif kind == "zoom" and -4 <= int(value) <= 4:
            self.map.setZoom(self.map.getZoom() + int(value))
        elif kind == "archive" and value in ("1", "2"):
            if not await self.archive(value):
                raise ValueError(document["status-text"].textContent or "Could not load the archive.")
        elif kind in ("detect", "vegetation", "wui"):
            success = await (self.detect_async() if kind == "detect" else self.vegetation_async(kind == "wui"))
            if not success:
                raise ValueError(document["status-text"].textContent or "The analysis did not finish.")
            if kind == "detect":
                return f"{len(self.run['buildings'])} candidates"
            if kind == "wui":
                return document["wui-summary"].textContent
            return document["vegetation-summary"].textContent
        elif kind in ("confidence", "opacity", "tiles", "ndvi", "distance"):
            slider = document[kind]
            if not float(slider.min) <= float(value) <= float(slider.max):
                raise ValueError(f"{kind} is outside the dashboard's range.")
            slider.value = value
            self.slider(kind, slider.value)
        elif kind in ("start", "end"):
            document[kind].value = date.fromisoformat(value).isoformat()
        elif kind == "export" and value in ("csv", "geojson", "summary"):
            link = document["run-summary" if value == "summary" else value]
            if link.hidden:
                raise ValueError("Run an analysis or load a case to enable the requested export.")
            document["exports"].open = True
            link.click()
            return "download requested; the link is also under Export results"
        else:
            raise ValueError("This action or value is unsupported by the dashboard.")
        return None

    def show_plan(self, log, actions):
        block = node("div")
        steps = node("ol")
        for step in actions:
            value = " · " + step["value"] if step["value"] else ""
            steps.appendChild(node("li", step["type"].replace("_", " ") + value))
        block.appendChild(steps)
        apply = node("button", "Apply actions")
        feedback = node("p")
        feedback.attrs["role"] = "status"
        snapshot = self.assistant_state()
        apply.bind("click", lambda _: aio.run(self.apply_plan(actions, apply, feedback, snapshot)))
        block.appendChild(apply)
        block.appendChild(feedback)
        log.appendChild(block)

    async def ask(self, question):
        log = document["chat"]
        user = node("p", question)
        user.class_name = "user"
        answer = node("p", "Looking at the workspace…")
        log.appendChild(user)
        log.appendChild(answer)
        model_option = document.select_one("#use-model")
        use_model = bool(model_option and model_option.checked)
        initial = self.assistant_state()
        try:
            if not use_model:
                local = await self.assistant_action(question)
                if local is not None:
                    answer.textContent = local
                    return
            result = await request_json("/api/assistant", {
                "question": question, "run": self.run_key, "vegetation": self.veg_key,
                "region": self.region, "aoi": self.aoi, "use_model": use_model,
                "history": self.chat_history[-8:], "controls": {
                    **self.assistant_controls(), "module": self.module, "basemap": self.basemap,
                },
            })
            reply = result["answer"]
            if result.get("mode") == "fallback":
                local = await self.assistant_action(question)
                reply = "OpenAI is unavailable. Local assistant: " + (local or reply)
            answer.textContent = reply
            self.chat_history.extend(["User: " + question, "Assistant: " + reply])
            self.chat_history = self.chat_history[-8:]
            if result.get("actions"):
                if self.assistant_state() == initial:
                    self.show_plan(log, result["actions"])
                else:
                    answer.textContent += " The workspace changed while preparing this plan. Ask again."
        except Exception as exc:
            answer.textContent = str(exc)
        finally:
            log.scrollTop = log.scrollHeight


Workspace()
