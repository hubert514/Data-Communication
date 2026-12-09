# 失敗分析與修正紀錄

所有下表數值是 **1 s、RngRun 1、BE 每 flow 12 Mbps** 的探索性模擬，非 10-run 統計結論；LL 分母均為 396 個 application TX。raw trace 與 SHA256 見 `evidence/predictive-ofdma/one-second/manifest.json`（初版）及 `revised-one-second/manifest.json`（修正版）。兩版的原始目錄分開保存，沒有覆寫失敗資料。

| Policy／版本 | LL miss | LL p95 ms（成功 RX） | BE goodput Mbps | 判讀 |
|---|---:|---:|---:|---|
| RR | 0/396 = 0% | 5.603 | 44.698 | 此環境已很強的基準。 |
| Queue-Age | 244/396 = 61.6% | 31.887 | 46.234 | class-agnostic queue age 讓 BE 佔優；與 PR17 的方向一致。 |
| 初版 DABS-batch | 139/396 = 35.1% | 10.614 | 28.387 | 只獎勵「此刻相對延後」可挽救的 LL；當兩邊都預測達標，LL 的 tie reward 太小。 |
| 初版 RAP-fair | 389/396 = 98.2% | 475.399 | 47.674 | BE debt reward 過大；LL 一旦逾期效用變零，出現持續飢餓。此失敗比 Queue-Age 更嚴重。 |
| 修正版 DABS-batch | 10/396 = 2.5% | 8.771 | 42.970 | 加大 LL 及時交付 reward 並給逾期 LL recovery reward，仍輸 RR。 |
| 修正版 RAP-batch／fair | 27/396 = 6.8% | 11.319 | 38.400 | 限縮 BE debt 後不再飢餓，但相對 RR 仍劣。 |

初版 `scheduler.csv` 實際 final allocations：RR 的 LL 有 396 次、DABS-batch 299 次、RAP-fair 僅 16 次；RAP-fair 的 BE 則有 737 次。這與 LL 飢餓診斷吻合，但 allocation 不是成功交付，仍須用 application RX 判斷 deadline。

## 為何修正版仍輸給 RR？

1. 在固定通道、週期 LL 流量、8 STA 的環境，RR 已能把 10 ms deadline 的 LL 全部及時交付；此場景沒有可改善的 miss 空間。
2. 12 Mbps 下，修正版的服務時間 proxy 與實際建構 PPDU duration 的平均絕對差約 1.95 ms。這相對 5–10 ms deadline 太大，會誤判某些批次的及時可行性。模型又沒有準確建模 ACK/retry/channel access，不能稱完整 completion-time predictor。
3. RAP 使用在自身 policy 下收集的服務／機會歷史，受 action feedback 和分布偏移影響。10 ms 修正版 RAP-batch 的 planned/executed batch 不一致約 8.9%；對未一致 batch 的機率不能拿實際 outcome 做校準。校準分析已排除這些樣本。
4. 5 ms deadline、12 Mbps、同一個 1 s run 中，RR miss 15.2%，修正版 DABS-batch 50.5%，RAP-batch 23.2%。較緊期限使服務時間模型誤差更有影響；RAP 比 DABS 好，但仍沒有超過 RR。此結果不能延伸為「風險模型普遍有效」。
5. 公平性 debt 的 target 由 offered rate 固定比例推導，沒有容量區域保證；長時、異質通道下可能重新造成衝突。BE goodput 與 LL deadline 必須一起看。
6. 額外的 BE 人數條件化歷史 ablation（同樣 12 Mbps、1 s、RngRun 1）使 DABS-batch miss 從預設模型的 2.5% 升到 16.2%，BE goodput 從 42.970 降至 30.931 Mbps；RAP-batch miss 從 6.8% 升到 18.2%，BE goodput 從 38.400 降至 28.656 Mbps。小樣本分層與 policy feedback 可能使預測更不穩定。此設定保留為 `--conditional-history` 可重現 ablation，預設採全域歷史；尚未在保留 run 證實原因。

因此目前支持的是：class-agnostic Queue-Age 的失敗可重現、batch/風險框架可運作且可量測、過大的 BE debt 會造成飢餓。**不支持** DABS/RAP 在既有場景優於 RR，也不支持任何學術新穎性或 AP 可部署性聲明。正式 paired／不確定性實驗與更可信的 action-dependent predictor 是下一步。
