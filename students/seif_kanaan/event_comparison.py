"""Resolve a chat request into safe settings for the satellite comparison map."""

from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
import json
import math
import re
from urllib.parse import urlencode
from urllib.request import urlopen

from assistant_knowledge import GIBS, PLACE_NOTES, local_places, normalized, source
from imagery_catalog import IMAGERY


@dataclass(frozen=True)
class Event:
    title: str
    pattern: str
    place: str
    lat: float
    lon: float
    date: str
    before: str
    after: str
    dataset: str
    zoom: int
    details: str
    sources: tuple
    history: str = ""


JASPER_SCENES = {"a": "S2B_11UMU_20240720_0_L2A", "b": "S2B_11UMU_20240819_0_L2A"}
STAC_ITEMS = "https://earth-search.aws.element84.com/v1/collections/sentinel-2-l2a/items/"

EVENTS = (
    Event(
        "2024 Jasper Wildfire Complex", r"\bjasper\b.*\b(?:wild ?fire|fire)\b|\b(?:wild ?fire|fire)\b.*\bjasper\b",
        "Jasper National Park, Alberta", 52.794, -118.083,
        "2024-07-22", "2024-07-20", "2024-08-19", "falsecolor", 10,
        "Parks Canada reported the first fires on July 22. The fire reached the Jasper townsite on July 24. "
        "The comparison spans the area around Jasper and the valley to its south.",
        (
            source("Parks Canada wildfire timeline",
                   "https://parks.canada.ca/pn-np/ab/jasper/visit/feu-alert-fire/feudeforet-jasper-wildfire/chronologie-timeline"),
            source("July 20 Sentinel-2 acquisition", STAC_ITEMS + JASPER_SCENES["a"]),
            source("August 19 Sentinel-2 acquisition", STAC_ITEMS + JASPER_SCENES["b"]),
        ),
    ),
    Event(
        "2023 McDougall Creek wildfire", r"\bmcdougall(?: creek)?\b",
        "McDougall Creek, British Columbia", 49.95, -119.64,
        "2023-08-15", "2023-08-10", "2023-09-10", "falsecolor", 10,
        "The BC Wildfire Service first reported the fire on August 15. "
        "The case study also includes prepared Sentinel-2 layers and methods.",
        (
            source("BC Wildfire Service event summary",
                   "https://blog.gov.bc.ca/bcwildfire/case-study-explores-why-some-homes-are-more-likely-to-survive-a-wildland-urban-fire/"),
            source("McDougall Creek case study", "case-studies/index.html"),
        ),
    ),
    Event(
        "2021 Lower Fraser flood", r"\b(?:lower fraser|fraser valley)\b.*\b(?:flood|atmospheric river)|\b(?:flood|atmospheric river)\b.*\b(?:lower fraser|fraser valley)\b",
        "Lower Fraser Valley, British Columbia", 49.125, -122.15,
        "2021-11-14", "2021-11-09", "2021-11-18", "terra", 10,
        "The November atmospheric river brought severe flooding to the Fraser Valley. "
        "For radar observations and the candidate inundation analysis, open the saved case study.",
        (
            source("Environment and Climate Change Canada event summary",
                   "https://www.canada.ca/en/environment-climate-change/services/top-ten-weather-stories/2021.html"),
            source("Lower Fraser flood case study", "case-studies/flood.html"),
        ),
    ),
    Event(
        "2025 Hubbard Glacier earthquake", r"\b(?:hubbard(?: glacier)?|mount king george)\b",
        "Mount King George, Yukon–Alaska border", 60.55, -139.785,
        "2025-12-06", "2025-11-30", "2025-12-13", "terra", 10,
        "A magnitude 7.0 earthquake struck the Alaska–Yukon border region on December 6, 2025. "
        "USGS documented earthquake-triggered landslides and snow avalanches. The saved case uses Sentinel-1 radar to examine winter surface changes.",
        (
            source("USGS earthquake record", "https://earthquake.usgs.gov/earthquakes/eventpage/us6000rsy1"),
            source("Mount King George case study", "case-studies/earthquake.html"),
        ),
    ),
    Event(
        "2025 Law Lake tornado", r"\blaw lake\b",
        "Law Lake, Ontario", 48.795, -92.475,
        "2025-07-27", "2025-07-20", "2025-08-08", "terra", 11,
        "An EF2 tornado crossed forest near Law Lake on July 27, 2025. Western University’s Northern Tornadoes Project used satellite images to trace a 5.58 km damage path northeast of Mine Centre.",
        (source("Northern Tornadoes Project · Law Lake assessment", "https://www.uwo.ca/ntp/blog/2025/ontarios_first_ef2_tornado_recorded_in_nw_on_on_jul_27.html"),
         source("Law Lake tornado case study", "case-studies/tornado.html")),
    ),
    Event(
        "2021 Sumas Prairie flood", r"\b(?:sumas prairie|abbotsford)\b",
        "Sumas Prairie, British Columbia", 49.061, -122.119,
        "2021-11-16", "2021-11-09", "2021-11-18", "terra", 10,
        "Abbotsford documented flooding on Sumas Prairie on November 16, 2021. "
        "Floodwaters from the Nooksack River inundated the prairie, and the city issued evacuation orders. The Flood list also includes the December 2025 event.",
        (source("City of Abbotsford · November 16 flood bulletin",
                "https://www.abbotsford.ca/city-hall/news-media/emergency-update-residents-who-remain-sumas-prairie-must-evacuate-immediately"),),
    ),
    Event(
        "2025 Sumas Prairie flood", r"\b(?:sumas prairie|abbotsford)\b",
        "Sumas Prairie, British Columbia", 49.061, -122.119,
        "2025-12-11", "2025-12-04", "2025-12-14", "terra", 10,
        "Abbotsford reported that floodwaters crossed into the city on December 11, 2025. "
        "The city expanded evacuation orders as floodwaters entered the area.",
        (source("City of Abbotsford · December 11 flood bulletin",
                "https://www.abbotsford.ca/city-hall/news-media/floodwaters-cross-abbotsford-and-evacuation-orders-expanded"),),
    ),
    Event(
        "2012 Haida Gwaii earthquake", r"\bhaida gwaii\b",
        "Haida Gwaii, British Columbia", 52.6, -132.3,
        "2012-10-27", "2012-10-20", "2012-11-03", "terra", 10,
        "Earthquakes Canada dates the earthquake to October 27 local time. The map shows the coastal setting around the epicentre.",
        (source("Earthquakes Canada · Haida Gwaii earthquake",
                "https://earthquakescanada.nrcan.gc.ca/recent/2012/20121028.0304/index-en.php"),),
    ),
)

DATASET_MIN = {key: product.first_day for key, product in IMAGERY.items()}
DATASET_NAMES = {key: product.title for key, product in IMAGERY.items()}
MONTH_NUMBERS = dict(zip(
    ("january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november", "december"),
    range(1, 13),
))
MONTH_NUMBERS.update({month[:3]: number for month, number in tuple(MONTH_NUMBERS.items())})
MONTH_NUMBERS["sept"] = 9
MONTH_PATTERN = r"(?:" + "|".join(MONTH_NUMBERS) + r")\.?"
YEAR_PATTERN = r"(?:19|20)\d{2}"
DATE_TOKEN = re.compile(
    rf"(?<!\d)(?P<iso_year>{YEAR_PATTERN})[-/](?P<iso_month>\d{{1,2}})[-/](?P<iso_day>\d{{1,2}})(?!\d)"
    rf"|\b(?P<month>{MONTH_PATTERN})\s+(?P<day>\d{{1,2}})(?:st|nd|rd|th)?\b(?:,?\s+(?P<year>{YEAR_PATTERN})\b)?"
    rf"|\b(?P<day_first>\d{{1,2}})(?:st|nd|rd|th)?\s+(?P<month_second>{MONTH_PATTERN})\b(?:,?\s+(?P<year_second>{YEAR_PATTERN})\b)?"
)
COORDINATES = re.compile(r"(?<![\d.])(-?\d{1,2}\.\d+|[4-8]\d)\s*,\s*(-?\d{1,3}\.\d+|-\d{2,3})(?![\d.])")
BEFORE_AFTER = r"\bbefore\s*(?:and|/|&|[-–]\s*)\s*after\b|\bpre\s*[-–]?\s*(?:and|/|&)\s*post\b"
DISPLAY = r"\b(?:show|open|load|display|map|visuali[sz]e|pull up|set up|configure)\b"
SETTING = r"\b(?:date|time|period|zoom|swipe|side.by.side|split|single|layer|dataset|ndvi|ndwi|ndsi|d?nbr|sar|radar|hotspots?|sentinel|viirs|modis|aqua|terra|colou?r)\b"
MODE_PATTERNS = (("swipe", r"\bswipe\b"), ("split", r"\bside[ -]+by[ -]+side\b|\bsplit\b"),
                 ("single", r"\bsingle\b(?:[ -](?:pane|view|mode|period))?"))
EDIT_REQUEST = r"^(?:use|switch|change|try|move|make|set|now|actually|show (?:it|the same))\b"
MODE_ONLY = r"(?:swipe|side[ -]+by[ -]+side|split|single)(?: mode)?(?: please)?[.!]?"
CLARIFIER = "To set up the comparison, "


def words(text):
    return " ".join(normalized(text).split())


def matching_events(query):
    """A date from a different year may refer to a different event at this site."""
    named_years = set(re.findall(rf"\b({YEAR_PATTERN})\b", query))
    return [event for event in EVENTS if re.search(event.pattern, query) and (
        not named_years or event.date[:4] in named_years
    )]


def pending_request(history):
    if not history:
        return ""
    last = history[-1]
    if last.get("role") != "assistant" or not (last.get("pending") or last.get("content", "").startswith(CLARIFIER)):
        return ""
    parts = []
    for item in reversed(history):
        if item.get("role") == "user":
            parts.append(item.get("content", ""))
        elif not item.get("pending") and not item.get("content", "").startswith(CLARIFIER):
            break
    return " ".join(reversed(parts))[-1200:]


def comparison_requested(question, history=(), previous=None):
    query = words(question)
    if re.match(r"(?:can you (?:explain|tell me) )?how\b|what (?:is|does|did|would|should)\b", query):
        return False
    if re.search(r"\b(?:live|real-time|forecast|evacuate|emergency alert)\b|right now", query):
        return False
    if re.search(BEFORE_AFTER + r"|\bside[ -]+by[ -]+side\b|\bcompare\b", query):
        return not re.search(r"\bcase studies\b", query)
    if re.search(DISPLAY, query) and (
        matching_events(query) or (re.search(r"\bbefore\b", query) and re.search(r"\bafter\b", query))
        or (DATE_TOKEN.search(query) and re.search(r"\b(?:satellite|imagery|map)\b", query))
    ):
        return True
    if previous and (re.fullmatch(MODE_ONLY, query) or (
        re.match(EDIT_REQUEST, query) and (re.search(SETTING, query) or DATE_TOKEN.search(query))
    )):
        return True
    return bool(pending_request(history) and (
        DATE_TOKEN.search(query) or COORDINATES.search(query) or _places_in(query)
        or re.fullmatch(r"[a-z][a-z .'’-]{2,65}(?:, [a-z .]{2,28})?", query)
    ))


def read_dates(query, default_year=None):
    """Parse ISO dates and English month names without guessing numeric formats."""
    present_years = set(re.findall(rf"\b({YEAR_PATTERN})\b", query))
    shared_year = next(iter(present_years)) if len(present_years) == 1 else default_year
    dates = []
    invalid = False
    for token in DATE_TOKEN.finditer(query):
        groups = token.groupdict()
        year = groups["iso_year"] or groups["year"] or groups["year_second"] or shared_year
        month = groups["iso_month"] or MONTH_NUMBERS.get((groups["month"] or groups["month_second"] or "").rstrip("."))
        day = groups["iso_day"] or groups["day"] or groups["day_first"]
        if not year:
            invalid = True
            continue
        try:
            value = date(int(year), int(month), int(day))
        except (TypeError, ValueError):
            invalid = True
            continue
        dates.append(value)
    return dates, invalid


def iso_date(text):
    if not isinstance(text, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", text):
        return None
    try:
        return date.fromisoformat(text)
    except ValueError:
        return None


def extracted_date(inferred, key, text, default_year):
    value = iso_date(inferred.get(key))
    if not value:
        return None
    # Check model-normalized dates against the user's actual words.
    found, _ = read_dates(text, default_year)
    return value if value in found else None


def _places_in(query):
    matches = []
    for item in local_places():
        province = words(item["province"])
        aliases = {words(item["name"]), *(words(alias) for alias in item["aliases"])}
        if any(len(alias) > 2 and alias != province and re.search(rf"\b{re.escape(alias)}\b", query)
               for alias in aliases):
            matches.append(item)
    return matches


def canada_coordinates(lat, lon):
    return math.isfinite(lat) and math.isfinite(lon) and 41.6 <= lat <= 83.2 and -141.1 <= lon <= -52.5


def geocode(place):
    """Resolve a visitor-supplied name against the Explorer's Canadian search service."""
    parameters = urlencode({
        "SingleLine": place, "sourceCountry": "CAN", "f": "json",
        "maxLocations": 8, "outFields": "Match_addr,City,Region,Country,Addr_type",
    })
    url = "https://geocode.arcgis.com/arcgis/rest/services/World/GeocodeServer/findAddressCandidates?" + parameters
    try:
        with urlopen(url, timeout=4) as response:
            candidates = json.loads(response.read(200_000)).get("candidates", [])
    except (OSError, ValueError, AttributeError):
        return None
    requested = words(place)
    for candidate in candidates:
        attributes = candidate.get("attributes") or {}
        if attributes.get("Country") not in ("CAN", "Canada") or candidate.get("score", 0) < 90:
            continue
        label = candidate.get("address", "")
        if not label or len(label) > 140:
            continue
        match_name = words(label.split(",")[0])
        parts = [words(part) for part in place.split(",")]
        if parts[0] != match_name and not re.search(rf"\b{re.escape(match_name)}\b", requested):
            continue
        try:
            lat, lon = float(candidate["location"]["y"]), float(candidate["location"]["x"])
        except (KeyError, TypeError, ValueError):
            continue
        if canada_coordinates(lat, lon):
            return label, lat, lon
    return None


def place_from_text(query, inferred):
    candidates = _places_in(query)
    coordinates = COORDINATES.search(query)
    if coordinates:
        lat, lon = map(float, coordinates.groups())
        if canada_coordinates(lat, lon):
            return (f"{lat:.4f}, {lon:.4f}", lat, lon), None
        return None, "give coordinates inside the Canadian map coverage."
    if len(candidates) == 1:
        place = candidates[0]
        return (place["label"], place["lat"], place["lon"]), None
    if len(candidates) > 1:
        return None, "tell me which location to centre. Each comparison covers one area."

    model_place = inferred.get("place")
    if isinstance(model_place, str):
        model_place = words(model_place)
        if 2 < len(model_place) <= 90 and re.search(rf"(?<!\w){re.escape(model_place)}(?!\w)", query):
            return geocode(model_place), None
    place_starts = list(re.finditer(r"\b(?:in|near|around|at|over|for|compare)\s+", query))
    for match in reversed(place_starts):
        name = re.match(
            rf"([a-z][a-z .,'’–-]{{2,72}}?)(?=\s+(?:on|from|between|before|after|using|with|{YEAR_PATTERN})\b|$)",
            query[match.end():],
        )
        if name:
            label = name.group(1).strip(" ,.")
            if not re.search(r"\b(?:wildfire|fire|flood|tornado|earthquake|before|after|satellite|imagery)\b", label):
                return geocode(label), None
    return None, None


def dataset_requested(query):
    if re.search(r"\bd?nbr\b|burn severity|burn ratio", query):
        return "nbr"
    if re.search(r"\bndwi\b|water index", query):
        return "ndwi"
    if re.search(r"\bsar\b|radar|sentinel[ -]?1\b|backscatter", query):
        return "sar"
    if re.search(r"\bndsi\b|snow (?:& ice )?cover|snow index", query):
        return "ndsi"
    if re.search(r"hotspots?|thermal anomal", query):
        return "hotspots"
    if re.search(r"sentinel[ -]?2\b|high[ -]?res(?:olution)? optical", query):
        return "sentinel"
    if re.search(r"\bndvi\b|vegetation index", query):
        return "ndvi"
    if re.search(r"false[ -]?colou?r|\b7[-–][ -]?2[-–][ -]?1\b|\bswir\b", query):
        return "falsecolor"
    if re.search(r"\bviirs\b|noaa[ -]?20", query):
        return "viirs"
    if re.search(r"\baqua\b", query):
        return "aqua"
    if re.search(r"\bterra\b|(?:true|natural)[ -]?colou?r", query):
        return "terra"
    return None


def dates_around(event_date, query, dataset):
    if dataset == "ndvi":
        month = event_date.replace(day=1)
        return (month - timedelta(days=1)).replace(day=1), (month + timedelta(days=32)).replace(day=1)
    if re.search(r"\bflood\b|inundation", query):
        offset = 3
    elif re.search(r"\bwild ?fire\b|\btornado\b|earthquake", query):
        offset = 14
    else:
        offset = 7
    return event_date - timedelta(days=7), min(event_date + timedelta(days=offset), utc_today())


def utc_today():
    return datetime.now(timezone.utc).date()


def plan_comparison(question, history=(), inferred=None, previous=None, resolved_event=None, lookup=False):
    """Return one validated comparison or one follow-up when information is missing."""
    if not resolved_event and not comparison_requested(question, history, previous):
        return None, None
    extracted = inferred if isinstance(inferred, dict) else {}
    query = words(question)
    pending = pending_request(history)
    full_query = words(f"{pending} {question}")
    events = [resolved_event] if resolved_event else [] if lookup else matching_events(full_query)
    if len(events) > 1:
        return None, CLARIFIER + "tell me which one of those events to open."
    event = events[0] if events else None
    same_place = previous and not pending and not event and (
        not _places_in(query) and not COORDINATES.search(query)
        and (re.match(EDIT_REQUEST, query) or re.fullmatch(MODE_ONLY, query))
        and not isinstance(extracted.get("place"), str)
    )
    mode = next((value for value, pattern in MODE_PATTERNS if re.search(pattern, query)), None)
    if mode is None:
        mode = next((value for value, pattern in MODE_PATTERNS if re.search(pattern, full_query)), None)
    dataset = dataset_requested(full_query)
    if event:
        title = event.title
        place, lat, lon = event.place, event.lat, event.lon
        zoom = event.zoom
        dataset = dataset or event.dataset
        anchor = iso_date(event.date)
        before, after = iso_date(event.before), iso_date(event.after)
        details = event.details
        sources = list(event.sources)
    elif same_place:
        title, place, lat, lon = (previous[key] for key in ("title", "place", "lat", "lon"))
        zoom = previous.get("zoom", 10)
        dataset = dataset or previous["dataset"]
        mode = mode or previous["mode"]
        anchor = iso_date(previous.get("event_date"))
        before, after = iso_date(previous["before"]), iso_date(previous["after"])
        details = previous.get("details", "")
        sources = [entry for entry in previous.get("sources", []) if "/sentinel-2-l2a/items/" not in entry["href"]]
    else:
        resolved, error = place_from_text(full_query, extracted)
        if not resolved:
            return None, CLARIFIER + (error or "give me a Canadian place or latitude and longitude, plus the event date or both imagery dates.")
        place, lat, lon = resolved
        title = place
        zoom = 10
        dataset = dataset or ("falsecolor" if re.search(r"\bwild ?fire\b", full_query) else "terra")
        anchor = before = after = None
        details = ""
        sources = [PLACE_NOTES]

    default_year = str(anchor.year) if anchor else (before.isoformat()[:4] if before else None)
    selected_dates, malformed = read_dates(full_query, default_year)
    if malformed:
        return None, CLARIFIER + "give me valid dates in YYYY-MM-DD format, including the year."
    extracted_before = extracted_date(extracted, "before", full_query, default_year)
    extracted_after = extracted_date(extracted, "after", full_query, default_year)
    extracted_anchor = extracted_date(extracted, "event_date", full_query, default_year)
    if len(selected_dates) > 2 and not (extracted_before and extracted_after):
        return None, CLARIFIER + "tell me which two dates you want for the before and after images."
    if extracted_before and extracted_after:
        before, after = extracted_before, extracted_after
    elif len(selected_dates) == 2:
        before, after = selected_dates
    elif len(selected_dates) == 1:
        selected = selected_dates[0]
        before_asked = re.search(r"\b(?:before date|period a|baseline)\b", query)
        after_asked = re.search(r"\b(?:after date|period b|comparison date)\b", query)
        if before and after and (before_asked or extracted_before or (
            event and selected < anchor
        ) or (same_place and selected < before)):
            before = selected
        elif before and after and (after_asked or extracted_after or same_place or (
            event and selected > anchor
        )):
            after = selected
        elif not event:
            anchor = extracted_anchor or selected
            before, after = dates_around(anchor, full_query, dataset)
            details = f"I selected imagery dates around the event date you supplied ({anchor.isoformat()})."
            sources = [PLACE_NOTES]

    if not before or not after:
        return None, CLARIFIER + "give me the event date or the two imagery dates. YYYY-MM-DD works best."
    if anchor and not (len(selected_dates) >= 2) and dataset == "ndvi" and before.month == after.month and before.year == after.year:
        before, after = dates_around(anchor, full_query, dataset)
    if dataset == "ndvi":
        before, after = before.replace(day=1), after.replace(day=1)
    if not DATASET_MIN[dataset] <= before < after <= utc_today():
        return None, CLARIFIER + f"give me two distinct dates in order from {DATASET_MIN[dataset].isoformat()} through today for {DATASET_NAMES[dataset]}."

    additions = {}
    if event:
        additions["history"] = event.history or event.details
    elif same_place:
        additions["history"] = previous.get("history", details)
    if anchor:
        # A catalogue event's own date is an anchor, not a requested image date.
        additions["locked_dates"] = [
            key for key, day in (("before", before), ("after", after))
            if (day in selected_dates and (len(selected_dates) >= 2 or day != anchor))
        ]
        if same_place:
            for key, day in (("before", before), ("after", after)):
                if key in previous.get("locked_dates", ()) and day.isoformat() == previous[key] and key not in additions["locked_dates"]:
                    additions["locked_dates"].append(key)
        if same_place and before.isoformat() == previous["before"] and after.isoformat() == previous["after"] and dataset == previous["dataset"]:
            if previous.get("cloud_note"):
                additions["cloud_note"] = previous["cloud_note"]
    default_jasper_dates = event is EVENTS[0] and before.isoformat() == event.before and after.isoformat() == event.after
    previous_jasper_dates = same_place and previous.get("scenes") and (
        before.isoformat() == previous["before"] and after.isoformat() == previous["after"]
    )
    if dataset == "falsecolor" and not dataset_requested(full_query) and (default_jasper_dates or previous_jasper_dates):
        additions["scenes"] = dict(JASPER_SCENES)
        sources.extend(entry for entry in EVENTS[0].sources[1:] if entry not in sources)
    else:
        sources = [entry for entry in sources if "/sentinel-2-l2a/items/" not in entry["href"]]
    return {
        "title": title, "place": place, "lat": lat, "lon": lon, "zoom": zoom,
        "before": before.isoformat(), "after": after.isoformat(),
        "event_date": anchor.isoformat() if anchor else None,
        "dataset": dataset, "mode": mode or "split",
        "details": details or "I used the location and imagery dates you supplied.",
        "sources": sources if GIBS in sources else [*sources, GIBS],
        **additions,
    }, None
