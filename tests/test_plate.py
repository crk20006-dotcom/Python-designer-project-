import csv
import json
import math
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

import plate

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"
FLANGE = json.loads((EXAMPLES / "flange.json").read_text())
BRACKET = json.loads((EXAMPLES / "bracket.json").read_text())


class LayoutTests(unittest.TestCase):
    def test_count_and_radii(self):
        holes, _ = plate.layout(FLANGE)
        self.assertEqual(len(holes), 7)
        self.assertEqual(holes[-1], plate.Hole("B", 90, 60, 44))
        for h in holes[:-1]:
            self.assertAlmostEqual(math.hypot(h.x-90, h.y-60), 44, places=5)

    def test_corner_order(self):
        holes, gap = plate.layout(BRACKET)
        self.assertEqual([(p.x, p.y) for p in holes], [(14, 12.5), (126, 12.5), (126, 72.5), (14, 72.5)])
        self.assertEqual(gap, 9.5)

    def test_positive_angle_counterclockwise(self):
        points, _ = plate.layout(dict(FLANGE, angle=90))
        self.assertEqual((points[0].x, points[0].y), (90, 104))

    def test_pitch_and_edge(self):
        for change in [dict(pitch_x=140), dict(pitch_y=82), dict(pitch_x=6, gap=0), dict(gap=10)]:
            with self.subTest(change=change), self.assertRaisesRegex(ValueError, "clearance"):
                plate.layout(dict(BRACKET, **change))

    def test_bore_too_large(self):
        with self.assertRaisesRegex(ValueError, "clearance"):
            plate.layout(dict(FLANGE, bore=84))

    def test_adjacent_overlap(self):
        with self.assertRaisesRegex(ValueError, "clearance"):
            plate.layout(dict(FLANGE, count=48))

    def test_minimum_equality(self):
        self.assertEqual(plate.layout(dict(BRACKET, gap=9.5))[1], 9.5)

    def test_reject_bad_data(self):
        for spec in [None, {}, dict(FLANGE, count=3.2), dict(FLANGE, count=True),
                     dict(FLANGE, width="80"), dict(FLANGE, width=math.nan),
                     dict(FLANGE, width=math.inf), dict(FLANGE, height=0),
                     dict(FLANGE, angle=-math.inf), dict(FLANGE, hole=.01234),
                     dict(FLANGE, gap=-1), dict(FLANGE, unexpected=1)]:
            with self.subTest(spec=spec), self.assertRaises(ValueError):
                plate.layout(spec)

    def test_duplicate_keys(self):
        with self.assertRaises(ValueError):
            json.loads('{"hole":8,"hole":6}', object_pairs_hook=plate.unique_keys)


class ExportTests(unittest.TestCase):
    def test_outline_matches_csv_after_y_flip(self):
        holes, _ = plate.layout(dict(FLANGE, angle=13))
        rows = list(csv.DictReader(plate.coordinates(holes).splitlines()))
        svg = ET.fromstring(plate.outline(180, 120, holes))
        self.assertEqual(svg.get("width"), "180mm")
        circles = svg.findall(".//{*}circle")
        self.assertEqual(len(circles), len(rows))
        for node, row in zip(circles, rows):
            self.assertEqual(node.get("id"), row["id"])
            self.assertAlmostEqual(float(node.get("cx")), float(row["x_mm"]))
            self.assertAlmostEqual(120 - float(node.get("cy")), float(row["y_mm"]))
            self.assertAlmostEqual(2 * float(node.get("r")), float(row["diameter_mm"]))

    def test_dxf(self):
        holes, _ = plate.layout(BRACKET)
        data = plate.dxf(140, 85, holes)
        self.assertEqual(data.splitlines().count("LINE"), 4)
        self.assertEqual(data.splitlines().count("CIRCLE"), 4)
        self.assertIn("10\n14\n20\n12.5\n30\n0\n40\n3\n", data)
        self.assertTrue(data.endswith("0\nEOF\n"))

    def test_published_preview(self):
        holes, gap = plate.layout(FLANGE)
        self.assertEqual(plate.preview(FLANGE, holes, gap), (EXAMPLES / "flange.svg").read_text(encoding="utf-8"))

    def test_no_partial_output_on_invalid_geometry(self):
        with tempfile.TemporaryDirectory() as d:
            out = Path(d) / "build"
            with self.assertRaises(ValueError):
                plate.generate(dict(FLANGE, hole=1000), out)
            self.assertFalse(out.exists())

    def test_no_overwrite(self):
        with tempfile.TemporaryDirectory() as d:
            out = Path(d) / "build"
            plate.generate(FLANGE, out)
            with self.assertRaises(FileExistsError):
                plate.generate(BRACKET, out)
            self.assertEqual(json.loads((out / "design.json").read_text()), FLANGE)
