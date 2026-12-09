# Predictive OFDMA reproducibility

從 repository root 執行。需要 macOS/Linux 上可用的 Git、Python 3、CMake、C++20 compiler 與 ns-3 build prerequisites；既有 `docs/ENVIRONMENT.md` 有 pin 與環境說明。大型 raw trace 只寫入 `.local/`。

```bash
python3 scripts/ns3_tools.py setup
(cd .local/ns-3 && python3 ns3 configure --enable-examples --enable-tests --build-profile=debug)
(cd .local/ns-3 && python3 ns3 build scratch/wifi-ofdma-mixed-traffic)
python3 -m unittest discover -s tests -v
python3 scripts/predictive_matrix.py --runs 1 --duration 1s \
  --raw-root .local/predictive-matrix-current-1s \
  --output evidence/predictive-ofdma/current-one-second
```

較長的 paired matrix（**以下是待執行範例，不能視為已完成資料**）：

```bash
python3 scripts/predictive_matrix.py --runs 1 2 3 4 5 6 7 8 9 10 \
  --duration 5s --raw-root .local/predictive-matrix-final \
  --output evidence/predictive-ofdma/final
```

本研究的保留 run 指令（BE 12 Mbps、RngRun 2–4、每 run 5 s）：

```bash
python3 scripts/predictive_matrix.py --loads 12 --runs 2 3 4 --duration 5s \
  --raw-root .local/predictive-matrix-heldout-5s \
  --output evidence/predictive-ofdma/heldout-five-second
python3 scripts/predictive_stats.py \
  evidence/predictive-ofdma/heldout-five-second/per-run.csv \
  evidence/predictive-ofdma/heldout-five-second/paired.csv
```

BE 人數條件化歷史 ablation 需使用獨立 raw/output 目錄，避免把同名 run 當作同一組資料：

```bash
python3 scripts/predictive_matrix.py --loads 12 --runs 1 --duration 1s \
  --conditional-history --raw-root .local/predictive-matrix-current-conditional-1s \
  --output evidence/predictive-ofdma/current-conditional-one-second
```

重算一個 raw run：

```bash
python3 scripts/mixed_traffic_checkpoint.py analyze .local/predictive-matrix-1s/be8-run1-rap-batch
python3 scripts/predictive_analysis.py .local/predictive-matrix-1s/be8-run1-rap-batch
```

若有 PR17 的同設定 5 s 原始 trace，可核對 RR／Queue-Age 精確非回歸：

```bash
python3 scripts/predictive_nonregression.py \
  /path/to/pr17/.local/experimental-validation/be12mbps/rr-run2 \
  .local/predictive-matrix-heldout-5s/be12-run2-rr
python3 scripts/predictive_nonregression.py \
  /path/to/pr17/.local/experimental-validation/be12mbps/queue-age-run2 \
  .local/predictive-matrix-heldout-5s/be12-run2-queue-age
```

`scripts/predictive_matrix.py` 在 `manifest.json` 紀錄每個 raw input 的 SHA256，`per-run.csv` 保留 per-run 數字，`summary.csv` 以 run 為單位計算 mean/SD。若 raw 目錄已存在但沒有 `validation.json`，runner 會拒絕覆寫，需先人工審查；不會自行刪除資料。`patches/series` 按序套用至 pinned upstream；新演算法來源的 project-side 副本是 `scheduler/predictive-policy.h`，應與 ns-3 中 patch 安裝後內容 byte-identical。
