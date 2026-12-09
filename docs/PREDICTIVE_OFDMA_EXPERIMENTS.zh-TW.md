# 實驗協定與範圍

沿用 PR17 驗證環境：pinned ns-3.49 commit `418210e8914e9f6bcb5cddbcc94a2cecb7853b68`，1 AP/8 STA，4 LL/4 BE，20 MHz，固定 HE MCS5，最多 4 STA／DL MU PPDU，同一 AC_BE。LL 200 B／10 ms；BE 每 flow 4、8、12 Mbps。量測前 1 秒預熱，結束後 200 ms drain，預設 deadline 10 ms。共同 seed=1，RngRun 作為 paired block。

### 階段與 acceptance

1. `python3 scripts/ns3_tools.py setup` 檢查 pin 與 patch state；`python3 ns3 build scratch/wifi-ofdma-mixed-traffic` 編譯。
2. 對每個 policy/load/run 建獨立 raw 目錄，使用 `scripts/mixed_traffic_checkpoint.py run` 啟動並重算 PR17 acceptance：8 STA 對映、4 LL/4 BE、相同 TID/AC、packet TX/RX reconciliation、真實 DL HE-MU、RU 合法、最多 4 人、scheduler final allocations 與 PHY 一一對應。
3. `scripts/predictive_analysis.py` 由 raw trace 重新算 LL miss（遺失與逾期均計入）、僅成功交付封包的 latency percentile、BE receive-window goodput/final delivery、Jain、BE service gap、ACK debt、搜尋數、runtime、planned/executed mismatch、risk fallback 與已選動作的 Brier/ECE。`predictions.csv` 的 `(AID,application generation)` 要與 TX/RX 對上、planned/executed AID batch 完全一致，且 final scheduler 包含該 AID，才有校準 outcome；因此校準結果有選擇偏差，不能視為 counterfactual 準確度。
4. raw 及逐 run metadata 留在 gitignored `.local/`；Git 只提交腳本、patch、checksum manifest 與小型 derived CSV。不能把單 run 或同一 run 內的封包當作獨立重複實驗。

PR17 exact non-regression：以 PR17 既有 5 s／BE 12 Mbps／RngRun 2 的 RR、Queue-Age raw trace 為基準，對新版相同情境的 `mapping.csv`、`packet-events.csv`、`scheduler.csv`、`phy.csv` 逐列比較。除不同 run_id 與新版 PHY 額外的 `mpdu_count` 欄位之外，所有共同欄位**完全一致**。比較腳本及兩份原始 SHA256 證據見 `scripts/predictive_nonregression.py` 與 `evidence/predictive-ofdma/nonregression-*-run2.json`。這個結論限於該固定情境，不代表所有 ns-3 模型無回歸。

Patch 再現性：以獨立 Git index 從 pinned upstream HEAD 依 `patches/series` 套用 001–004，產生 tree `685c7b38113e63340c6fddb7f0d659f78ee0b0f6`，與本地已編譯 checkout 的 staged tree 完全相同。這檢查了 patch 順序與新增檔案內容，未另做一次全新下載／全量編譯。

### 已執行與未執行項目

已完成首輪與修正後矩陣各 11 policy × 3 BE loads × RngRun 1 × 1 s，另有 5 ms deadline 與 BE 人數條件化模型各 11 次 1 s 探索。正式保留測試是 **11 policy × BE 12 Mbps × RngRun 2–4 × 5 s = 33 次**，所有 acceptance PASSED；`scripts/predictive_stats.py` 以三個 paired runs 計算描述性 bootstrap 區間。探索與正式 raw 目錄分開。固定 channel、週期 LL arrivals 只測到低不確定性；16/32 STA、Poisson/bursty、fading、variable MCS、mobility、search-budget/歷史窗敏感度及完整 Pareto frontier 須另行實作。若沒有對應 raw trace，結果文件標記未完成。

### 指標口徑

`LL deadline miss = (LL late RX + LL no RX) / LL application TX`。200 ms drain 長於 10 ms deadline，尾端封包可觀察。LL timely goodput 以量測時間為分母，計算 deadline 內 RX bytes。BE goodput 只用 offered interval 中 RX；BE final delivery 包含 drain RX，但分母仍用 offered interval，不能當作長時間穩態 goodput。BE gap 依 final scheduler assignment 計算，是**排程服務機會**而非成功 ACK／應用交付。PPDU 數與 RU legality 由真實 PHY trace 驗證。
