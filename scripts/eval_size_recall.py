"""Recall by object size (and precision) for trained weights on a YOLO-format split.

Usage: python3 eval_size_recall.py <split_dir> <weights.pt>... [--imgsz 320,416] [--conf 0.25] [--device cpu]

<split_dir> holds images/ and labels/ (e.g. .../gate_test). Size is the ground-truth box height in network
input pixels at --base (default 320): h_norm * image_h * base / max(image_w, image_h). The buckets therefore
stay the same objects when --imgsz changes, so rows for different --imgsz are directly comparable.
A ground truth is found when a same-class prediction matches it with IoU >= 0.5 (greedy, highest conf first).
Precision is printed next to recall because a larger --imgsz can raise recall by adding false positives.
Diagnosis only: when <split_dir> is gate_test, do not use the numbers to pick conf, epochs, seeds or imgsz.
Needs ultralytics for inference; the matching functions below are pure Python.
"""
import argparse, glob, os
from collections import Counter

EDGES = (16, 32)  # bucket limits in base-input pixels


def bucket(height_px, edges=EDGES):
    lo = 0
    for e in edges:
        if height_px < e:
            return f"{lo}-{e}"
        lo = e
    return f">={lo}"


def bucket_names(edges=EDGES):
    return [bucket(e - 1, edges) for e in edges] + [bucket(edges[-1], edges)]


def iou(a, b):
    """IoU of two (x1, y1, x2, y2) boxes."""
    w = min(a[2], b[2]) - max(a[0], b[0])
    h = min(a[3], b[3]) - max(a[1], b[1])
    if w <= 0 or h <= 0:
        return 0.0
    inter = w * h
    return inter / ((a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter)


def match(gts, preds, thr=0.5):
    """gts: [(cls, box)], preds: [(cls, conf, box)]. Return (set of matched gt indexes, false positives)."""
    found, fp = set(), 0
    for cls, _, box in sorted(preds, key=lambda p: -p[1]):
        best, best_iou = None, thr
        for i, (g_cls, g_box) in enumerate(gts):
            if i not in found and g_cls == cls and (v := iou(box, g_box)) >= best_iou:
                best, best_iou = i, v
        if best is None:
            fp += 1
        else:
            found.add(best)
    return found, fp


def parse_labels(text, width, height):
    """YOLO label text -> [(cls, (x1, y1, x2, y2) in image pixels)]. Polygon rows use their bounding box."""
    out = []
    for line in text.splitlines():
        v = line.split()
        if len(v) < 5:
            continue
        cls, c = int(v[0]), [float(x) for x in v[1:]]
        if len(c) == 4:
            x, y, w, h = c
            x1, y1, x2, y2 = x - w / 2, y - h / 2, x + w / 2, y + h / 2
        else:
            x1, y1, x2, y2 = min(c[0::2]), min(c[1::2]), max(c[0::2]), max(c[1::2])
        out.append((cls, (x1 * width, y1 * height, x2 * width, y2 * height)))
    return out


def tally(images, base=320):
    """images: [(width, height, gts, preds)]. Return (total, hit, tp, fp); total/hit keyed by (cls, bucket)."""
    total, hit, tp, fp = Counter(), Counter(), 0, 0
    for width, height, gts, preds in images:
        found, wrong = match(gts, preds)
        tp, fp = tp + len(found), fp + wrong
        for i, (cls, box) in enumerate(gts):
            key = (cls, bucket((box[3] - box[1]) * base / max(width, height)))
            total[key] += 1
            hit[key] += i in found
    return total, hit, tp, fp


def predict(model, paths, imgsz, conf, device):
    """Yield (width, height, gts, preds) per image."""
    for path in paths:
        r = model.predict(path, imgsz=imgsz, conf=conf, device=device, verbose=False)[0]
        height, width = r.orig_shape
        label = os.path.join(os.path.dirname(os.path.dirname(path)), "labels",
                             os.path.splitext(os.path.basename(path))[0] + ".txt")
        text = ""
        if os.path.exists(label):
            with open(label, encoding="utf-8") as fh:
                text = fh.read()
        preds = [(int(c), float(s), tuple(b)) for c, s, b in
                 zip(r.boxes.cls.tolist(), r.boxes.conf.tolist(), r.boxes.xyxy.tolist())]
        yield width, height, parse_labels(text, width, height), preds


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("split_dir")
    ap.add_argument("weights", nargs="+")
    ap.add_argument("--imgsz", default="320", help="comma-separated inference sizes")
    ap.add_argument("--conf", type=float, default=0.25)
    ap.add_argument("--base", type=int, default=320, help="input size used to define the size buckets")
    ap.add_argument("--device", default="cpu")
    args = ap.parse_args()
    paths = sorted(glob.glob(os.path.join(args.split_dir, "images", "*")))
    if not paths:
        ap.error(f"no images under {args.split_dir}/images")
    from ultralytics import YOLO

    print("run", "imgsz", "class", "bucket", "found", "total", "recall", sep="\t")
    for w in args.weights:
        model = YOLO(w)
        run = os.path.basename(os.path.dirname(os.path.dirname(os.path.abspath(w))))
        for imgsz in (int(s) for s in args.imgsz.split(",")):
            total, hit, tp, fp = tally(predict(model, paths, imgsz, args.conf, args.device), args.base)
            for cls in sorted({c for c, _ in total}):
                for b in bucket_names():
                    if n := total[cls, b]:
                        print(run, imgsz, model.names[cls], b, hit[cls, b], n, f"{hit[cls, b] / n:.3f}", sep="\t")
            gt = sum(total.values())
            print(run, imgsz, "all", "all", tp, gt, f"{tp / gt:.3f}" if gt else "-",
                  f"precision={tp / (tp + fp):.3f}" if tp + fp else "precision=-", sep="\t", flush=True)


if __name__ == "__main__":
    main()
