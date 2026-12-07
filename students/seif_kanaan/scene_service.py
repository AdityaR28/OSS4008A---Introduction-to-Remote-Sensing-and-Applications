"""Bounded background requests and short-lived event rasters for the Colab preview."""
from collections import OrderedDict
from concurrent.futures import Future, ThreadPoolExecutor
from dataclasses import dataclass
from datetime import date, datetime, timezone
from math import cos, isfinite, radians
from secrets import token_urlsafe
from threading import Lock
from time import monotonic

from imagery_catalog import IMAGERY, SCENE_LAYERS


@dataclass(frozen=True)
class SceneRequest:
    layer: str
    dates: tuple
    bounds: tuple
    periods: tuple
    event: date | None
    polarization: str | None
    auto_dates: bool = False

    @classmethod
    def from_query(cls, parameters):
        layer = parameters.get("layer", "")
        if layer not in SCENE_LAYERS:
            raise ValueError("Choose a supported event scene layer.")
        mode = parameters.get("mode", "split")
        if mode not in ("single", "split", "swipe"):
            raise ValueError("Choose Swipe, Side by side, or Single.")
        auto = parameters.get("auto", "0")
        if auto not in ("0", "1"):
            raise ValueError("The automatic dates option must be 0 or 1.")
        auto_dates = auto == "1"
        periods = ("a",) if mode == "single" else ("a", "b")
        dates = []
        today = datetime.now(timezone.utc).date()
        for period in periods:
            raw = parameters.get(period, "")
            try:
                day = date.fromisoformat(raw)
            except ValueError:
                raise ValueError(f"Enter a valid date for period {period.upper()}.") from None
            if day.isoformat() != raw or day > today or (not auto_dates and day < IMAGERY[layer].first_day):
                raise ValueError(f"Choose a date from {IMAGERY[layer].first_day.isoformat()} through today.")
            dates.append(day)
        if len(dates) == 2 and dates[0] == dates[1]:
            raise ValueError("Choose different dates for periods A and B.")
        try:
            bounds = tuple(round(float(part), 5) for part in parameters.get("bbox", "").split(","))
        except ValueError:
            bounds = ()
        if len(bounds) != 4 or not all(map(isfinite, bounds)):
            raise ValueError("Select a local area with four valid bounds.")
        west, south, east, north = bounds
        if not (-180 <= west < east <= 180 and -84 <= south < north <= 84):
            raise ValueError("Select a local study area within the map coverage.")
        width_km = (east - west) * 111.32 * cos(radians((south + north) / 2))
        height_km = (north - south) * 111.32
        if width_km > 75 or height_km > 75 or (east - west) > 10:
            raise ValueError("Select a study area up to 75 km wide and 75 km tall.")
        raw_event = parameters.get("event", "")
        event = date.fromisoformat(raw_event) if raw_event else None
        if event and len(dates) == 2 and not min(dates) < event <= max(dates):
            event = None
        polarization = parameters.get("polarization") or None
        if polarization and (layer != "sar" or polarization not in ("vv", "vh")):
            raise ValueError("Choose VV or VH for a Sentinel-1 SAR scene.")
        return cls(layer, tuple(day.isoformat() for day in dates), bounds, periods, event, polarization, auto_dates)


@dataclass
class Job:
    token: str
    future: Future
    touched: float


class SceneJobs:
    """Reuse requests across mode changes while keeping CPU, requests and memory bounded."""
    def __init__(self):
        self.lock = Lock()
        self.jobs = OrderedDict()
        self.pool = ThreadPoolExecutor(max_workers=2, thread_name_prefix="event-scene")

    def submit(self, request, render):
        now = monotonic()
        with self.lock:
            completed = [key for key, job in self.jobs.items() if job.future.done()]
            for key in completed:
                job = self.jobs[key]
                lifetime = 12 if job.future.exception() else 900
                if now - job.touched > lifetime:
                    del self.jobs[key]
            if request in self.jobs:
                job = self.jobs[request]
                if not job.future.done() or not job.future.exception():
                    job.touched = now
                    self.jobs.move_to_end(request)
                return job
            if sum(not job.future.done() for job in self.jobs.values()) >= 4:
                return None
            if len(self.jobs) >= 8:
                oldest = next(key for key, item in self.jobs.items() if item.future.done())
                del self.jobs[oldest]
            job = Job(token_urlsafe(18), self.pool.submit(render, request), now)
            self.jobs[request] = job
            return job

    def image(self, token, period):
        with self.lock:
            for key, job in self.jobs.items():
                if job.token != token:
                    continue
                if job.future.done() and job.future.exception() is None:
                    job.touched = monotonic()
                    self.jobs.move_to_end(key)
                    return job.future.result()[1].get(period)
                break
        return None

    def close(self):
        self.pool.shutdown(wait=False, cancel_futures=True)
