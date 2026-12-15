"""compare_model_design 的離線測試（不需 ultralytics；在 scripts 目錄執行）:

    python3 test_compare_model_design.py
"""
import unittest

from compare_model_design import grid_points, parse_design, ratio, table


class ModelDesignTest(unittest.TestCase):
    def test_parse_design(self):
        self.assertEqual(parse_design("yolov8n-p2.yaml:416"), ("yolov8n-p2.yaml", 416))
        for bad in ("yolov8n.yaml", ":320", "yolov8n.yaml:big"):
            with self.assertRaises(ValueError):
                parse_design(bad)

    def test_grid_points(self):
        self.assertEqual(grid_points(320, [8.0, 16.0, 32.0]), 2100)
        self.assertEqual(grid_points(320, [4, 8, 16, 32]), 8500)

    def test_table_uses_first_row_as_baseline(self):
        rows = [("a.yaml", 320, 3_000_000, 2.0, 100, None, 10.0),
                ("b.yaml", 416, 3_000_000, 3.0, 400, 0.5, 15.0)]
        lines = table(rows).splitlines()
        self.assertEqual(lines[2], "| a | 320 | 3.00 | 2.00 | 1.00 | 100 | 1.00 | - | 10.0 | 1.00 |")
        self.assertEqual(lines[3], "| b | 416 | 3.00 | 3.00 | 1.50 | 400 | 4.00 | 50% | 15.0 | 1.50 |")
        self.assertEqual(ratio(1, 0), "-")


if __name__ == "__main__":
    unittest.main()
