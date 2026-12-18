# YOLO 模型建置流程｜討論問答紀錄

整理日期：2026/10/14｜對應文件：`YOLO模型建置流程_草案.md`、`preprocessing/`、`scripts/`

用途：記錄本輪對話中所有提問（使用者與 Claude）與當時的回答／決議，之後更換實驗設計重跑流程時，可逐項檢查哪些決定仍成立。

「狀態」欄：✅ 已決定｜🟡 暫定（傾向）｜⏳ 待討論｜❌ 已排除。
「設計相依」欄：標示若實驗設計改變，這項需重新檢視（是）或通常不受影響（否）。

---

## A. 模型選型

| # | 提問者 | 問題 | 回答／決議 | 狀態 | 設計相依 |
|---|---|---|---|---|---|
| A1 | 使用者 | 依專題內容選用合適的 YOLO 模型，並解釋選用標準 | 主選 YOLOv8n；備援 YOLOv4-tiny（tensorrt_demos）／YOLOv5n；不建議 YOLO11／12／26（JetPack 4.6 與 TensorRT <8.4 相容性風險）。標準：硬體算力、工具鏈相容、幀預算、任務型態、驗收指標（≥15 FPS、≥90%）、部署風險與時程 | ✅ | 是（若改硬體或 JetPack） |
| A2 | Claude | 訓練在哪裡跑？是否確認 YOLOv8n？ | Google Colab（GPU）＋ YOLOv8n，再到 Nano 轉 TensorRT | ✅ | 是 |

## B. 手寫討論紀錄單與實驗設計

| # | 提問者 | 問題 | 回答／決議 | 狀態 | 設計相依 |
|---|---|---|---|---|---|
| B1 | 使用者 | 辨識手寫稿並設計流程，資料前處理用 Roboflow | 已辨識（augmentation：500 × sides × angle，重心、45° 內；raw vs. augmentation；sampling rate、dropout rate → overfitting；HSV index、environment criteria） | ✅ | — |
| B2 | Claude | 「500 × sides × angle」代表什麼？ | 500 張原圖 × 拍攝面向 × 旋轉角度 | ✅ | 是 |
| B3 | Claude | YOLO 要偵測的類別？ | 障礙物／危險物件、人（被照護者） | ✅（後續細分見 D） | 是 |
| B4 | Claude | 訓練影像來源？ | 主要用 JetBot 鏡頭實拍 | ✅ | 否 |
| B5 | Claude | HSV index 的用途？ | 量化資料集光線／色彩分布，檢查訓練與實測環境是否重疊 | ✅ | 是 |
| B6 | Claude | 障礙物具體包含哪些？ | 地面低矮物（石頭、台階邊緣、坑洞）、動態物（其他行人、腳踏車、車輛） | ✅ | 是 |
| B7 | Claude | 資料切分方式 | 使用者請 Claude 建議 → 採場景／整段路線切分（見 E） | ✅ | 是 |
| B8 | Claude | Roboflow 方案？ | 還不確定（免費版為 Public、價格與增強上限查證結果互相矛盾，需看官方頁面） | ⏳ | 是 |
| B9 | Claude | sampling rate 的意思？ | 從 raw 資料中抽樣的比例（25／50／75／100%）；使用者與老師核對後記錄 | ✅ | 是 |
| B10 | Claude | 其他行人是否一律標 person？ | 否，單獨成一類 bystander | ✅ | 是 |
| B11 | Claude | 孩童／長者影像的隱私處理？ | 組內成員或已同意的人模擬被照護者 | ✅ | 否 |
| B12 | 使用者 | detected-person 有做高飽和度色環布料標註 | 護腕（螢光粉紅＋綠）作為辨識線索；person 不做色相增強、不轉灰階；需補路人穿相近亮色的負樣本 | ✅ | 是 |
| B13 | 使用者 | dropout rate 無法調整是指前處理，還是訓練過程都不行？ | 不是前處理；YOLOv8 偵測模型本身沒有 dropout（`dropout` 參數僅分類任務有效） | ✅ | 是 |
| B14 | Claude | 老師寫 dropout rate 的目的？ | 比較「不同正則化強度對 overfitting 的影響」；實作以 `weight_decay`（0.0001／0.0005／0.005）替代 | ✅ | 是 |

## C. 現有資料集檢視（`task_A_alert_20261013`）

| # | 提問者 | 問題 | 回答／決議 | 狀態 | 設計相依 |
|---|---|---|---|---|---|
| C1 | 使用者 | 資料集已有拍攝影像，請檢視後提出改善 | 700 張（road 561、bg 139）；18 張 0 byte；光線單一（全為上午）；護腕偏小；bg 含公車／汽車／機車／腳踏車／路人；尚無標註與 metadata | ✅ | — |
| C2 | Claude | `alert_bg` 的用途？ | 要標 dynamic_obstacle／bystander | ✅ | 是 |
| C3 | Claude | 損毀的 18 張如何處理？ | 找不到原始檔，永久排除，可用 682 張（road 543、bg 139） | ✅ | 否 |
| C4 | 使用者 | 是否補拍？ | 目前傾向不補拍；代價是泛化只代表同一早晨、同一路線 | 🟡 | 是 |
| C5 | Claude | 模糊候選（11 張）如何處理？ | 全部保留（數值低多為路面紋理少，非真的失焦） | ✅ | 是 |

## D. 標註規則

| # | 提問者 | 問題 | 回答／決議 | 狀態 | 設計相依 |
|---|---|---|---|---|---|
| D1 | Claude | person 的標註框怎麼畫？ | 先「再討論」；使用者說明跟隨模組已移除、改用超音波；後續採「腳到膝蓋線」（含鞋與護腕） | ✅ | 是 |
| D2 | 使用者 | 跟隨模組拿掉、改用超音波，對 person 訓練的影響？ | Claude 回答：框精度要求降低；YOLO 負責身分判斷、超音波負責距離；左右方向視需求而定 | ✅ | 是 |
| D3 | Claude | bystander 的框是否同規則？ | 是，同樣「腳到膝蓋線」 | ✅ | 是 |
| D4 | Claude | 護腕不可見時標什麼？ | 標 bystander | ✅ | 是 |
| D5 | Claude | 「護腕不可見」的判斷標準？ | 以原始 640×480 目視判斷（Claude 提醒與 320×320 輸入不一致的風險，可用 `band_px` 覆核） | ✅ | 是 |
| D6 | Claude | dynamic_obstacle 要標哪些？ | 所有可見車輛與腳踏車都標（評估時建議設最小框尺寸） | ✅ | 是 |
| D7 | Claude | YOLO 的角色是什麼？ | 辨識畫面組成，供通報時影像解讀與警報通知使用 | ✅ | 是 |
| D8 | Claude | ground_hazard（台階邊緣、坑洞）怎麼標？ | 尚未討論 | ⏳ | 是 |

## E. 資料前處理與切分

| # | 提問者 | 問題 | 回答／決議 | 狀態 | 設計相依 |
|---|---|---|---|---|---|
| E1 | 使用者 | 若要對現有 raw data 做前處理，從哪裡開始？ | 先備份 raw、完整性檢查、建立 metadata；再品質篩選、場景分組、切分 test；標註規則定案後再上 Roboflow | ✅ | 否 |
| E2 | Claude | test 集如何切？ | 整段連續路線留作 test，不做增強 | ✅ | 是 |
| E3 | Claude | 資料量少，test 比例取捨？ | 先切小一點（約 10%）；實際 75 張（11%）：road 211–240（短褲）、road 481–510（長褲）、bg 622–636；前後各留 3 張緩衝 | ✅ | 是 |

## F. 使用者要求的說明

| # | 提問者 | 要求 | 結果 |
|---|---|---|---|
| F1 | 使用者 | 針對文件第 4 節「待討論／風險」解釋專有名詞與原因 | 已說明 confusion matrix、metadata、bounding box、Public workspace、precision／recall／mAP50、overfitting／正則化／weight_decay、負樣本等 |

---

## 仍待處理

| 項目 | 說明 |
|---|---|
| ground_hazard 標註方式（D8） | 台階邊緣／坑洞邊界模糊，需決定縮小定義或由避障模型與超音波處理 |
| Roboflow 方案（B8） | 需確認官方頁面的價格、增強倍數與版本數上限、資料是否公開 |
| 「準確率 ≥90%」的定義 | 構想書未指明是 mAP50、precision 還是 accuracy；YOLO 角色改變後，建議以 per-image class presence＋mAP50 定義 |
| 各階段時程與負責人 | 紀錄單的預定完成日尚未填寫 |
| 補拍（C4） | 目前傾向不補拍，需在報告中明寫泛化範圍 |
| 護腕可見度覆核（D5） | 已產出覆核清單 `preprocessing/band_review.csv`（`scripts/review_band_visibility.py`），待人工目視覆核 |
| YOLO 輸出接通報（D7） | 輸出格式（類別、數量、位置）與 LLM／Line@ 接口（顏尚岳） |
| 標註指南 | 已建立文字版 `標註指南_v0.1.md`；實例截圖待補 |
| train／val 切分 | 已完成腳本 `scripts/split_train_val.py`（以 `block_id` 為單位） |
| 增強版本與實驗訓練 | 實驗矩陣 `make_experiment_matrix.py`、訓練 `train_yolo.py`、彙整 `summarize_runs.py`、評估 `eval_presence.py` 腳本已備；待標註完成後實際訓練 |
| P7 Nano 部署 | 已備 `scripts/export_onnx.py`（ONNX 匯出＋trtexec FP16 指令）；opset 與 TensorRT 8.2 相容性待在 Nano 實測 |

## 更換實驗設計重跑時的檢查清單

1. 因子是否改變（資料版本、抽樣比例、正則化、旋轉範圍）？→ 重算實驗組合數量。
2. 類別是否改變？→ 重新檢視標註規則（D1–D6）與 test 集內各類別數量。
3. test 集是否仍適用？→ 現有 test 為同一路線與兩套服裝；若新增資料或補拍，需重新定義區塊。
4. 輸入解析度是否改變（320／416／640）？→ 重新判斷護腕可見度（D5）與最小框尺寸（D6）。
5. HSV 分析用途是否改變？→ 重新確認 B5。
6. 驗收指標是否改變？→ 同步更新評估指標與 Nano 部署目標（≥15 FPS）。

## 本輪產出檔案

- `YOLO模型建置流程_草案.md`：流程、標註規則、風險清單
- `preprocessing/metadata.csv`、`metadata_split.csv`、`integrity_report.md`、`test_set_files.txt`：資料檢查與切分結果
- `scripts/build_metadata.py`、`scripts/split_dataset.py`：可重複執行的處理腳本
- `scripts/split_train_val.py`、`make_experiment_matrix.py`、`train_yolo.py`、`summarize_runs.py`、`eval_presence.py`、`review_band_visibility.py`：P4–P6 腳本
- `preprocessing/metadata_final.csv`、`experiment_matrix.csv`、`band_review.csv`：後續產出
- `標註指南_v0.1.md`：標註規則與判斷流程（文字版）
- `scripts/export_onnx.py`、`scripts/summarize_detections.py`：P7 ONNX 匯出；偵測結果整理成類別／數量／左中右位置（風險 11 的通報接口草案，最小框預設邊長 12 px）
- `scripts/summarize_colab_runs.py`：彙整 `colab_runs/local/results` 實際 Colab 訓練結果（每 run 取 mAP50 最高 epoch，依 seed 計算平均與標準差）

## Colab 實跑彙整（run04–run12，mAP50，best epoch）

| 組別 | seeds | mAP50 平均 | 標準差 |
|---|---|---|---|
| run04 baseline | 3 | 0.7271 | 0.0194 |
| run05 offline45grid | 1 | 0.6764 | - |
| run06 rot15 | 1 | 0.7409 | - |
| run07 rot30 | 1 | 0.7465 | - |
| run08 rot45 | 1 | 0.7487 | - |
| run09 offlineflip | 3 | 0.7415 | 0.0164 |
| run10 offlinesmallangle | 1 | 0.7288 | - |
| run11 offlinelargeangle | 1 | 0.7305 | - |
| run12 offlineflip img416 | 3 | 0.7563 | 0.0362 |

註：單 seed 組別差異（約 0.01–0.02）小於多 seed 標準差（0.016–0.036），尚不足以判定優劣；run12 標準差最大，結論需更多 seed。

補充：`summarize_colab_runs.py` 新增與 baseline 的差值欄位，僅在差值超過 baseline 標準差 2 倍時標為 above noise；目前只有 run05（offline45grid，-0.0506）超出，其餘皆在雜訊範圍內。離線測試為 `scripts/test_summarize_colab_runs.py`（以 `python3` 在 scripts 目錄執行；`-I` 會讓同目錄 import 失敗）。

補充：`summarize_colab_runs.py` 加上 `--md` 旗標，可直接輸出上表的 Markdown 版本（含與 baseline 差值）。

補充（2026-11-20 例行整理）：run19–22（HSV、box 9 / dfl 2、mosaic close 25、不早停對照，各 3 seed）的 notebook 與腳本已在分支上，但 `colab_runs/local/results` 目前只有 run04–run12 的結果，尚無法彙整。待 Colab 結果下載後，直接執行 `python3 scripts/summarize_colab_runs.py --md` 即可將 run19–22 與 run04 baseline 比較（腳本已支援 run19 以後的命名）。過去 24 小時遠端無新提交。

## gate-noon 實驗彙整（run26 對照 vs run27 加入 gate 資料，2026-11-16 本地 MPS 實跑）

兩組皆以 run24（flip＋mosaic＋scale）設定、v3_noparked 資料為底，各 3 seed；唯一差別是 run27 把 gate 影片 1 加入 train（`USE_GATE = True`）。gate 影片 2 為 `gate_test`（184 張，person 36／dynamic_obstacle 144 實例），兩組都只在訓練結束後評估一次，並有檔名與 md5 洩漏檢查。

| 組別 | n | test mAP50 | gate_test mAP50（conf 0.001） | gate_test person AP50 | gate_test mAP50（conf 0.25） | gate_test R（conf 0.25） |
|---|---|---|---|---|---|---|
| run26 對照（無 gate） | 3 | 0.886 ± 0.004 | 0.496 ± 0.068 | 0.366 ± 0.046 | 0.358 ± 0.058 | 0.367 ± 0.059 |
| run27 加 gate | 3 | 0.885 ± 0.010 | 0.799 ± 0.006 | 0.767 ± 0.020 | 0.658 ± 0.046 | 0.678 ± 0.059 |

結論：
- 加入 gate 影片 1 後，gate_test mAP50 由 0.496 升到 0.799（+0.30，遠大於兩組標準差），person AP50 提升最多（0.37 → 0.77），代表新場景的落差主要來自資料而非超參數。
- 原 v3 test mAP50 不變（0.886 vs 0.885），沒有因加入新資料而退步。
- run26 在 gate_test 的 seed 間差異大（0.42–0.55），run27 收斂到 0.79–0.81，加入新場景資料也讓結果更穩定。
- 限制：gate_test 只來自單一支影片，且與 train 的 gate 影片 1 為同一地點；跨地點泛化仍需另一地點的保留資料才能確認。

工具：gate_test 指標只印在 stdout，不在 `results.csv`，因此新增 `scripts/summarize_gate_test.py` 從 `~/yolo_tmp/v4/logs/run*.log` 解析（`python3 scripts/summarize_gate_test.py ~/yolo_tmp/v4/logs --md` 可直接產出上表），離線測試為 `scripts/test_summarize_gate_test.py`。

~~待辦：產生 run26／27 的 `colab_runs/make_v4_runs.py`、`make_gate_split.py`、`make_noparked_dataset.py` 目前只存在本機主資料夾（未入版控），建議補提交以便重現。~~（2026-11-26 已補提交，見下方）

補充（2026-11-25 例行整理）：過去 24 小時遠端無新提交。

補充（2026-11-26 例行整理）：過去 24 小時遠端無新提交。已將 run26／27 的產生腳本補入版控以便重現：

- `colab_runs/make_noparked_dataset.py`：依 `colab_runs/bike_review/bicycle_review.csv`（137 列人工覆核，parked／moving）從 v3_raw 移除停放自行車標註，產生 v3_noparked。
- `colab_runs/make_gate_split.py`：gate-noon 資料依來源影片切成 gate_train（影片 1）／gate_test（影片 2），含檔名、md5 與 dHash 近似重複檢查；需 Roboflow 匯出 zip 與 frames_selected（皆不入版控）。
- `colab_runs/make_v4_runs.py`：以 run24 腳本為底產生 run26（對照）／run27（加 gate）各 3 seed，並一併提交 6 支產生結果。
- 重現性檢查：在乾淨 worktree 以已入版控的 run24 腳本重新執行 `make_v4_runs.py`，產出的 6 支 run26／27 腳本與當初實跑使用的本機版本逐位元組相同。

執行順序：`make_noparked_dataset.py` → `make_gate_split.py <zip> <frames_selected>` → `make_v4_runs.py` → 執行 `colab_runs/local/YOLOv8n_run26*/run27*.py` → `scripts/summarize_gate_test.py --md`。

補充（2026-11-27 例行整理）：過去 24 小時遠端提交集中在 `main`（arduino 感測器程式整理）與 `train/yolov8n-analysis-tools`（run13–18／25–27 分析工具），`yolo-model-design` 無新提交。本輪在 `scripts/summarize_gate_test.py` 加上 `--baseline runNN`：對其他組別逐指標計算與基準組的差值，並沿用 `summarize_colab_runs.py` 的規則（|差值| > 基準組標準差 2 倍才標為 above noise）。以本機 run26／27 log 執行 `python3 scripts/summarize_gate_test.py ~/yolo_tmp/v4/logs --md --baseline run26`：

| group vs run26 | test_mAP50 | gate0.001_mAP50 | gate0.001_person_AP50 | gate0.25_mAP50 | gate0.25_R |
|---|---|---|---|---|---|
| run27 | -0.001 (within noise) | +0.303 (above noise) | +0.401 (above noise) | +0.300 (above noise) | +0.311 (above noise) |

與上方結論一致：gate 資料帶來的提升在 gate_test 各指標都超出雜訊，原 test 則維持不變。之後新增 gate 相關組別（run28 以後）可直接用同一指令與 run26 比較。

補充（2026-11-28 例行整理）：過去 24 小時遠端只有 `yolo-model-design` 的 a9e4011（gate_test 加 `--baseline`），其他分支無新提交。本輪補上 P6「overfitting 判讀」的工具：`scripts/summarize_colab_runs.py` 對每個 run 從 `results.csv` 多算三個指標，寫入 CSV，`--md` 時另輸出一張組別平均表：

- `loss_gap`：最佳 epoch 的 val 總 loss − train 總 loss（box＋cls＋dfl）。
- `val_rise`：最後一個 epoch 的 val 總 loss − 整段訓練的最小值（> 0 代表 val loss 回升）。
- `mAP50_drop`：最佳 mAP50 − 最後一個 epoch 的 mAP50。

以本機 65 個 run 實跑（節錄）：

| group | n | loss_gap | val_rise | mAP50_drop |
|---|---|---|---|---|
| run04 baseline | 3 | +2.672 | +0.239 | +0.0598 |
| run09 offlineflip | 3 | +2.319 | +0.350 | +0.0450 |
| run14 noparked offlineflip | 5 | +2.745 | +0.248 | +0.0458 |
| run23 flip mosaic noclose | 5 | +1.519 | +0.469 | +0.0390 |
| run24 flip mosaic scale | 5 | +1.223 | +0.350 | +0.0245 |
| run25 flip mosaic scale09 | 3 | +0.600 | +0.214 | +0.0245 |

判讀注意：
- 所有組別 `val_rise` 都 > 0，最後 epoch 的 mAP50 都比最佳低 0.02–0.07，表示訓練後段普遍出現 overfitting，以最佳 epoch（best.pt）評估是必要的。
- `loss_gap` 會受訓練時增強強度影響：mosaic／scale 讓 train loss 變高，gap 自然縮小（run23–25 明顯較小），不能直接解讀為「比較不 overfit」；比較時應限於增強設定相同的組別（例如 run13–18 的資料量實驗）。
- run20 改了 box／dfl loss 權重，loss 數值尺度不同，`loss_gap` 不可與其他組比較。
- 在資料量實驗中，stride4（run16、run18）的 `loss_gap` 最大（3.13、3.36），符合資料越少越容易 overfit 的預期。

另：本機 results 目錄中第一個名稱含 baseline 的組別是 run01（單 seed），所以 delta 欄位顯示 "no baseline std"；要與 run04 比較時，需只放 v3 的結果或改用 run04 作基準（可沿用 gate_test 的 `--baseline` 做法，留待下次）。

補充（2026-11-29 例行整理）：過去 24 小時遠端只有 `yolo-model-design` 的 dbdfaa4（overfitting 指標），其他分支無新提交。本輪完成上次留下的項目：`scripts/summarize_colab_runs.py` 新增 `--baseline runNN`，可明確指定基準組（比對組名 `runNN` 或 `runNN_<名稱>`），找不到時列出現有組別並中止；未指定時仍沿用舊規則（第一個名稱含 baseline 的組別）。以本機 81 個 run 實跑 `python3 scripts/summarize_colab_runs.py colab_runs/local/results out.csv --md --baseline run04`（節錄，基準 run04 mAP50 0.7271 ± 0.0194，雜訊門檻 ±0.039）：

| group | n | mAP50 mean | std | delta | verdict |
|---|---|---|---|---|---|
| run09 offlineflip | 3 | 0.7415 | 0.0164 | +0.0145 | within noise |
| run12 offlineflip img416 | 5 | 0.7583 | 0.0257 | +0.0312 | within noise |
| run14 noparked offlineflip | 5 | 0.7483 | 0.0206 | +0.0212 | within noise |
| run16 noparked stride4 | 3 | 0.6305 | 0.0102 | -0.0966 | above noise |
| run19 flip hsv | 3 | 0.7491 | 0.0089 | +0.0220 | within noise |
| run21 flip mosaic close25 | 3 | 0.8627 | 0.0146 | +0.1356 | above noise |
| run23 flip mosaic noclose | 5 | 0.8640 | 0.0140 | +0.1369 | above noise |
| run24 flip mosaic scale | 5 | 0.9123 | 0.0110 | +0.1852 | above noise |
| run25 flip mosaic scale09 | 3 | 0.9094 | 0.0066 | +0.1823 | above noise |

判讀注意：
- 以 run04 為基準後，單純的 flip／hsv／img416／loss 權重調整都落在雜訊內，超出雜訊的提升只來自 mosaic（run21、23）與 mosaic＋scale（run24、25），與先前結論一致。
- 資料量減半或減至 1/4（run15–18）的下降超出雜訊。
- run01–03 使用 v2 資料集，test 集不同，表中的 delta 不具比較意義；單 seed 組（run05–08、10、11）只能當參考。

補充（2026-11-30 例行整理）：過去 24 小時所有遠端分支皆無新提交。本輪在 `scripts/summarize_gate_test.py` 新增 `--csv out.csv`：把每個 run 解析到的全部指標（含兩個 conf 下各類別的 AP50 與 P／R，不只表格顯示的 5 欄）存成一列一 run 的 CSV，方便之後 run28 以後的組別與 run26／27 並列比較，不必重新解析 log。以本機 6 支 log 執行 `python3 scripts/summarize_gate_test.py ~/yolo_tmp/v4/logs --csv gate_test_runs.csv`（6 列 × 11 指標），補看先前表格沒列出的欄位（conf 0.001，mean ± std，n=3）：

| 組別 | person AP50 | dynamic_obstacle AP50 | P | R |
|---|---|---|---|---|
| run26 對照 | 0.366 ± 0.046 | 0.625 ± 0.090 | 0.741 ± 0.145 | 0.421 ± 0.034 |
| run27 加 gate | 0.767 ± 0.020 | 0.830 ± 0.009 | 0.837 ± 0.077 | 0.704 ± 0.078 |

判讀：
- dynamic_obstacle 也明顯提升（+0.21），但幅度小於 person（+0.40），新場景落差主要在人。
- 提升主要來自 recall（0.42 → 0.70），precision 的差異落在 run26 的大標準差內；run26 在新場景主要是「漏抓」而非「誤判」。

補充（2026-12-01 例行整理）：過去 24 小時遠端只有 11/30 的 `--csv` 提交（已在本分支），無其他新提交。本輪在 `scripts/summarize_gate_test.py` 新增衍生指標 `gap0.001_mAP50` = 原 test mAP50 − gate_test mAP50（conf 0.001），直接量化「換到新場景掉多少」，並納入表格與 `--baseline` 比較。以本機 6 支 log 執行 `python3 scripts/summarize_gate_test.py ~/yolo_tmp/v4/logs --md --baseline run26`（mean ± std，n=3）：

| 組別 | test mAP50 | gate mAP50 | gap |
|---|---|---|---|
| run26 對照 | 0.886 ± 0.004 | 0.496 ± 0.068 | 0.390 ± 0.071 |
| run27 加 gate | 0.885 ± 0.010 | 0.799 ± 0.006 | 0.086 ± 0.015 |

判讀：
- 加入 gate 資料後落差從 0.39 降到 0.09（−0.30，超出雜訊），而原 test mAP50 不變（−0.001，雜訊內），代表新資料沒有犧牲原場景。
- run27 仍有約 0.09 的落差，之後新增場景資料的組別可用 gap 是否再縮小作為主要判準；gate_test 仍只作評估，不用來挑 epoch、conf 或 seed。

補充（2026-12-02 例行整理）：過去 24 小時遠端 `yolo-model-design` 無新提交（最新為 12/01 的 gap 指標）。本輪在 `scripts/summarize_gate_test.py` 新增衍生指標 `gate{conf}_F1` = 2PR/(P+R)，並把部署門檻 conf=0.25 的 `gate0.25_F1` 加入表格。以本機 6 支 log 執行 `--md --baseline run26`（mean ± std，n=3）：

| 組別 | gate0.25 R | gate0.25 F1 |
|---|---|---|
| run26 對照 | 0.367 ± 0.059 | 0.517 ± 0.074 |
| run27 加 gate | 0.678 ± 0.059 | 0.759 ± 0.014 |

判讀：
- 在部署門檻 conf=0.25，F1 由 0.52 升到 0.76（+0.24，超出雜訊），且 run27 的 std 明顯較小，結果更穩定。
- F1 只是 P、R 的綜合，不取代 mAP50；gate_test 仍只作評估，不用來挑 epoch、conf 或 seed。

補充（2026-12-03 例行整理）：過去 24 小時遠端只有 12/02 的 `gate{conf}_F1` 提交（已在本分支），無其他新提交。本輪在 `scripts/summarize_gate_test.py` 新增 `--keys k1,k2,...`，讓表格、逐 run 輸出與 `--baseline` 比較改用指定指標（預設仍為原 KEYS，輸出不變）；指定的指標若不在任何 log 中，會列出可用指標並以錯誤結束。以本機 6 支 log 執行 `--md --baseline run26 --keys gate0.25_P,gate0.25_R,gate0.25_F1,gate0.25_person_AP50,gate0.25_dynamic_obstacle_AP50`（mean ± std，n=3）：

| 組別 | gate0.25 P | gate0.25 R | person AP50 | dynamic_obstacle AP50 |
|---|---|---|---|---|
| run26 對照 | 0.877 ± 0.085 | 0.367 ± 0.059 | 0.240 ± 0.020 | 0.475 ± 0.097 |
| run27 加 gate | 0.870 ± 0.075 | 0.678 ± 0.059 | 0.567 ± 0.099 | 0.750 ± 0.011 |

判讀：
- 在部署門檻 conf=0.25，P 幾乎不變（−0.007，雜訊內），R 升 +0.31（超出雜訊），與 conf=0.001 時的結論一致：run26 的問題是漏抓，不是誤判。
- 兩類 AP50 都超出雜訊提升（person +0.33、dynamic_obstacle +0.28），但 run27 的 person AP50 標準差（0.099）仍大，person 在新場景的穩定度是下一步要觀察的重點。
- gate_test 仍只作評估，不用來挑 epoch、conf 或 seed。

補充（2026-12-04 例行整理）：過去 24 小時遠端無新提交（最新為 12/03 的 `--keys`）。本輪在 `scripts/summarize_gate_test.py` 新增衍生指標 `gate{conf}_min_class_AP50`：該 conf 下各類別 AP50 的最小值，用來看「最弱的類別」，避免 mAP50 平均掩蓋單一類別崩掉。不加入預設 KEYS（預設輸出不變），需以 `--keys` 指定，`--csv` 會自動輸出。以本機 6 支 log 執行 `--md --baseline run26 --keys gate0.001_mAP50,gate0.001_min_class_AP50,gate0.001_person_AP50,gate0.001_dynamic_obstacle_AP50`（conf=0.001，mean ± std，n=3）：

| 組別 | mAP50 | 最弱類別 AP50 | person AP50 | dynamic_obstacle AP50 |
|---|---|---|---|---|
| run26 對照 | 0.496 ± 0.068 | 0.366 ± 0.046 | 0.366 ± 0.046 | 0.625 ± 0.090 |
| run27 加 gate | 0.799 ± 0.006 | 0.767 ± 0.020 | 0.767 ± 0.020 | 0.830 ± 0.009 |

判讀：
- 兩組 6 支 run 的最弱類別都是 person，最弱類別 AP50 提升 +0.40（超出雜訊），比 mAP50 的 +0.30 更大：加 gate 資料主要補的是 person。
- run27 兩類差距由 0.26 縮到 0.06，類別間較平衡；但 person 仍是瓶頸，後續設計（例如補 person 樣本或調整類別權重）應優先看這個指標。
- gate_test 仍只作評估，不用來挑 epoch、conf 或 seed。

補充（2026-12-05 例行整理）：過去 24 小時遠端無新提交（最新為 12/04 的 `gate{conf}_min_class_AP50`）。本輪讓 `scripts/summarize_gate_test.py` 解析原 test 切分在 mAP50 行下方印出的各類別 AP50（`test_{class}_AP50`，原本未解析），並衍生 `gap0.001_{class}_AP50` = test 類別 AP50 − gate_test 類別 AP50（conf=0.001），看「換到 gate 場景時哪一類掉最多」（越小越好）。不加入預設 KEYS（預設輸出不變），需以 `--keys` 指定，`--csv` 會自動輸出。以本機 6 支 log 執行 `--md --baseline run26 --keys test_person_AP50,gap0.001_person_AP50,test_dynamic_obstacle_AP50,gap0.001_dynamic_obstacle_AP50,gap0.001_mAP50`（mean ± std，n=3）：

| 組別 | test person | person 落差 | test dynamic_obstacle | dynamic_obstacle 落差 | mAP50 落差 |
|---|---|---|---|---|---|
| run26 對照 | 0.911 ± 0.007 | 0.545 ± 0.039 | 0.860 ± 0.014 | 0.235 ± 0.103 | 0.390 ± 0.071 |
| run27 加 gate | 0.896 ± 0.015 | 0.128 ± 0.029 | 0.874 ± 0.011 | 0.044 ± 0.002 | 0.086 ± 0.015 |

判讀：
- 原 test 切分上兩組的 person 都約 0.90，問題不在模型本身學不會 person，而是 person 換到 gate 場景時掉最多（run26 掉 0.55）。加 gate 資料後 person 落差縮小 0.42（超出雜訊）。
- run27 的 person 落差（0.128）仍約為 dynamic_obstacle（0.044）的 3 倍，且 test person 略降 0.015（以 run26 標準差 0.007 判為超出雜訊，但絕對值小、n=3），後續補 person 樣本時要同時盯住原 test 不退步。
- dynamic_obstacle 落差下降 0.19，但 run26 的標準差大（0.103），判為雜訊內。
- gate_test 仍只作評估，不用來挑 epoch、conf 或 seed。

補充（2026-12-06 例行整理）：過去 24 小時遠端無新提交（最新為 12/05 的各類別 test-vs-gate 落差）。本輪在 `scripts/summarize_gate_test.py` 新增衍生指標 `gap0.001_max_class_AP50` = 各類別 `gap0.001_{class}_AP50` 的最大值（換到 gate 場景時掉最多那一類的落差，越小越好），不加入預設 KEYS，需以 `--keys` 指定，`--csv` 會自動輸出。單元測試通過；未重跑本機 run26/27 log，數值待下次彙整。gate_test 仍只作評估，不用來挑 epoch、conf 或 seed。

補充（2026-12-07 例行整理）：過去 24 小時遠端無新提交（最新為 12/06 的 `gap0.001_max_class_AP50`）。本輪在 `scripts/summarize_gate_test.py` 新增衍生指標 `gap0.001_mean_class_AP50` = 各類別 `gap0.001_{class}_AP50` 的算術平均（換到 gate 場景時平均每類掉多少，越小越好；與 max 搭配可分辨「單一類別崩」或「整體普遍掉」），不加入預設 KEYS，需以 `--keys` 指定，`--csv` 會自動輸出。已避免 mean 與 max 兩個衍生鍵回頭納入彼此計算。單元測試通過；未重跑本機 run26/27 log，數值待下次彙整。gate_test 仍只作評估，不用來挑 epoch、conf 或 seed。

補充（2026-12-08 例行整理）：過去 24 小時遠端只有 12/07 的 `gap0.001_mean_class_AP50` 提交（已在本分支），無其他新提交。本輪不新增指標，補算 12/06、12/07 兩次留下的待彙整數值。以本機 run26／27 的 6 支 log 執行 `python3 scripts/summarize_gate_test.py ~/yolo_tmp/v4/logs --md --baseline run26 --keys gap0.001_person_AP50,gap0.001_dynamic_obstacle_AP50,gap0.001_max_class_AP50,gap0.001_mean_class_AP50`（conf=0.001，mean ± std，n=3）：

| 組別 | person gap | dynamic_obstacle gap | max class gap | mean class gap |
|---|---|---|---|---|
| run26 對照 | 0.545 ± 0.039 | 0.235 ± 0.103 | 0.545 ± 0.039 | 0.390 ± 0.071 |
| run27 加 gate | 0.128 ± 0.029 | 0.044 ± 0.002 | 0.128 ± 0.029 | 0.086 ± 0.015 |
| run27 − run26 | −0.416（超出雜訊） | −0.191（雜訊內） | −0.416（超出雜訊） | −0.303（超出雜訊） |

- 6 支 run 的 max class gap 都等於 person gap：換到 gate 場景時掉最多的一律是 person。
- dynamic_obstacle 的落差雖然平均縮小 0.19，但 run26 三個 seed 差異大（0.157–0.351），依 2 倍標準差規則仍算雜訊內，不宜單獨宣稱改善。
- 限制不變：gate 兩段影片同地點、相隔約 10 分鐘，person 框數少，改善幅度可能高估；gate_test 只作評估，不用來挑 epoch、conf 或 seed。

補充（2026-12-14 例行整理）：過去 24 小時遠端無新提交（最新為 12/11 的 `cce6425`）。本輪不再新增衍生指標，改做依目標大小分組的召回率，用來決定下一步模型設計方向。新增 `scripts/eval_size_recall.py`（配對與分組為純 Python，附 `test_eval_size_recall.py`）。大小定義為標註框在 320 網路輸入上的高度（像素），換推論 imgsz 時分組不變；conf=0.25、IoU≥0.5。以 run26／27 的 6 個 best.pt（皆以 imgsz=320 訓練）對 gate_test 184 張推論（Mac MPS，ultralytics 8.4.183）：

```
python3 scripts/eval_size_recall.py <gate_test> <run26*/best.pt run27*/best.pt> --imgsz 320,416,640 --device mps
```

框數：person 0–16 px 14、16–32 px 12、≥32 px 10；dynamic_obstacle 依序 57、44、43。下表為 recall（mean ± std，n=3）：

| 組別 | 推論 imgsz | person 0–16 | person 16–32 | person ≥32 | dyn 0–16 | dyn 16–32 | dyn ≥32 | 全部 recall | 全部 precision |
|---|---|---|---|---|---|---|---|---|---|
| run26 對照 | 320 | 0.00 ± 0.00 | 0.47 ± 0.10 | 0.47 ± 0.15 | 0.07 ± 0.03 | 0.57 ± 0.18 | 0.88 ± 0.08 | 0.43 ± 0.08 | 0.86 ± 0.09 |
| run26 對照 | 416 | 0.02 ± 0.04 | 0.53 ± 0.13 | 0.57 ± 0.06 | 0.12 ± 0.05 | 0.65 ± 0.15 | 0.87 ± 0.12 | 0.47 ± 0.09 | 0.82 ± 0.03 |
| run26 對照 | 640 | 0.10 ± 0.08 | 0.69 ± 0.05 | 0.67 ± 0.15 | 0.41 ± 0.09 | 0.73 ± 0.19 | 0.86 ± 0.02 | 0.61 ± 0.08 | 0.70 ± 0.04 |
| run27 加 gate | 320 | 0.43 ± 0.29 | 0.81 ± 0.05 | 0.77 ± 0.06 | 0.58 ± 0.03 | 0.85 ± 0.03 | 0.95 ± 0.00 | 0.75 ± 0.02 | 0.85 ± 0.03 |
| run27 加 gate | 416 | 0.48 ± 0.15 | 0.75 ± 0.08 | 0.70 ± 0.10 | 0.60 ± 0.05 | 0.86 ± 0.05 | 0.95 ± 0.00 | 0.76 ± 0.02 | 0.75 ± 0.01 |
| run27 加 gate | 640 | 0.33 ± 0.04 | 0.75 ± 0.08 | 0.70 ± 0.10 | 0.72 ± 0.02 | 0.89 ± 0.06 | 0.88 ± 0.01 | 0.77 ± 0.02 | 0.62 ± 0.03 |

判讀：
- run26 在 320 幾乎抓不到 16 px 以下的目標；加 gate 資料（run27）後同樣在 320 就大幅改善，資料的效果大於單純放大推論尺寸。
- run27 只把推論尺寸放大到 640：全部 recall 僅 +0.02，precision 掉 0.23；小 dyn 上升（0.58→0.72），但大 dyn 與小 person 下降。不建議部署端只改推論 imgsz。
- run27 剩下最弱的是 16 px 以下的 person（0.43 ± 0.29，seed 間 0.14–0.71，僅 14 框，不穩定）。≥32 px 的 person（0.77）也低於 dyn（0.95），所以 person 的問題不只是大小。
- 下一步候選（尚未執行）：(1) 補遠距 person 標註資料；(2) 以 imgsz=416 訓練的 run27 對照組，需同時量 Jetson 上的速度代價；(3) P2 小目標偵測頭，成本最高，放最後。
- 限制：gate 兩段影片同地點、相隔約 10 分鐘，改善可能高估；person 各分組框數少。本表只作診斷，不用 gate_test 挑 imgsz、conf、epoch 或 seed；要定案須用另一段新場景資料驗證。召回數值與訓練 log 的 ultralytics R 算法不同（固定 conf、整體框數計），不可直接混比。

補充（2026-12-15 例行整理）：過去 24 小時遠端只有 12/14 的依目標大小召回率提交 `0784211`（已在本分支）。本輪針對 12/14 列出的兩個候選（imgsz=416 訓練、P2 小目標偵測頭），在訓練前先量模型本身的代價。新增 `scripts/compare_model_design.py`（附 `test_compare_model_design.py`），不訓練、不讀資料集：

```
python3 scripts/compare_model_design.py yolov8n.yaml:320 yolov8n.yaml:416 yolov8n-p2.yaml:320 yolov8n-p2.yaml:416 yolov8n.yaml:640 --weights yolov8n.pt --repeat 100
```

nc=2，ultralytics 8.4.183。cpu 倍數為 Mac 單執行緒前向（不含 NMS）跑兩次的範圍，當時本機負載高（load average 約 18），只能看相對排序，不代表 Jetson 速度。

| 設計 | imgsz | 參數量 (M) | GFLOPs（倍數） | 預測點數（倍數） | 可沿用 yolov8n.pt 的權重張量 | cpu 時間倍數 |
|---|---|---|---|---|---|---|
| yolov8n | 320 | 3.01 | 2.05 (1.00) | 2100 (1.00) | 90% | 1.00 |
| yolov8n | 416 | 3.01 | 3.46 (1.69) | 3549 (1.69) | 90% | 1.68–1.89 |
| yolov8n-p2 | 320 | 2.93 | 3.09 (1.51) | 8500 (4.05) | 50% | 1.44–1.61 |
| yolov8n-p2 | 416 | 2.93 | 5.22 (2.55) | 14365 (6.84) | 50% | 2.57–3.00 |
| yolov8n | 640 | 3.01 | 8.19 (4.00) | 8400 (4.00) | 90% | 3.79–4.33 |

判讀：
- 更正 12/14 的說法「P2 成本最高」：以前向運算量看，P2@320 (1.51 倍) 低於 yolov8n@416 (1.69 倍)。
- P2 的代價在別處：預測點約 4 倍（NMS 等後處理負擔較重，本次未量），且只有一半權重張量能沿用預訓練，Jetson 匯出流程也需重新驗證。
- 建議下一組 run28 先做 run27 配方只改 imgsz=416（seed 0/1/2）：架構與匯出流程不變，單一變因。本機 run27 在 320 每個 seed 約 0.43 小時。若 16 px 以下 person 仍弱，再做 P2@320。
- 限制：本表只比成本，不代表任何一個設計的準確度；run28 尚未訓練。

補充（2026-12-16 例行整理）：過去 24 小時遠端只有 12/15 的成本比較提交 `0e508f2`（已在本分支）。依其建議新增 run28 訓練腳本（尚未訓練）：`colab_runs/local/YOLOv8n_run28{,s1,s2}_v4gate_flip_mosaic_scale_img416_*.py`，由 run27 / run27s1 / run27s2 複製，只把訓練與 test / val / gate_test 評估的 imgsz 由 320 改為 416，其餘（資料、增強、seed 0/1/2）不變，維持單一變因。結果出來前不下結論；評估 416 時需同時量 Jetson 速度（cpu 前向約 1.7 倍）。

補充（2026-12-17 例行整理）：過去 24 小時遠端無新提交（最新為 12/16 的 run28 腳本 `0fbe349`）。三支 run28 腳本（seed 0/1/2）已用 py_compile 確認語法無誤，imgsz 皆為 416；run28 仍未訓練，無結果可記錄。訓練需數小時，無人值守的例行任務不啟動，待人工開訓。

補充（2026-12-18 例行整理）：過去 24 小時遠端只有 12/17 的紀錄提交 `6cdee21`（已在本分支）。新增 `scripts/run_run28.sh`：開訓前檢查（資料、ultralytics 8.4.183 / torch 2.15.0、GPU、電源、磁碟），通過後依序訓練 run28 三個 seed，log 命名可直接給 `summarize_gate_test.py`。人工開訓只需接上電源後執行 `bash scripts/run_run28.sh`。舊的 `~/yolo_tmp/venv` 連結已失效，本機 `python3`（miniconda）的版本與 run27 log 相同。今天檢查時本機用電池，未啟動訓練；run28 仍無結果。流程部分只用假的直譯器試跑過，尚未實際訓練。
