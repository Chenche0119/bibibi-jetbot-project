"""summarize_gate_test 的離線測試（在 scripts 目錄執行）:

    python3 test_summarize_gate_test.py
"""
import csv, os, tempfile, unittest

from summarize_gate_test import (add_derived, check_keys, compare_to_baseline, comparison_markdown, parse_args,
                                 parse_log, summarize, to_markdown, write_csv)

LOG = (
    "progress 10%\rprogress 100%\n"
    "mAP50 0.874 mAP50-95 0.516 P 0.83 R 0.818\n"
    "person AP50 0.9 實例數 137\n"
    "gate_test conf=0.001: mAP50 0.805 mAP50-95 0.366 P 0.847 R 0.743\n"
    "   person AP50 0.785 P 0.924 R 0.679 實例數 36\n"
    "   dynamic_obstacle AP50 0.825 P 0.769 R 0.808 實例數 144\n"
    "Ultralytics 8.4.183\n"
    "   person AP50 0.111 P 0.1 R 0.1 實例數 1\n"
    "gate_test conf=0.25: mAP50 0.657 mAP50-95 0.32 P 0.902 R 0.673\n"
)


class ParseTest(unittest.TestCase):
    def test_parse(self):
        m = parse_log(LOG)
        self.assertEqual(m["test_mAP50"], 0.874)
        self.assertEqual(m["gate0.001_mAP50"], 0.805)
        self.assertEqual(m["gate0.001_person_AP50"], 0.785)
        self.assertEqual(m["gate0.25_R"], 0.673)
        self.assertNotIn("gate0.25_person_AP50", m)
        self.assertAlmostEqual(m["gap0.001_mAP50"], 0.069)

    def test_f1_from_p_r(self):
        m = parse_log("gate_test conf=0.25: mAP50 0.657 mAP50-95 0.32 P 0.902 R 0.673\n")
        self.assertAlmostEqual(m["gate0.25_F1"], 2 * 0.902 * 0.673 / (0.902 + 0.673), places=6)
        self.assertNotIn("gate0.001_F1", m)

    def test_min_class_ap50(self):
        m = parse_log(LOG)
        self.assertEqual(m["gate0.001_min_class_AP50"], 0.785)
        self.assertNotIn("gate0.25_min_class_AP50", m)  # conf=0.25 block has no per-class lines
        self.assertEqual(add_derived(dict(m))["gate0.001_min_class_AP50"], 0.785)  # idempotent

    def test_per_class_gap(self):
        m = parse_log(LOG)
        self.assertEqual(m["test_person_AP50"], 0.9)
        self.assertNotIn("test_Ultralytics_AP50", m)
        self.assertNotIn("test_dynamic_obstacle_AP50", m)  # not printed under the test line in LOG
        self.assertAlmostEqual(m["gap0.001_person_AP50"], 0.115)
        self.assertNotIn("gap0.001_dynamic_obstacle_AP50", m)  # needs both splits
        self.assertAlmostEqual(m["gap0.001_max_class_AP50"], 0.115)  # only person has a gap here
        self.assertEqual(add_derived(dict(m))["gap0.001_max_class_AP50"], m["gap0.001_max_class_AP50"])
        self.assertAlmostEqual(m["gap0.001_mean_class_AP50"], 0.115)
        two = add_derived({"test_a_AP50": 0.9, "gate0.001_a_AP50": 0.8, "test_b_AP50": 0.7, "gate0.001_b_AP50": 0.7})
        self.assertAlmostEqual(two["gap0.001_mean_class_AP50"], 0.05)
        self.assertAlmostEqual(two["gap0.001_max_class_AP50"], 0.1)  # mean key does not feed back into max
        self.assertAlmostEqual(two["gap0.001_min_class_AP50"], 0.0)  # min key does not feed back either
        self.assertAlmostEqual(m["gap0.001_min_class_AP50"], 0.115)
        self.assertEqual(m["gate0.001_min_class_AP50"], 0.785)  # test_/gap_ keys do not leak into min

    def test_test_class_lines_stop_at_other_line(self):
        m = parse_log("mAP50 0.874 mAP50-95 0.516 P 0.83 R 0.818\nperson AP50 0.9 實例數 137\n"
                      "Ultralytics 8.4.183\nbike AP50 0.1 實例數 3\n")
        self.assertEqual(m["test_person_AP50"], 0.9)
        self.assertNotIn("test_bike_AP50", m)

    def test_gap_needs_both(self):
        self.assertNotIn("gap0.001_mAP50", parse_log("mAP50 0.874 mAP50-95 0.516 P 0.83 R 0.818\n"))
        self.assertNotIn("gap0.001_mAP50",
                         parse_log("gate_test conf=0.001: mAP50 0.805 mAP50-95 0.366 P 0.847 R 0.743\n"))

    def test_group_and_markdown(self):
        runs = {"run27": {"gate0.001_mAP50": 0.8}, "run27s1": {"gate0.001_mAP50": 0.7},
                "run26": {"gate0.001_mAP50": 0.4}}
        s = summarize(runs, ["gate0.001_mAP50"])
        self.assertAlmostEqual(s["run27"]["gate0.001_mAP50"][0], 0.75)
        self.assertEqual(s["run27"]["gate0.001_mAP50"][2], 2)
        md = to_markdown(s, ["gate0.001_mAP50"])
        self.assertIn("| run26 | 1 | 0.400 |", md)
        self.assertIn("| run27 | 2 | 0.750 ± 0.071 |", md)


class BaselineTest(unittest.TestCase):
    def setUp(self):
        runs = {"run26": {"a": 0.40, "b": 0.88}, "run26s1": {"a": 0.50, "b": 0.89},
                "run27": {"a": 0.80, "b": 0.885}, "run27s1": {"a": 0.79, "b": 0.88},
                "run28": {"a": 0.42}}
        self.s = summarize(runs, ["a", "b"])

    def test_verdicts(self):
        c = compare_to_baseline(self.s, "run26", ["a", "b"])
        self.assertNotIn("run26", c)
        self.assertAlmostEqual(c["run27"]["a"][0], 0.345)
        self.assertEqual(c["run27"]["a"][1], "above noise")
        self.assertEqual(c["run27"]["b"][1], "within noise")
        self.assertEqual(c["run28"]["a"][1], "within noise")
        self.assertNotIn("b", c["run28"])

    def test_no_baseline_std_and_missing(self):
        s = summarize({"run26": {"a": 0.4}, "run27": {"a": 0.8}}, ["a"])
        self.assertEqual(compare_to_baseline(s, "run26", ["a"])["run27"]["a"][1], "no baseline std")
        with self.assertRaises(KeyError):
            compare_to_baseline(s, "run99", ["a"])

    def test_markdown_and_args(self):
        c = compare_to_baseline(self.s, "run26", ["a"])
        self.assertIn("| run27 | +0.345 (above noise) |", comparison_markdown(c, "run26", ["a"]))
        self.assertEqual(parse_args(["logs", "--baseline", "run26", "--md"]),
                         (True, "run26", None, None, ["logs"]))
        self.assertEqual(parse_args(["--csv", "o.csv", "logs"]), (False, None, "o.csv", None, ["logs"]))


class KeysTest(unittest.TestCase):
    def test_parse_keys(self):
        self.assertEqual(parse_args(["--keys", "gate0.25_P, gate0.25_R,", "logs"])[3:],
                         (["gate0.25_P", "gate0.25_R"], ["logs"]))
        for argv in (["--keys"], ["--keys", " , "]):
            with self.assertRaises(SystemExit):
                parse_args(argv)

    def test_check_keys(self):
        runs = {"run27": parse_log(LOG)}
        check_keys(runs, ["gate0.001_dynamic_obstacle_AP50", "gate0.25_F1"])
        with self.assertRaises(KeyError) as cm:
            check_keys(runs, ["gate0.25_F1", "gate0.25_person_AP50"])
        self.assertTrue(cm.exception.args[0].startswith("unknown metric(s) ['gate0.25_person_AP50'];"))


class CsvTest(unittest.TestCase):
    def test_write_csv(self):
        runs = {"run27s1": parse_log(LOG), "run26": {"test_mAP50": 0.88}}
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "out.csv")
            cols = write_csv(runs, path)
            with open(path, encoding="utf-8") as fh:
                rows = list(csv.DictReader(fh))
        self.assertIn("gate0.001_dynamic_obstacle_AP50", cols)
        self.assertEqual([r["run_id"] for r in rows], ["run26", "run27s1"])
        self.assertEqual(rows[1]["group"], "run27")
        self.assertEqual(rows[1]["gate0.001_dynamic_obstacle_AP50"], "0.825")
        self.assertEqual(rows[0]["gate0.001_mAP50"], "")


if __name__ == "__main__":
    unittest.main()
