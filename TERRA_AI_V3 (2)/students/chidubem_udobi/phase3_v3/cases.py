"""Rerun two Ontario imagery case studies without the browser."""
import argparse
import json
from pathlib import Path

from app import PILOT
from detector import detect

CASES = {"kanata-core": PILOT, "kanata-west": (-75.9324, 45.3116, -75.9292, 45.314)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="new directory for run JSON files")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    for name, area in CASES.items():
        result = detect(area, .45, 16, lambda _, message: print(f"{name} · {message}", flush=True))
        (args.output / f"{name}.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        print(f"{name} · {len(result['buildings'])} candidates")
