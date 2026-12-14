"""eval_size_recall 的離線測試（不需 ultralytics；在 scripts 目錄執行）:

    python3 test_eval_size_recall.py
"""
import unittest

from eval_size_recall import bucket, bucket_names, iou, match, parse_labels, tally


class SizeRecallTest(unittest.TestCase):
    def test_bucket_edges(self):
        self.assertEqual([bucket(v) for v in (0, 15.9, 16, 31.9, 32, 300)],
                         ["0-16", "0-16", "16-32", "16-32", ">=32", ">=32"])
        self.assertEqual(bucket_names(), ["0-16", "16-32", ">=32"])

    def test_iou(self):
        self.assertEqual(iou((0, 0, 10, 10), (0, 0, 10, 10)), 1.0)
        self.assertEqual(iou((0, 0, 10, 10), (10, 0, 20, 10)), 0.0)
        self.assertAlmostEqual(iou((0, 0, 10, 10), (5, 0, 15, 10)), 1 / 3)

    def test_match_class_and_duplicates(self):
        gts = [(0, (0, 0, 10, 10)), (1, (20, 20, 30, 30))]
        preds = [(0, 0.9, (0, 0, 10, 10)), (0, 0.8, (0, 0, 10, 10)), (0, 0.7, (20, 20, 30, 30))]
        self.assertEqual(match(gts, preds), ({0}, 2))  # duplicate and wrong-class are false positives

    def test_parse_labels(self):
        (cls, box), = parse_labels("1 0.5 0.5 0.2 0.4\n\n", 100, 50)
        self.assertEqual(cls, 1)
        for got, want in zip(box, (40, 15, 60, 35)):
            self.assertAlmostEqual(got, want)
        (_, poly), = parse_labels("0 0.1 0.2 0.3 0.2 0.3 0.6", 10, 10)
        for got, want in zip(poly, (1, 2, 3, 6)):
            self.assertAlmostEqual(got, want)

    def test_tally_uses_base_input_height(self):
        # 640x480 image at base 320: a 40 px tall box is 20 input px; a 100 px box is 50
        gts = [(0, (0, 0, 40, 40)), (0, (100, 100, 200, 200))]
        total, hit, tp, fp = tally([(640, 480, gts, [(0, 0.9, (100, 100, 200, 200))])])
        self.assertEqual(total, {(0, "16-32"): 1, (0, ">=32"): 1})
        self.assertEqual((hit[0, "16-32"], hit[0, ">=32"], tp, fp), (0, 1, 1, 0))


if __name__ == "__main__":
    unittest.main()
