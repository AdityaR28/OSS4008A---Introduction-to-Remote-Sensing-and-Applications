"""Stable host API; notebook UI dependencies load only when requested."""

from detection import DetectionRequest as DetectionRequest
from detection import run_detection as run_detection


def create_project_view(project, model=None, device=None, metrics=None):
    from colab_dashboard import build_detection_app

    return build_detection_app(project, model, device, metrics or {})
