# Predictive OFDMA evidence index

所有 `per-run.csv` 數值由 `scripts/predictive_analysis.py` 從 gitignored `.local/` 原始 trace 重算。各 `manifest.json` 記錄原始檔 SHA256，`summary.csv` 以模擬 run 為單位彙整。原始 trace 用於重算封包事件，Git 保留衍生摘要與對應的來源校驗碼。

| 目錄 | 角色 | 完整性 |
|---|---|---|
| `one-second/` | 初版目標函數探索，保留嚴重 LL 飢餓失敗 | 11 policies × 3 loads × 1 run × 1 s；不能作正式統計推論。 |
| `revised-one-second/` | 修正飢餓陷阱後的全負載掃描與 17 張 SVG | 11 × 3 × 1 × 1 s；圖表只表示探索 run。 |
| `deadline5-one-second/` | 5 ms 期限的嚴格情境 | 11 × 1 × 1 × 1 s；探索。 |
| `conditional-one-second/` | 依 batch BE 人數條件化歷史的 ablation | 11 × 1 × 1 × 1 s；探索，與預設全域歷史分開。 |
| `heldout-five-second/` | 原版 `747783b` 的保留 RNG runs 2–4，BE 12 Mbps／flow | 11 policies × 3 paired runs × 5 s，33/33 acceptance 通過。`paired.csv` 為 run-level bootstrap 描述性區間。 |
| `corrected-five-second/` | 審查修正版沿用同一批保留設定 | 修正版的摘要、paired 差值、來源指紋與驗證結果。報告請引用 [審查修正與重跑結果](../../docs/PREDICTIVE_OFDMA_CORRECTION.zh-TW.md)。 |

`revised-one-second/figures/*.svg` 直接讀取該目錄 `per-run.csv` 與對應 raw traces，用 `scripts/predictive_plots.py` 產生；在圖表上沒有 95% CI，是因為每個負載只有一個 run。所有圖表均未補值或內插原始觀測之外的負載。未取得不確定性變因、16/32 STA 或 mobility raw 資料，因此沒有產生「miss vs uncertainty」及「runtime vs STA count」圖。

`heldout-five-second/figures/` 的跨 policy 單負載點是 RngRun 2–4 平均；CDF、服務 gap、校準與 timeline 則僅用 RngRun 2 的代表性 raw trace，不能誤讀成 3-run pooled CDF。`latency_throughput_scatter.svg` 每 policy 也是 3-run 平均點，應與 `paired.csv` 一起看。

初版與中間修正版是在探索期逐步修改目標函數所得。其 manifest 保留當時 source SHA256 與 raw checksum，初版的可執行來源快照尚未保存。兩份 5 s 保留實驗使用相同的 RngRun 2–4，可用各自的程式版本重跑。重跑指令見 [重現說明](../../docs/REPRODUCIBILITY_PREDICTIVE_OFDMA.md)。
