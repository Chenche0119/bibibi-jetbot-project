"""Summarize gate_test results from local run logs (run26 / run27 style).

Usage: python3 summarize_gate_test.py [logs_dir] [--md] [--baseline runNN] [--csv out.csv] [--keys k1,k2]

The v4 run scripts print the held-out gate_test evaluation only to stdout, so results.csv
does not hold it. This script reads <logs_dir>/run*.log and pulls, per run:
  - test mAP50 (original v3 test split, line starting with "mAP50 ")
  - gate_test mAP50 / P / R at conf=0.001 and conf=0.25, plus person AP50 at conf=0.001
Runs are grouped by name with the seed suffix (sN) removed and reported as mean / std.
With --baseline runNN, every other group also gets, per metric, the delta against that group and a
verdict ('above noise' only when |delta| > 2 x baseline std, the same rule as summarize_colab_runs).
Each run also gets a derived gap0.001_mAP50 = test mAP50 - gate_test mAP50 (conf=0.001): how much
accuracy is lost when moving from the original test split to the new gate scene (smaller is better),
and gate{conf}_F1 = 2PR/(P+R) at each conf (gate0.25_F1 is the deployment-threshold balance of P and R),
and gate{conf}_min_class_AP50 = the lowest per-class AP50 at that conf (the weakest class; mAP50 can hide one
class collapsing while another holds up). It is not in the default KEYS; pick it with --keys.
The per-class lines printed under the test mAP50 line are parsed as test_{class}_AP50, and each class present on
both splits gets gap0.001_{class}_AP50 = test_{class}_AP50 - gate0.001_{class}_AP50: which class loses the most
when moving to the gate scene (smaller is better; pick with --keys, --csv includes them).
gap0.001_max_class_AP50 = the largest of those per-class gaps (the class that loses most; pick with --keys).
gap0.001_mean_class_AP50 = their unweighted mean (the average per-class loss; pick with --keys).
gap0.001_min_class_AP50 = the smallest of those gaps (the most robust class; negative means it gains; pick with --keys).
With --csv out.csv, every parsed metric of every run (including per-class AP50 for both conf values,
not only the columns shown in the table) is written as one row per run, for later comparison.
With --keys k1,k2,... the table, per-run lines and baseline comparison use those metrics instead of the
default KEYS (e.g. --keys gate0.25_P,gate0.25_R,gate0.25_dynamic_obstacle_AP50); a key not found in any
parsed log is an error that lists the available keys.
gate_test is evaluation-only: it must not be used to pick epochs, conf thresholds or seeds.
"""
import csv, glob, os, re, statistics as st, sys
from collections import defaultdict

TEST_RE = re.compile(r"^mAP50 ([\d.]+) mAP50-95 ([\d.]+) P ([\d.]+) R ([\d.]+)")
GATE_RE = re.compile(r"^gate_test conf=([\d.]+): mAP50 ([\d.]+) mAP50-95 ([\d.]+) P ([\d.]+) R ([\d.]+)")
CLASS_RE = re.compile(r"^\s+(\S+) AP50 ([\d.]+) P ([\d.]+) R ([\d.]+)")
TEST_CLASS_RE = re.compile(r"^(\S+) AP50 ([\d.]+) ")


def parse_log(text):
    """Return a dict of metrics parsed from one run log (progress bars use \\r, so split on both)."""
    out, conf, in_test = {}, None, False
    for line in re.split(r"[\r\n]+", text):
        if m := TEST_RE.match(line):
            out["test_mAP50"] = float(m.group(1))
            conf, in_test = None, True
            continue
        if in_test and (m := TEST_CLASS_RE.match(line)):
            out[f"test_{m.group(1)}_AP50"] = float(m.group(2))
            continue
        in_test = False  # test per-class lines only directly follow the test mAP50 line
        if m := GATE_RE.match(line):
            conf = m.group(1)
            out[f"gate{conf}_mAP50"] = float(m.group(2))
            out[f"gate{conf}_P"] = float(m.group(4))
            out[f"gate{conf}_R"] = float(m.group(5))
        elif conf and (m := CLASS_RE.match(line)):
            out[f"gate{conf}_{m.group(1)}_AP50"] = float(m.group(2))
        elif line.strip() and not line.startswith(" "):
            conf = None  # per-class lines only follow their gate_test header
    return add_derived(out)


def add_derived(metrics):
    """Add gap0.001_mAP50 (test - gate_test at conf=0.001), gate{conf}_F1 (from P and R) and
    gate{conf}_min_class_AP50 (lowest per-class AP50) and gap0.001_{class}_AP50 (test - gate_test per
    class at conf=0.001) when their inputs are present."""
    if "test_mAP50" in metrics and "gate0.001_mAP50" in metrics:
        metrics["gap0.001_mAP50"] = round(metrics["test_mAP50"] - metrics["gate0.001_mAP50"], 6)
    for k in [k for k in metrics if k.startswith("test_") and k.endswith("_AP50")]:
        cls = k[len("test_"):-len("_AP50")]
        gate = metrics.get(f"gate0.001_{cls}_AP50")
        if gate is not None:
            metrics[f"gap0.001_{cls}_AP50"] = round(metrics[k] - gate, 6)
    gaps = [v for k, v in metrics.items() if k.startswith("gap0.001_") and k.endswith("_AP50")
            and k not in ("gap0.001_max_class_AP50", "gap0.001_mean_class_AP50",
                                                  "gap0.001_min_class_AP50")]
    if gaps:
        metrics["gap0.001_max_class_AP50"] = max(gaps)  # the class that loses most in the gate scene
        metrics["gap0.001_mean_class_AP50"] = round(sum(gaps) / len(gaps), 6)  # average loss over classes
        metrics["gap0.001_min_class_AP50"] = min(gaps)  # the most robust class (negative = gains on gate)
    for conf in ("0.001", "0.25"):
        p, r = metrics.get(f"gate{conf}_P"), metrics.get(f"gate{conf}_R")
        if p is not None and r is not None and p + r > 0:
            metrics[f"gate{conf}_F1"] = round(2 * p * r / (p + r), 6)
        prefix = f"gate{conf}_"
        per_class = [v for k, v in metrics.items() if k.startswith(prefix) and k.endswith("_AP50")
                     and k != f"{prefix}min_class_AP50"]
        if per_class:
            metrics[f"{prefix}min_class_AP50"] = min(per_class)
    return metrics


def group_name(run_id):
    m = re.match(r"run(\d+)(?:s\d+)?$", run_id)
    return f"run{m.group(1)}" if m else run_id


def summarize(runs, keys):
    """runs: {run_id: metrics}. Return {group: {key: (mean, std or None, n)}}."""
    groups = defaultdict(lambda: defaultdict(list))
    for run_id, metrics in runs.items():
        for k in keys:
            if k in metrics:
                groups[group_name(run_id)][k].append(metrics[k])
    return {g: {k: (st.mean(v), st.stdev(v) if len(v) > 1 else None, len(v)) for k, v in d.items()}
            for g, d in groups.items()}


KEYS = ["test_mAP50", "gate0.001_mAP50", "gap0.001_mAP50", "gate0.001_person_AP50", "gate0.25_mAP50",
        "gate0.25_R", "gate0.25_F1"]


def to_markdown(summary, keys=KEYS):
    lines = ["| group | n | " + " | ".join(keys) + " |", "|---|---|" + "---|" * len(keys)]
    for g, d in sorted(summary.items()):
        n = max(v[2] for v in d.values()) if d else 0
        cells = []
        for k in keys:
            if k not in d:
                cells.append("-")
            else:
                mean, std, _ = d[k]
                cells.append(f"{mean:.3f}" + (f" ± {std:.3f}" if std is not None else ""))
        lines.append(f"| {g} | {n} | " + " | ".join(cells) + " |")
    return "\n".join(lines)


def compare_to_baseline(summary, baseline, keys=KEYS):
    """Return {group: {key: (delta, verdict)}} for every group other than baseline."""
    base = summary.get(baseline)
    if base is None:
        raise KeyError(f"baseline group {baseline!r} not found; groups: {sorted(summary)}")
    out = {}
    for g, d in summary.items():
        if g == baseline:
            continue
        row = {}
        for k in keys:
            if k not in d or k not in base:
                continue
            delta = d[k][0] - base[k][0]
            b_std = base[k][1]
            if b_std is None:
                verdict = "no baseline std"
            else:
                verdict = "above noise" if abs(delta) > 2 * b_std else "within noise"
            row[k] = (delta, verdict)
        out[g] = row
    return out


def comparison_markdown(comparison, baseline, keys=KEYS):
    lines = [f"| group vs {baseline} | " + " | ".join(keys) + " |", "|---|" + "---|" * len(keys)]
    for g, row in sorted(comparison.items()):
        cells = [f"{row[k][0]:+.3f} ({row[k][1]})" if k in row else "-" for k in keys]
        lines.append(f"| {g} | " + " | ".join(cells) + " |")
    return "\n".join(lines)


def write_csv(runs, path):
    """Write one row per run: run_id, group, then every metric seen in any run (sorted, '' if absent)."""
    cols = sorted({k for m in runs.values() for k in m})
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["run_id", "group"] + cols)
        for run_id in sorted(runs):
            m = runs[run_id]
            w.writerow([run_id, group_name(run_id)] + [m.get(k, "") for k in cols])
    return cols


def parse_args(argv):
    """Return (md, baseline, csv_path, keys or None, positional)."""
    md, baseline, csv_path, keys, rest = False, None, None, None, []
    it = iter(argv)
    for a in it:
        if a == "--md":
            md = True
        elif a == "--baseline":
            baseline = next(it, None)
            if baseline is None:
                sys.exit("--baseline needs a group name, e.g. --baseline run26")
        elif a == "--csv":
            csv_path = next(it, None)
            if csv_path is None:
                sys.exit("--csv needs an output path, e.g. --csv gate_test_runs.csv")
        elif a == "--keys":
            raw = next(it, None)
            keys = [k.strip() for k in (raw or "").split(",") if k.strip()]
            if not keys:
                sys.exit("--keys needs a comma-separated list, e.g. --keys gate0.25_P,gate0.25_R")
        else:
            rest.append(a)
    return md, baseline, csv_path, keys, rest


def check_keys(runs, keys):
    """Raise KeyError naming the unknown keys and the available ones if any key is in no parsed run."""
    available = sorted({k for m in runs.values() for k in m})
    unknown = [k for k in keys if k not in available]
    if unknown:
        raise KeyError(f"unknown metric(s) {unknown}; available: {available}")


def main():
    md, baseline, csv_path, keys, args = parse_args(sys.argv[1:])
    root = args[0] if args else os.path.expanduser("~/yolo_tmp/v4/logs")
    runs = {}
    for path in sorted(glob.glob(os.path.join(root, "run*.log"))):
        with open(path, encoding="utf-8", errors="replace") as fh:
            metrics = parse_log(fh.read())
        if metrics:
            runs[os.path.splitext(os.path.basename(path))[0]] = metrics
    if keys is None:
        keys = KEYS
    elif runs:
        try:
            check_keys(runs, keys)
        except KeyError as e:
            sys.exit(e.args[0])
    for run_id, m in runs.items():
        print(run_id, *(f"{k}={m[k]:.3f}" for k in keys if k in m), sep="\t")
    summary = summarize(runs, keys)
    if md:
        print(to_markdown(summary, keys))
    if baseline:
        comparison = compare_to_baseline(summary, baseline, keys)
        if md:
            print()
            print(comparison_markdown(comparison, baseline, keys))
        else:
            for g, row in sorted(comparison.items()):
                print(f"{g} vs {baseline}", *(f"{k}={d:+.3f} {v}" for k, (d, v) in row.items()), sep="\t")
    if csv_path:
        cols = write_csv(runs, csv_path)
        print(f"wrote {len(runs)} rows x {len(cols)} metrics to {csv_path}")
    print(f"{len(runs)} run logs parsed from {root}")


if __name__ == "__main__":
    main()
