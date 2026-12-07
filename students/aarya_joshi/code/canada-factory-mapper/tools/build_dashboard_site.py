"""Bundle dashboard assets and pipeline outputs into the private hosted demo.

Run after changing source artifacts or dashboard code. The Python service remains
the primary backend; this adapter exposes its prepared snapshot with the same API.
"""

import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from factory_mapper.service import FactoryService


def build(site_dir):
    target = Path(site_dir)
    bundle = FactoryService(ROOT).public_bundle()
    values = {
        "DATA": bundle,
        "HTML": (ROOT / "dashboard/index.html").read_text(),
        "APP_JS": (ROOT / "dashboard/app.js").read_text(),
        "CSS": (ROOT / "dashboard/styles.css").read_text(),
        "ASSISTANT_CSS": (ROOT / "dashboard/assistant.css").read_text(),
        "ASSISTANT_ENGINE": (ROOT / "dashboard/assistant-engine.mjs").read_text(),
        "VISION_UI": (ROOT / "dashboard/vision-ui.mjs").read_text(),
        "VISION_CSS": (ROOT / "dashboard/vision.css").read_text(),
    }
    runtime = (ROOT / "dashboard/worker_runtime.js").read_text()
    payload = "\n".join(f"const {key} = {json.dumps(value, separators=(',', ':'))};" for key, value in values.items())
    destination = target / "worker/index.js"
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(runtime.replace("/*__BUNDLE__*/", payload), encoding="utf-8")
    print(f"Built hosted snapshot API with {len(bundle['features'])} candidates: {destination}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--site-dir", type=Path, required=True)
    build(parser.parse_args().site_dir)
