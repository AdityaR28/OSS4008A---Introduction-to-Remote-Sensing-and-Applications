"""Validated detection request and shared imagery-to-export pipeline."""

import math
from dataclasses import dataclass
from datetime import UTC

from geometry import validate_bounds, validate_dates


@dataclass(frozen=True)
class DetectionRequest:
    bounds: tuple
    start: str
    end: str
    confidence: float = 0.55
    scene_cloud_max: float = 30

    def validate(self):
        validate_bounds(self.bounds)
        validate_dates(self.start, self.end)
        if not math.isfinite(self.confidence) or not 0.05 <= self.confidence <= 0.95:
            raise ValueError("Confidence must be between 0.05 and 0.95.")
        if not math.isfinite(self.scene_cloud_max) or not 0 <= self.scene_cloud_max <= 100:
            raise ValueError("Scene cloud maximum must be between 0 and 100.")
        return self


def run_detection(project, model, device, request, checkpoint_sha256=None):
    """Same Python call for standalone widgets and a host; no HTTP server/tunnel."""
    import time
    from datetime import datetime
    from pathlib import Path

    from file_utils import checksum
    from observation import detect_raster, fetch_observation, geographic_results, save_detection

    request.validate()
    if model is None:
        raise ValueError("Restore the preserved checkpoint before running detection.")
    rgb, valid, transform, crs, metadata = fetch_observation(
        request.bounds, request.start, request.end, request.scene_cloud_max
    )
    started = time.perf_counter()
    boxes, scores = detect_raster(model, device, rgb, valid, request.confidence)
    metadata.update(
        threshold=request.confidence,
        detection_count=len(boxes),
        scene_cloud_max=request.scene_cloud_max,
        inference_seconds=time.perf_counter() - started,
        model_checkpoint_sha256=checkpoint_sha256
        or checksum(Path(project) / "results/models/vessel_detector.pt", "sha256"),
        run_utc=datetime.now(UTC).isoformat(),
        canadian_accuracy_measured=False,
        validation_status="experimental predictions; not validated ground truth",
    )
    geojson = geographic_results(boxes, scores, transform, crs, metadata)
    stem = save_detection(project, rgb, boxes, scores, geojson, metadata)
    return {"geojson": geojson, "metadata": metadata, "output_stem": stem}
