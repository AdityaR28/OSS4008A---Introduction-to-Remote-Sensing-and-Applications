"""Shared location and case-study data; application logic is location-independent."""

import json
import re
from pathlib import Path

from geometry import validate_bounds, validate_dates


def load_config(path):
    """Reject incomplete or unsafe case settings before either UI starts."""
    config = json.loads(Path(path).read_text(encoding="utf-8"))
    presets = config["presets"]
    if config["default_location"] not in config["examples"]:
        raise ValueError("The default location must have a saved example.")
    for name, bounds in presets.items():
        validate_bounds(bounds)
        if name not in config["preset_labels"]:
            raise ValueError("Every preset needs a display label.")
    if not set(config["examples"]) <= presets.keys():
        raise ValueError("Every saved example needs a matching area preset.")
    pilot = config["pilot"]
    for name, bounds in pilot["bounds"].items():
        if not re.fullmatch(r"[a-z0-9_]+", name):
            raise ValueError("Pilot case IDs must be safe file names.")
        validate_bounds(bounds)
    if (
        pilot["default_case"] not in pilot["bounds"]
        or pilot["reproduction_case"] not in pilot["bounds"]
    ):
        raise ValueError("Pilot defaults must identify configured cases.")
    validate_dates(config["dates"]["start"], config["dates"]["end_exclusive"])
    validate_dates(pilot["start"], pilot["end_exclusive"])
    return config


CONFIG_PATH = Path(__file__).resolve().parents[1] / "data/project_config.json"
CONFIG = load_config(CONFIG_PATH)
PRESETS = CONFIG["presets"]
EXAMPLES = CONFIG["examples"]
DEFAULT_LOCATION = CONFIG["default_location"]
DEFAULT_BOUNDS = PRESETS[DEFAULT_LOCATION]
PRESET_LABELS = CONFIG["preset_labels"]
PILOT = CONFIG["pilot"]

APP_URL = "https://canada-ships-ports.streamlit.app/"
STUDENT = "Oritse-Tsegbemi Eyito"
CHECKPOINT_SHA256 = "aa57b80886d48b592209a09e65cbd6b1b657585add4d7dd11f76867268201721"
