# Predictive OFDMA 實作設計

研究問題：在同一個 802.11ax 下行 OFDMA 環境中，預測「現在服務相對於延後」的期限利益，是否能改善 LL deadline reliability，同時保留 BE throughput、公平性及運算成本？DABS 用確定性時間門檻；RAP 預設用全域最近 64 次已觀測 PPDU／機會間隔的經驗分布，另有按 batch BE 人數分層的可重現 ablation。兩者共用 state、debt、選組與原 ns-3 執行路徑。

```text
OnOff application TimestampTag → AP MAC queue / BA / head MPDU
                                  → Candidate snapshot
                                  → deterministic or empirical-CDF predictor
                                  → BE ACK debt → greedy or batch search
                                  → original ns-3 TryAddMpdu / FinalizeTxVector
                                  → PHY + application RX trace / ACK feedback
```

程式入口：`scheduler/predictive-policy.h` 是可獨立編譯的純 C++ 決策模型；`patches/004-predictive-ofdma.patch` 將同一 header 加到 pinned ns-3.49，並改 `RrMultiUserScheduler::ApplyPredictivePriority()`、`ComputeDlMuInfo()`、`OnOffApplication::SendPacket()` 與 `scratch/wifi-ofdma-mixed-traffic.cc`。`scripts/mixed_traffic_checkpoint.py` 啟動／驗證；`scripts/predictive_analysis.py` 從原始封包、scheduler、PHY trace 重算指標；`scripts/predictive_matrix.py` 執行 paired matrix。

決策流程：先依原 RR list 逐 STA 找首個有 BA agreement 且非空的 TID head；若 LL 缺少應用時間標籤，保留原排序並記錄。更新已實現機會間隔與 BE debt；選定 policy，枚舉或 greedy 評估候選；只調整 STA list 順序，原 ns-3 執行可行性檢查、RU assignment、ACK、retry 與 aggregation 保留。planned/executed、決策 runtime、fallback、預測服務時間輸出為 raw trace。RU 分配沒有 joint optimization。

Policy 對照：`rr` 原版；`queue-age` PR17 class-agnostic 年齡排序；`edf` 依 LL 絕對期限加分、其餘 RR fill；`ll-aware` 使用 LL packet age 優先分數；`ll-aware-fairness` 加共用 BE debt；`dabs-greedy/batch/fair` 用確定性期限利益；`rap-greedy/batch/fair` 用經驗概率期限利益。P1/P2 為本研究可執行的簡化 LL-aware 對照，**不是**原專題未入版程式碼的精確復刻。所有 policy 使用同一 8 STA、4 LL/4 BE、AC_BE、固定 MCS5、20 MHz、K=4 的 runner。

應用封包生成時間由 tag 傳入 scheduler；`packet-events.csv` 的 TX/RX 使用 SeqTsSizeHeader 獨立核對 end-to-end delay。Tag 本身不作 on-air header。MPDU/A-MPDU 可能與多個應用封包對應，因此校準只使用 `aid+generation` 精確對得上原始 TX/RX 的已執行 LL head；未選 counterfactual 沒有 outcome。MAC ACKed bytes 只用於 debt，不把 schedule 當作成功交付。資料及模型邊界詳見數學文件。
