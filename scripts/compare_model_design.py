"""Cost of model design options before training them: params, GFLOPs, grid points, weight transfer, latency.

Usage: python3 compare_model_design.py yolov8n.yaml:320 yolov8n.yaml:416 yolov8n-p2.yaml:320
       [--weights yolov8n.pt] [--nc 2] [--repeat 50] [--threads 1]

Each design is <model yaml>:<imgsz>. The first one is the baseline for the "x" (ratio) columns.
"transfer" is the share of model tensors that can be copied from --weights (same name and shape).
Latency is the median forward pass on this machine's CPU without NMS. It only ranks the designs; it is not
the Jetson Nano speed. Nothing is trained and no dataset is read.
Needs ultralytics; ratio() and grid_points() are pure Python.
"""
import argparse, statistics, time

COLUMNS = ("design", "imgsz", "params(M)", "GFLOPs", "GFLOPs x", "points", "points x", "transfer", "cpu ms", "ms x")


def parse_design(text):
    """'yolov8n-p2.yaml:320' -> ('yolov8n-p2.yaml', 320)."""
    cfg, sep, size = text.rpartition(":")
    if not sep or not cfg or not size.isdigit():
        raise ValueError(f"design must look like yolov8n.yaml:320, got {text!r}")
    return cfg, int(size)


def grid_points(imgsz, strides):
    """Number of prediction locations for a square input (what NMS has to filter)."""
    return sum((imgsz // int(s)) ** 2 for s in strides)


def ratio(value, base):
    return f"{value / base:.2f}" if base else "-"


def table(rows):
    """rows: [(cfg, imgsz, params, gflops, points, transfer or None, ms)] -> markdown, first row is baseline."""
    lines = ["| " + " | ".join(COLUMNS) + " |", "|" + "---|" * len(COLUMNS)]
    base = rows[0]
    for cfg, imgsz, params, gflops, points, transfer, ms in rows:
        cells = (cfg.removesuffix(".yaml"), str(imgsz), f"{params / 1e6:.2f}", f"{gflops:.2f}",
                 ratio(gflops, base[3]), str(points), ratio(points, base[4]),
                 "-" if transfer is None else f"{transfer:.0%}", f"{ms:.1f}", ratio(ms, base[6]))
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines)


def measure(cfg, imgsz, nc, pretrained, repeat):
    import torch
    from ultralytics.nn.tasks import DetectionModel
    from ultralytics.utils.torch_utils import get_flops, intersect_dicts

    torch.manual_seed(0)
    model = DetectionModel(cfg, nc=nc, verbose=False)
    state = model.state_dict()
    transfer = None if pretrained is None else len(intersect_dicts(pretrained, state)) / len(state)
    params = sum(p.numel() for p in model.parameters())
    points = grid_points(imgsz, model.stride.tolist())
    model.eval()
    gflops = get_flops(model, imgsz)
    if not gflops:
        raise RuntimeError("GFLOPs could not be computed (is thop installed?)")
    model.fuse(verbose=False)
    x, times = torch.zeros(1, 3, imgsz, imgsz), []
    with torch.inference_mode():
        for _ in range(5):
            model(x)
        for _ in range(repeat):
            t = time.perf_counter()
            model(x)
            times.append((time.perf_counter() - t) * 1000)
    return cfg, imgsz, params, gflops, points, transfer, statistics.median(times)


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("designs", nargs="+", help="<model yaml>:<imgsz>, first is the baseline")
    ap.add_argument("--weights", help="pretrained .pt used only for the transfer column")
    ap.add_argument("--nc", type=int, default=2)
    ap.add_argument("--repeat", type=int, default=50)
    ap.add_argument("--threads", type=int, default=1)
    args = ap.parse_args()
    try:
        designs = [parse_design(d) for d in args.designs]
    except ValueError as e:
        ap.error(str(e))
    if args.repeat < 1:
        ap.error("--repeat must be at least 1")

    import torch

    torch.set_num_threads(args.threads)
    pretrained = None
    if args.weights:
        from ultralytics import YOLO

        pretrained = YOLO(args.weights).model.float().state_dict()
    print(table([measure(cfg, size, args.nc, pretrained, args.repeat) for cfg, size in designs]))


if __name__ == "__main__":
    main()
