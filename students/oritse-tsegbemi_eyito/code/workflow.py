"""One command interface for checks, assessment, training and optional review."""

import argparse
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[1]


def run(action="assess", project=PROJECT, epochs=20, output=None):
    """Import only the dependencies required by the requested operation."""
    project = Path(project)
    if action == "check":
        from delivery_assessment import run_checks

        return run_checks(project)
    if action == "assess":
        from delivery_assessment import build_delivery

        return build_delivery(project)
    if action == "train":
        from training import download_dataset, prepare_dataset, train_detector

        if output is None:
            raise ValueError(
                "Choose a separate training output folder; the delivery checkpoint is preserved."
            )
        target = Path(output).resolve()
        if target == project.resolve():
            raise ValueError("Train into a separate output folder.")
        manifest = prepare_dataset(target, download_dataset(target))
        return train_detector(target, manifest, epochs=epochs)
    if action == "review":
        from independent_review import open_review

        return open_review(project)
    if action == "map":
        from dashboard_adapter import create_project_view
        from public_backend import load_model

        model, device = load_model(project)
        return create_project_view(project, model, device)
    raise ValueError("Choose check, assess, train, review or map.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "action", choices=["check", "assess", "train", "review", "map"], nargs="?", default="check"
    )
    parser.add_argument("--project", type=Path, default=PROJECT)
    parser.add_argument("--epochs", type=int, default=20)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    result = run(args.action, args.project, args.epochs, args.output)
    if args.action not in {"map", "review"}:
        print(result)


if __name__ == "__main__":
    main()
