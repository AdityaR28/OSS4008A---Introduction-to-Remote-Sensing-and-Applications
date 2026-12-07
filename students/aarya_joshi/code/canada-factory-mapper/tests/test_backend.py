"""Checks for failure modes that would corrupt the reference dataset or labels."""

from copy import deepcopy
import math
import unittest
from unittest.mock import patch
from tempfile import TemporaryDirectory
from pathlib import Path

from factory_mapper.pipeline import clean_records, download_snapshot, read_json, spatial_split, tile_requests, ROOT
from factory_mapper.annotations import validate_labelme


def feature(identity=1, **changes):
    # Test-only fabricated record; never written into the public source snapshot.
    a = dict(OBJECTID_1=identity, NpriID=identity, ReportYear=2024,
             NAICS__Code_SCIAN=331110, Latitude=43.25, Longitude=-79.8,
             CompanyName="Test fixture", FacilityName="Test fixture",
             City="Hamilton", ProvinceCode="ON", SectorDescriptionEn="Iron and Steel")
    a.update(changes)
    return {"attributes": a}


class BackendTests(unittest.TestCase):
    def setUp(self):
        self.config = read_json(ROOT / "config.json")

    def clean(self, features):
        return clean_records({"source_url": "test-fixture", "features": features}, self.config)

    def test_rejects_nonfinite_and_out_of_range_coordinates(self):
        for lat in [math.nan, math.inf, 0, 90]:
            with self.subTest(lat=lat):
                records, audit = self.clean([feature(Latitude=lat)])
                self.assertEqual(records, [])
                self.assertEqual(audit["invalid_coordinates"], 1)

    def test_deduplicates_by_facility_id(self):
        records, audit = self.clean([feature(), feature()])
        self.assertEqual(len(records), 1)
        self.assertEqual(audit["duplicate_facility"], 1)

    def test_excludes_wrong_year_nonmanufacturing_and_petroleum(self):
        records, audit = self.clean([feature(1, ReportYear=2023),
                                    feature(2, NAICS__Code_SCIAN=221112, SectorDescriptionEn="Electricity"),
                                    feature(3, NAICS__Code_SCIAN=324110), feature(4)])
        self.assertEqual([r["facility_id"] for r in records], ["4"])
        self.assertEqual(audit["wrong_year"], 1)
        self.assertEqual(audit["non_manufacturing_sector"], 1)
        self.assertEqual(audit["excluded_petroleum_coal"], 1)

    def test_source_naics_anomaly_is_preserved_without_inventing_a_code(self):
        records, audit = self.clean([feature(NAICS__Code_SCIAN=71515)])
        self.assertEqual(records[0]["source_naics_raw"], "71515")
        self.assertEqual(records[0]["naics"], "unverified")
        self.assertEqual(audit["retained_with_unverified_naics"], 1)

    def test_same_spatial_block_stays_in_one_split(self):
        self.assertEqual(spatial_split(43.26, -79.81), spatial_split(43.27, -79.82))

    def test_tile_geometry_is_lon_lat_and_not_a_training_label(self):
        records, _ = self.clean([feature()])
        tile = tile_requests(records, self.config)[0]
        west, south, east, north = tile["bbox_wgs84"]
        self.assertTrue(west < -79.8 < east)
        self.assertTrue(south < 43.25 < north)
        self.assertEqual(tile["imagery_status"], "not_downloaded")
        self.assertEqual(tile["annotation_status"], "not_annotated")

    def test_incomplete_download_is_not_saved(self):
        metadata = {"name": "fixture", "fields": [{"name": n} for n in
                    ["OBJECTID_1", "ReportYear", "NpriID", "CompanyName", "FacilityName",
                     "City", "ProvinceCode", "Latitude", "Longitude", "NAICS__Code_SCIAN", "SectorDescriptionEn"]]}
        replies = [metadata, {"objectIds": [1, 2]}, {"features": [feature()]}]
        with TemporaryDirectory() as directory, patch("factory_mapper.pipeline.get_json", side_effect=replies):
            target = Path(directory) / "snapshot.json"
            with self.assertRaisesRegex(ValueError, "Incomplete"):
                download_snapshot(self.config, target)
            self.assertFalse(target.exists())


class AnnotationTests(unittest.TestCase):
    def setUp(self):
        self.document = {"imagePath": "test-only.png", "imageWidth": 200, "imageHeight": 200,
                         "shapes": [{"label": "factory", "shape_type": "rectangle", "points": [[10, 20], [50, 70]]}]}

    def test_valid_rectangle_and_reviewed_negative(self):
        self.assertEqual(validate_labelme(self.document), [])
        self.document["shapes"] = []
        self.assertEqual(validate_labelme(self.document), [])

    def test_outside_image_and_zero_area(self):
        for points in [[[10, 20], [300, 70]], [[10, 20], [10, 70]]]:
            with self.subTest(points=points):
                self.document["shapes"][0]["points"] = points
                self.assertTrue(validate_labelme(self.document))

    def test_rejects_nan_and_wrong_label(self):
        self.document["shapes"][0]["points"][0][0] = math.nan
        self.assertTrue(validate_labelme(self.document))
        self.document["shapes"][0]["label"] = "warehouse"
        self.assertTrue(validate_labelme(self.document))


if __name__ == "__main__":
    unittest.main()
