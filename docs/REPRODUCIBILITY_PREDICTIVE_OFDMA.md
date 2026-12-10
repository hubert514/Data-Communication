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

審查修正版的保留 run 使用 BE 12 Mbps／flow、RngRun 2–4、每 run 5 s、10 ms LL deadline、200 ms drain、seed 1 與預設全域 RAP 歷史。修正版證據放在 `corrected-five-second/`。如需重跑原版 `heldout-five-second/`，請從 commit `747783b` 建置。

```bash
python3 scripts/ns3_tools.py setup
(cd .local/ns-3 && python3 ns3 configure --build-profile=optimized \
  --enable-modules=wifi,applications,internet,mobility)
(cd .local/ns-3 && python3 ns3 build scratch/wifi-ofdma-mixed-traffic)
python3 scripts/predictive_matrix.py --loads 12 --runs 2 3 4 --duration 5s \
  --deadline-ms 10 --be-target-ratio 0.9 \
  --raw-root .local/predictive-matrix-corrected-5s \
  --output .local/predictive-matrix-corrected-results
python3 scripts/predictive_stats.py \
  .local/predictive-matrix-corrected-results/per-run.csv \
  .local/predictive-matrix-corrected-results/paired.csv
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
  .local/predictive-matrix-corrected-5s/be12-run2-rr
python3 scripts/predictive_nonregression.py \
  /path/to/pr17/.local/experimental-validation/be12mbps/queue-age-run2 \
  .local/predictive-matrix-corrected-5s/be12-run2-queue-age
```

`scripts/predictive_matrix.py` 在 `manifest.json` 記錄 ns-3 pin、已套用 patch 的指紋、runner、每次 run 的 metadata 與 raw trace SHA256。續跑時會逐一核對 policy、設定、來源、驗收狀態及檔案。碰到舊格式、檔案缺損或不同設定時，請指定新的 `--raw-root` 與 `--output`。`summary.csv` 以 run 為統計單位。`patches/series` 按序套用至 pinned upstream；`scheduler/predictive-policy.h` 應與 ns-3 中 patch 安裝後的 header 完全相同。
