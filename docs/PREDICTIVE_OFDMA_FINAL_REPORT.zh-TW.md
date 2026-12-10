# Deadline-Aware & Risk-Aware Predictive OFDMA：研究交付報告

> 本文件保留原版 `747783b` 的研究紀錄。簡報如引用正式 5 s 比較，請使用 [審查修正與重跑結果](PREDICTIVE_OFDMA_CORRECTION.zh-TW.md)。

## 1. 範圍與完成狀態

基於 PR #17 最新 `feature/rr-queue-age-scheduler` commit `b8d3e2db9b496f36b13b6b35daa609b73d940768`，建立 `feature/predictive-risk-aware-ofdma`，延續 ns-3.49 pinned upstream＋tracked patches 管理。**Implemented**：共用候選 state／應用層 deadline tag／BE ACK debt／greedy 與 exhaustive batch search；DABS、RAP、RR、Queue-Age、EDF、P1/P2 proxy 的 11 個 CLI policies；原始與衍生 trace、checksum、校準與圖表腳本。**Compiled**：ns-3 scratch target 與純 C++ 決策單元。**Tested**：18 個 Python unittest（包含 C++20 policy assertions）；所有 121 次矩陣 simulation 均通過既有 acceptance。另有 6 次手動成功 smoke／非回歸模擬。**Experimentally Verified**：BE 12 Mbps、10 ms deadline、RngRun 2–4 的 33 次 5 s paired simulation，以及探索性 1 s 比較。

本報告的主結論是**負面結果**：在目前固定通道、週期 LL、8 STA 系統，RR／EDF／P1/P2 已有 0% LL deadline miss；DABS-batch 1.99%，RAP-batch 5.01%。RAP 的 BE goodput 也較低。不能宣稱新演算法在此 task 上更好或已有可投稿的新穎性。

## 2. 數學與實作差異

LL 封包 `i` 的 slack 是 `generation_i + deadline − now`。DABS 對候選 batch `S` 用確定性服務與延後時間 proxy：`I[T_serve(S)≤slack] − I[T_defer(S)≤slack]`；RAP 改成同兩個事件的經驗概率差。兩者都加及時交付／逾期 recovery reward、BE throughput proxy 與可選 byte debt，扣預測 PPDU airtime cost。8 個合格 STA、K=4 時 batch 枚舉 162 組；實際 run 平均較少，因候選佇列可能為空。greedy 逐個加入最高邊際分數。所有候選組合在無副作用的純 C++ proxy 中評估；最後仍由 ns-3 原 `TryAddMpdu`、RU、`FinalizeTxVector`、ACK/retry 決定真實 transmission。

RAP 預設以過去最多 64 個 PPDU duration 與機會間隔建立 empirical CDF；少於 8 筆回退 DABS。另有按 batch 中 BE 人數分層的可切換 ablation，探索結果較差，故非預設。兩者**都沒有**準確的 action-specific counterfactual completion distribution。BE debt 只用 elapsed time 與 MAC ACK-confirmed bytes 更新，target=90% offered BE rate、cap=100 KB；沒有容量可行性或正式 Lyapunov 穩定性保證。詳見 `MATHEMATICAL_FORMULATION.zh-TW.md` 與 `PREDICTIVE_OFDMA_DESIGN.zh-TW.md`。

## 3. 實驗與量測

共 121 次矩陣 run：初版 33、修正版負載掃描 33、5 ms deadline 探索 11、BE 人數條件化探索 11、保留 RngRun 2–4 的 5 s 正式比較 33。另有 6 次手動 smoke／非回歸 run，總計 **127 次成功產生 trace 的 simulation**；不包含 PR #17 原有實驗。大型 raw trace 只在 gitignored `.local/`，Git 中的 `evidence/predictive-ofdma/` 保留 per-run、summary、paired 差值、圖表、校驗碼。所有 121 個矩陣 run 的 mapping、packet accounting、真實 HE-MU、RU legality、scheduler／PHY 一致性皆為 PASSED。RngRun 2 的 RR 與 Queue-Age 四份共同欄位 trace 與 PR17 逐列完全一致。

LL miss 定義為所有 application TX 中逾期 RX 或無 RX 的比例；200 ms drain 長於期限。BE goodput 限於 offered receive window；final delivery 含 drain。Latency percentile 僅對成功 RX 計算，gap 是 scheduler allocation 而不是 ACK 成功。Jain 約 1.0，因 4 BE flows 對稱，不能單用它宣稱無 starvation。正式結果、run-level SD、paired bootstrap 描述性區間與圖表來源見 `PREDICTIVE_OFDMA_RESULTS.zh-TW.md`。

## 4. 主要結果與消融

BE 12 Mbps／flow、10 ms deadline、3 個 5 s paired runs 平均：RR／EDF／P1／P2 的 LL miss 均 0%，BE goodput 44.823 Mbps；Queue-Age miss 83.85%，BE 46.685 Mbps；DABS-greedy miss 2.24%，BE 43.258；DABS-batch/fair miss 1.99%，BE 43.431；RAP-greedy/fair miss 5.14%，BE 39.997；RAP-batch miss 5.01%，BE 40.123。DABS-batch 的 LL p95 8.331 ms，RAP-batch 8.203 ms，RR 5.555 ms。DABS-batch 相對 greedy 小幅改善 miss 與 BE goodput，但搜尋時間從 33.8 增至 162.6 µs；RAP-batch 為 222.8 µs。DABS fairness debt 消融完全無收益；RAP fairness 反而略差。10 ms 下最好的 deadline reliability 是 RR／EDF／P1/P2 並列，且沒有額外 BE throughput 損失；不能選 DABS/RAP 為勝者。

5 ms deadline、12 Mbps、1 s 探索 run：RR miss 15.2%，DABS-batch 50.5%，RAP-batch 23.2%。RAP 比 DABS 好，但仍輸 RR；這不是較高 traffic/channel uncertainty 的正式驗證。按 BE 人數條件化歷史在同一 1 s run 也惡化 DABS/RAP，顯示小樣本分層與 policy feedback 風險。

## 5. 失敗根因與主張限制

初版過大的 BE debt reward 加上「逾期 LL 零效用」造成 RAP-fair 98.2% LL miss 的飢餓陷阱；修正後相同 1 s 場景降至 6.8%，仍輸 RR。保留 run 中，RAP 的預測 PPDU duration MAE 約 2.06 ms、planned/executed batch mismatch 約 7.22%；BE debt 常達 100 KB cap，BE gap>10 ms 約 12.6%（RR 0%）。RAP-batch 已選且 batch 一致的 LL head Brier 約 0.0039，但只涵蓋每 run 約 1,903/1,996 個 LL 封包；未選動作沒有真實 counterfactual，**不能由低 Brier 推論整體排程已校準**。詳細失敗數字與修正前後分離資料見 `PREDICTIVE_OFDMA_FAILURE_ANALYSIS.zh-TW.md`。

相關工作中，LOMAS 已研究 Wi-Fi 6 下行低延遲＋公平性；MobiHoc 2024 研究智慧工廠上行 deadline batch；2020 MSWiM 已有 802.11ax deadline uplink；chance-constrained OFDMA 亦非新概念。因此目前能主張的是**可檢驗的研究框架與負面實證**，不能主張原理首創、正式 performance improvement、理論 guarantee 或商用 AP 可部署性。文獻全文取得範圍見 `RELATED_WORK_PREDICTIVE_OFDMA.zh-TW.md`。

## 6. 未完成、投稿差距與後續方向

**Not Implemented／未驗證**：10 個 paired RNG runs 的 4/8/12 Mbps 完整正式矩陣；16/32/64 STA；Poisson/bursty arrivals、fading、variable MCS、mobility；LL/BE ratio sweep；fairness target／history window／search budget 敏感度；真正 joint STA/RU optimization；quantile coverage；airtime efficiency；完整跨情境 Pareto frontier；硬體 runtime。`edf`/P1/P2 以共用 exhaustive score engine 執行，其選擇在本環境與 RR 相同，但 wall time 不是最佳化專用 baseline。這些是範圍／資源限制，非權限 blocker。

值得進一步做的演算法是**具有安全基準的 contextual risk-constrained batch optimization**：用 ns-3 可直接計算的 PPDU duration／ACK overhead 與 per-batch、per-MCS 條件化服務資料訓練可校準的上下界；只在相對 RR 有可信的 LL deadline 風險改善且 BE throughput／gap guard 成立時改變 batch；用獨立探索資料估計未執行動作，另以隨機化或 off-policy 評估檢查選擇偏差。先在固定場景得到優於 RR 的保留 run 證據，再進入擾動場景與硬體測試。現在還距可投稿研究工作有明顯差距。

## 7. 重現與 Git

從 repository root：

```bash
python3 scripts/ns3_tools.py setup
(cd .local/ns-3 && python3 ns3 configure --enable-examples --enable-tests --build-profile=debug)
(cd .local/ns-3 && python3 ns3 build scratch/wifi-ofdma-mixed-traffic)
python3 -m unittest discover -s tests -v
python3 scripts/predictive_matrix.py --loads 12 --runs 2 3 4 --duration 5s \
  --raw-root .local/predictive-matrix-heldout-5s \
  --output evidence/predictive-ofdma/heldout-five-second
python3 scripts/predictive_stats.py \
  evidence/predictive-ofdma/heldout-five-second/per-run.csv \
  evidence/predictive-ofdma/heldout-five-second/paired.csv
```

完整命令與現有 raw 重新分析方式見 `REPRODUCIBILITY_PREDICTIVE_OFDMA.md`。分支：`feature/predictive-risk-aware-ofdma`；最終 commit SHA 與遠端 push 校驗應由 `git rev-parse HEAD` 與 `git ls-remote --heads origin feature/predictive-risk-aware-ofdma` 在交付時核對，不能預填。
