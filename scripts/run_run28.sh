#!/bin/bash
# run28（run27 配方只改 imgsz=416，seed 0/1/2）：開訓前檢查與依序訓練。
# 用法：
#   bash scripts/run_run28.sh --check   只檢查，不訓練、不寫入任何檔案
#   bash scripts/run_run28.sh           檢查通過後依序訓練三個 seed
# 可用環境變數：WORKDIR（預設 ~/yolo_tmp/v4，需已有 work/v3_noparked 與 work/gate_split）、PYTHON。
# 已完成的 run（log 內有 gate_test conf=0.25 行）會略過；中斷的 run 由訓練腳本從 last.pt 續跑。
set -u
REPO="$(cd "$(dirname "$0")/.." && pwd)"
WORKDIR="${WORKDIR:-$HOME/yolo_tmp/v4}"
PYTHON="${PYTHON:-python3}"
CHECK_ONLY=0
case "${1:-}" in
  "") ;;
  --check) CHECK_ONLY=1 ;;
  *) echo "未知參數：$1（只接受 --check）"; exit 2 ;;
esac

fail=0
ok()  { echo "[OK]   $1"; }
bad() { echo "[FAIL] $1"; fail=1; }

SCRIPTS=()
for suf in "" s1 s2; do
  f=$(ls "$REPO"/colab_runs/local/YOLOv8n_run28"$suf"_v4gate_*.py 2>/dev/null | head -1)
  if [ -n "$f" ]; then SCRIPTS+=("$f"); else bad "找不到 run28$suf 訓練腳本"; fi
done

for p in work/v3_noparked/data.yaml work/gate_split/split_manifest.csv \
         work/gate_split/train/images work/gate_split/test/images yolov8n.pt; do
  if [ -e "$WORKDIR/$p" ]; then ok "$p"; else bad "缺少 $WORKDIR/$p"; fi
done

# 版本需與 run27 相同（ultralytics 8.4.183、torch 2.15.0），否則 imgsz 不是唯一變因
if "$PYTHON" -c 'import sys, torch, ultralytics, cv2
print("       ultralytics", ultralytics.__version__, "torch", torch.__version__)
sys.exit(not (ultralytics.__version__ == "8.4.183" and torch.__version__.split("+")[0] == "2.15.0"
              and (torch.backends.mps.is_available() or torch.cuda.is_available())))'; then
  ok "Python 環境與 run27 相同，且有 GPU"
else
  bad "Python 環境不符（$PYTHON）"
fi

if command -v pmset >/dev/null 2>&1; then
  if pmset -g batt | grep -q "AC Power"; then ok "使用電源供應器"; else bad "目前用電池，請接電源（三個 seed 需數小時）"; fi
fi

free_gb=$(df -Pk "$HOME" | awk 'NR==2 {print int($4/1048576)}')
if [ "$free_gb" -ge 10 ]; then ok "可用磁碟 ${free_gb} GB"; else bad "可用磁碟僅 ${free_gb} GB（需 10 GB）"; fi

if [ "$fail" -ne 0 ]; then echo "檢查未通過，未啟動訓練。"; exit 1; fi
if [ "$CHECK_ONLY" -eq 1 ]; then echo "檢查通過（--check：未訓練）。"; exit 0; fi

mkdir -p "$WORKDIR/logs"
cd "$WORKDIR" || exit 1
for src in "${SCRIPTS[@]}"; do
  name=$(basename "$src" .py)
  run=${name#YOLOv8n_}; run=${run%%_*}   # run28 / run28s1 / run28s2
  log="logs/$run.log"
  if grep -q "^gate_test conf=0.25:" "$log" 2>/dev/null; then echo "略過 $run（已完成）"; continue; fi
  cp "$src" "$WORKDIR/" || exit 1
  echo "[$(date +%T)] start $run" | tee -a logs/summary.log
  if command -v caffeinate >/dev/null 2>&1; then
    caffeinate -is "$PYTHON" -u "$name.py" >>"$log" 2>&1
  else
    "$PYTHON" -u "$name.py" >>"$log" 2>&1
  fi
  status=$?
  echo "[$(date +%T)] end $run exit=$status" | tee -a logs/summary.log
  if [ "$status" -ne 0 ]; then echo "$run 失敗，停止。詳見 $WORKDIR/$log"; exit "$status"; fi
done
echo "完成。彙整：python3 $REPO/scripts/summarize_gate_test.py $WORKDIR/logs --baseline run27"
