# Predictive OFDMA evidence index

所有 `per-run.csv` 數值由 `scripts/predictive_analysis.py` 從 gitignored `.local/` 原始 trace 重算。各 `manifest.json` 記錄原始檔 SHA256；`summary.csv` 以模擬 run 為單位彙整。沒有原始 trace 時，Git 中的摘要不能單獨重算封包事件，但可核對來源 checksum 與再執行腳本。

| 目錄 | 角色 | 完整性 |
|---|---|---|
| `one-second/` | 初版目標函數探索，保留嚴重 LL 飢餓失敗 | 11 policies × 3 loads × 1 run × 1 s；不能作正式統計推論。 |
| `revised-one-second/` | 修正飢餓陷阱後的全負載掃描與 17 張 SVG | 11 × 3 × 1 × 1 s；圖表只表示探索 run。 |
| `deadline5-one-second/` | 5 ms 期限的嚴格情境 | 11 × 1 × 1 × 1 s；探索。 |
| `conditional-one-second/` | 依 batch BE 人數條件化歷史的 ablation | 11 × 1 × 1 × 1 s；探索，與預設全域歷史分開。 |
| `heldout-five-second/` | 預設模型的保留 RNG runs 2–4，BE 12 Mbps | 11 policies × 3 paired runs × 5 s，33/33 acceptance 通過；`paired.csv` 是 run-level bootstrap 描述性區間，仍不足以衡量稀有事件或多情境可推廣性。 |

`revised-one-second/figures/*.svg` 直接讀取該目錄 `per-run.csv` 與對應 raw traces，用 `scripts/predictive_plots.py` 產生；在圖表上沒有 95% CI，是因為每個負載只有一個 run。所有圖表均未補值或內插原始觀測之外的負載。未取得不確定性變因、16/32 STA 或 mobility raw 資料，因此沒有產生「miss vs uncertainty」及「runtime vs STA count」圖。

`heldout-five-second/figures/` 的跨 policy 單負載點是 RngRun 2–4 平均；CDF、服務 gap、校準與 timeline 則僅用 RngRun 2 的代表性 raw trace，不能誤讀成 3-run pooled CDF。`latency_throughput_scatter.svg` 每 policy 也是 3-run 平均點，應與 `paired.csv` 一起看。

初版與中間修正版是在探索期逐步修改目標函數所得；其 manifest 保留當時 source SHA256 與 raw checksum，但**初版 source snapshot 未作為獨立可執行版本保存**，故不能只靠最終 patch 完全重跑初版失敗數字。正式保留實驗使用此 branch 最終預設程式與獨立 RngRun 2–4，原始 trace 可依同一 command 重跑；報告將上述探索版與正式版嚴格分開。
