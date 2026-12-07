"""Validate the rectangle subset of LabelMe annotations for the future detector."""

import math


def validate_labelme(document):
    """Return actionable errors; an empty shapes list is a reviewed negative tile.

    This validates annotation structure, not image existence or label truth.
    Verify the actual image dimensions and save reviewer decisions separately.
    """
    errors = []
    width, height = document.get("imageWidth"), document.get("imageHeight")
    if not all(isinstance(x, (int, float)) and not isinstance(x, bool)
               and math.isfinite(x) and x > 0 for x in [width, height]):
        return ["imageWidth and imageHeight must be positive finite numbers"]
    if not isinstance(document.get("imagePath"), str) or not document["imagePath"].strip():
        errors.append("imagePath must identify the reviewed image")
    if not isinstance(document.get("shapes"), list):
        return errors + ["shapes must be a list"]
    for i, shape in enumerate(document["shapes"]):
        if not isinstance(shape, dict):
            errors.append(f"shape {i}: expected an object")
            continue
        if shape.get("label") != "factory" or shape.get("shape_type") != "rectangle":
            errors.append(f"shape {i}: expected factory rectangle")
            continue
        points = shape.get("points")
        if not (isinstance(points, list) and len(points) == 2
                and all(isinstance(p, list) and len(p) == 2 for p in points)):
            errors.append(f"shape {i}: expected two [x, y] corners")
            continue
        values = [v for p in points for v in p]
        if not all(isinstance(v, (int, float)) and not isinstance(v, bool)
                   and math.isfinite(v) for v in values):
            errors.append(f"shape {i}: corners must be finite numbers")
            continue
        (x1, y1), (x2, y2) = points
        if not all(0 <= x <= width and 0 <= y <= height for x, y in points):
            errors.append(f"shape {i}: rectangle outside image bounds")
        if x1 == x2 or y1 == y2:
            errors.append(f"shape {i}: rectangle has zero area")
    return errors
