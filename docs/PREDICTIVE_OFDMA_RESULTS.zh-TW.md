# Predictive OFDMA 實際結果

> 本文件保留原版 `747783b` 的歷史數據。現行程式的 5 s 比較與報告可採用的結論見 [審查修正與重跑結果](PREDICTIVE_OFDMA_CORRECTION.zh-TW.md)。

## 資料範圍與可信度

正式比較使用 11 policies × BE 每 flow 12 Mbps × RngRun 2–4 × 5 s，共 **33 次** ns-3.49 下行模擬，全部通過 PR17 的封包、RU、PHY／scheduler 對應 acceptance。每 run 產生 1,996 個 LL application packets（非獨立 replications）；3 個 RNG runs 才是 paired 統計單位。原始 trace 留在 `.local/predictive-matrix-heldout-5s/`，逐 run 數值、mean/SD、SHA256 與 paired bootstrap 描述性 95% 區間見 `evidence/predictive-ofdma/heldout-five-second/`。只有 3 個 runs，區間不能視為跨流量、通道或裝置的外推保證。

驗證時重算了 33 個 run 的 **231 個 raw-file SHA256**，均與 manifest 一致；patch、policy header、runner、analysis、matrix script 的 source SHA256 也與保留實驗 manifest 相同。相同 raw 兩次執行 analysis 及 paired stats 得到 byte-identical 結果。

另有 11×3×1 s 的負載掃描、11×1×1 s 的 5 ms deadline 探索及 11×1×1 s 的 BE 人數條件化模型 ablation。探索資料與正式保留 runs 分開；圖表的來源、版本與限制見 `evidence/predictive-ofdma/README.md`。

## 5 s 保留結果，BE 12 Mbps／flow，10 ms LL deadline

下表是 3 個 run 的平均；p95/p99 只針對**成功 RX 的 LL 封包**，必須與 miss 一起看。miss 分母是所有 LL TX，遺失與逾期均計入。每個 policy 有相同 offered traffic 與 channel 設定。

| Policy | LL miss % | LL mean / p95 / p99 ms | LL timely Mbps | BE goodput Mbps | BE gap p95 ms | 決策 wall time µs |
|---|---:|---:|---:|---:|---:|---:|
| RR | 0.00 | 3.130 / 5.555 / 5.792 | 0.639 | 44.823 | 6.347 | 未量測純 RR 搜尋時間 |
| Queue-Age | 83.85 | 37.237 / 87.991 / 99.076 | 0.103 | 46.685 | 6.917 | 未量測 |
| EDF | 0.00 | 3.130 / 5.555 / 5.792 | 0.639 | 44.823 | 6.347 | 133.7* |
| LL-aware（P1 proxy） | 0.00 | 3.130 / 5.555 / 5.792 | 0.639 | 44.823 | 6.347 | 134.4* |
| LL-aware-fairness（P2 proxy） | 0.00 | 3.130 / 5.555 / 5.792 | 0.639 | 44.823 | 6.347 | 144.9* |
| DABS-greedy | 2.24 | 3.246 / 8.418 / 14.672 | 0.624 | 43.258 | 6.473 | 33.8 |
| DABS-batch | 1.99 | 3.166 / 8.331 / 14.616 | 0.626 | 43.431 | 6.453 | 162.6 |
| DABS-fair | 1.99 | 3.166 / 8.331 / 14.616 | 0.626 | 43.431 | 6.453 | 169.1 |
| RAP-greedy | 5.14 | 4.511 / 9.545 / 12.199 | 0.606 | 39.997 | 11.212 | 46.3 |
| RAP-batch | 5.01 | 4.496 / 8.203 / 12.180 | 0.607 | 40.123 | 11.210 | 222.8 |
| RAP-fair | 5.14 | 4.517 / 9.542 / 12.205 | 0.606 | 39.997 | 11.213 | 237.9 |

`*` EDF/P1/P2 也經由共用的 exhaustive score engine，這不是計算成本最佳的專用 EDF 實作；不能據此聲稱 DABS 比最佳化 EDF 快。決策 wall time 是 host 上 C++ 搜尋函數的量測，不是實際 AP 硬體上限，也不進入模擬時鐘。

RR、EDF、P1/P2 在此設定的 TX/RX 與結果相同。Queue-Age 將 BE goodput 提高約 1.862 Mbps，代價是 LL deadline miss 83.85%。DABS-batch 的 BE goodput 是 RR 的 **96.9%**，達到預設的 95% 初步目標，但 LL miss 與 p95 都比 RR 差。RAP-batch 僅有 RR BE goodput 的 **89.5%**，同時 LL miss 更高。所有 policy 的 BE Jain index 約 1.0，對稱的 4 個 BE flows 使此指標幾乎無區辨力；BE gap 比較更有用。

### Paired runs 的差值

`treatment − baseline`；以下 95% 區間由 3 個 paired RNG run 的固定 seed bootstrap 產生，只作描述性不確定度，精確數字見 `paired.csv`。

| 比較 | LL miss 差（百分點） | LL p95 差 ms | BE goodput 差 Mbps |
|---|---:|---:|---:|
| Queue-Age − RR | +83.85 [83.42, 84.17] | +82.436 [81.989, 82.762] | +1.862 [1.755, 2.066] |
| DABS-batch − RR | +1.99 [1.85, 2.20] | +2.775 [2.573, 3.014] | −1.392 [−1.551, −1.292] |
| RAP-batch − RR | +5.01 [3.96, 6.26] | +2.648 [1.010, 5.746] | −4.700 [−5.883, −3.702] |
| DABS-batch − DABS-greedy | −0.25 [−0.45, −0.15] | −0.088 [−0.129, −0.030] | +0.173 [+0.098, +0.317] |
| RAP-batch − DABS-batch | +3.02 [2.10, 4.06] | −0.127 [−1.563, +2.732] | −3.308 [−4.332, −2.410] |

## Fairness、飢餓與 execution gap

DABS-batch 的 BE service-gap >10 ms 比例為 3.65%，RAP-batch 為 12.59%，RR 為 0%；RAP-batch 的最大 BE service gap 平均 16.864 ms，RR 6.395 ms。此 gap 來自 final scheduler allocation，不等同 ACK success。DABS-fair 與 DABS-batch 在三個 runs 的 LL miss、BE goodput、gap 完全相同；虛擬 debt 在此設定沒有帶來可量的收益。RAP-fair 相對 RAP-batch 稍差。RAP-batch 即使不把 debt 納入 score，記錄的 BE debt 仍常達 100 KB 上限，因其 40.123 Mbps BE goodput 低於以 90% offered rate 定義的 aggregate target 43.2 Mbps；這是 target／capacity 不可行或政策服務不足的警訊，並非公平性保證。

Planned/executed AID batch 不一致：DABS-batch 約 0.05%，RAP-batch 約 7.22%。RAP-batch 每決策平均評估約 73 個集合、搜尋 222.8 µs；DABS-batch 約 70 個、162.6 µs；DABS-greedy 約 17 次評估、33.8 µs。搜尋成本隨模型與組合數上升。BE-only/RR 路徑沒有這段搜尋時間可直接比較。

## 預測與校準

RAP-batch 的 cold-start fallback 約 0.62% 決策；服務時間 proxy 對實際 PPDU duration 的 MAE 約 2.06 ms。已選中、planned/executed batch 完全一致且 `(AID,generation)` 能與 TX/RX 對上的 LL head，平均每 run 約 1,903 筆；這些樣本上的 Brier 約 0.0039、10-bin ECE 約 0.0039。整體 LL miss 卻為 5.01%，因未選中的 head 與批次不一致的決策沒有可驗證的同動作 outcome，**不可把低 Brier 解讀成整體風險模型已校準**。這些分數也可能包含後續 retry／重排後的 RX，不是隔離單一 PPDU 的物理交付概率。沒有可信的 counterfactual 或 quantile coverage 測量。

## 研究問題結論

- RQ1：本場景 RR／EDF 已達 0% miss，新預測法無改善；Queue-Age 已知失敗再現。
- RQ2：DABS batch 相對 greedy 有小幅正收益，但多約 129 µs 搜尋時間；仍明顯輸 RR。RAP batch 的增益也不足抵消整體劣勢。
- RQ3：BE debt 沒有改善 DABS，RAP-fair 稍差；Jain≈1 不足以證明公平，gap 反而惡化。
- RQ4：RAP 的 probabilistic predictor 在保留 runs 比 DABS 有更高 miss 與更低 BE goodput；假說被此情境否定。
- RQ5：只完成 5 ms deadline 與 BE 人數條件化探索，尚無 traffic/channel uncertainty、16/32 STA 的正式證據，不能回答跨不確定性的效果。
- RQ6：已量測搜尋次數與 host wall time；8 STA 下可執行，但沒有 AP 硬體實測或 runtime vs STA count 曲線。

## 圖表與空缺

探索性的負載曲線、LL CDF、BE gap CDF、校準、Pareto scatter、Greedy/Batch、debt ablation 與 timeline 在 `evidence/predictive-ofdma/revised-one-second/figures/`；保留 run 的單負載平均點及 RngRun 2 的代表性 CDF 在 `heldout-five-second/figures/`。尚未取得 Poisson/bursty/fading、16/32 STA、mobility、不同 fairness target／history window／search budget 的 raw traces；因此「miss vs uncertainty」、「runtime vs STA count」、完整 sensitivity/Pareto frontier、airtime efficiency 與 quantile coverage **未完成**。不得用目前單一負載的 policy scatter 宣稱已得到一般 Pareto frontier。
