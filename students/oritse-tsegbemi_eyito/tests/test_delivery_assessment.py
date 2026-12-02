"""Scientific and delivery integrity checks; execute in Google Colab."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from canadian_pilot import score_boxes
from canadian_validation import checked_annotation
from delivery_assessment import audit_archive

PROJECT = Path(__file__).resolve().parents[1]


class DeliveryChecks(unittest.TestCase):
    def test_duplicate_predictions_cannot_match_one_label_twice(self):
        result = score_boxes([[0, 0, 10, 10], [0, 0, 10, 10]], [0.9, 0.8], [[0, 0, 10, 10]])
        self.assertEqual(
            (result["true_positives"], result["false_positives"], result["false_negatives"]),
            (1, 1, 0),
        )
        self.assertEqual(result["precision"], 0.5)

    def test_misses_and_empty_negative_have_defined_interpretation(self):
        result = score_boxes([], [], [[0, 0, 10, 10]])
        self.assertIsNone(result["precision"])
        self.assertEqual(result["recall"], 0)
        result = score_boxes([[0, 0, 10, 10]], [0.9], [])
        self.assertEqual(result["false_positives"], 1)
        self.assertIsNone(result["recall"])
        self.assertIsNone(score_boxes([], [], [])["precision"])

    def test_score_pairing_and_iou_boundary(self):
        with self.assertRaises(ValueError):
            score_boxes([[0, 0, 10, 10]], [], [])
        result = score_boxes([[0, 0, 10, 10]], [0.9], [[5, 0, 15, 10]], 0.5)
        self.assertEqual(result["true_positives"], 0)

    def test_archived_exports_agree(self):
        for stem in ["ships_2025-07-26_ccc66456ac88", "ships_2025-08-12_f33c2c479429"]:
            result = audit_archive(PROJECT, stem)
            self.assertFalse(result["accuracy_measured"])

    def test_corrupt_export_count_fails_closed(self):
        from delivery_assessment import read_json

        def corrupt(path):
            data = read_json(path)
            if str(path).endswith(".json") and not str(path).endswith(".geojson"):
                data["detection_count"] += 1
            return data

        with patch("delivery_assessment.read_json", side_effect=corrupt):
            with self.assertRaises(AssertionError):
                audit_archive(PROJECT, "ships_2025-07-26_ccc66456ac88")

    def test_blind_saint_john_template_is_excluded(self):
        label = json.loads((PROJECT / "data/canadian_pilot/saint_john_pilot.json").read_text())
        self.assertEqual(label["annotation_status"], "UNANNOTATED")
        self.assertFalse(checked_annotation(label))
        self.assertFalse(label.get("negative_confirmed", False))

    def test_independent_review_preserves_drafts_and_rejects_templates(self):
        import shutil

        from independent_review import prepare_reviews, score_review, sha

        original = PROJECT / "data/canadian_pilot/english_bay_pilot.json"
        before = sha(original)
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            shutil.copytree(PROJECT / "data/canadian_pilot", root / "data/canadian_pilot")
            destination = prepare_reviews(root)
            draft = destination / "english_bay_independent.json"
            label = json.loads(draft.read_text())
            self.assertEqual(label["shapes"], [])
            self.assertFalse(checked_annotation(label))
            with self.assertRaisesRegex(ValueError, "named reviewer"):
                score_review(root, "english_bay")
            label["review_notes"] = "Unfinished human review; retain this draft."
            draft.write_text(json.dumps(label))
            prepare_reviews(root)
            self.assertEqual(json.loads(draft.read_text())["review_notes"], label["review_notes"])
        self.assertEqual(sha(original), before)


if __name__ == "__main__":
    unittest.main(verbosity=2)
