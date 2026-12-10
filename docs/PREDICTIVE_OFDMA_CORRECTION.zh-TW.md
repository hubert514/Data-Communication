# Predictive OFDMA 審查修正與重跑結果

原版 `747783b` 的探索與 5 s 數據留在各自目錄。本次正式重跑使用修正版 `27d97c0`，沿用原本的 ns-3.49、8 STA、4 LL／4 BE、每條 BE flow 12 Mbps、LL deadline 10 ms、每次量測 5 s、200 ms drain 與 seed 1。11 種策略各跑 RngRun 2、3、4，配對比較以 3 個 RngRun 為統計單位。重跑指令見 [重現說明](REPRODUCIBILITY_PREDICTIVE_OFDMA.md)。

## 實作修正

- 實驗續跑核對 ns-3 commit、已套用 patch 指紋、runner、policy、完整設定及原始追蹤檔 SHA256。用同一份 10 ms 資料重跑續跑驗證，原始 metadata 與彙整結果相同。改用 5 ms 時，程式拒絕引用舊資料。
- 有有效的排程計畫時，實際 DL MU 選站限於計畫中的 AID。ns-3 仍檢查 BA、RU 與 TXOP，實際送出集合可能縮減。候選預覽會篩掉過期或不可傳的封包，維持佇列內容與序號。
- RAP 只在形成 DL MU PPDU 後納入成對的服務時間與當次機會間隔。全域歷史與各 BE 人數分組各保留最多 64 筆，至少 8 筆才使用經驗機率。
- BE 債務扣款使用 MAC 確認的 ACK bytes。站台的佇列剛清空或暫時沒有合格封包時，已記錄的債務仍會扣除。

## 修正版的 5 s 量測

下表為每個策略 3 次模擬的平均。LL miss 計入逾期與遺失，分母是所有 LL TX。P95 只計成功收到的 LL 封包。BE goodput 為四條 BE flows 在量測窗內合計收到的應用資料。

| 策略 | LL miss | LL P95 延遲（ms） | BE goodput（Mbps） | BE 服務間隔 P95（ms） |
|---|---:|---:|---:|---:|
| RR、EDF、LL-aware、LL-aware-fairness | 0.00% | 5.555 | 44.823 | 6.347 |
| Queue-Age | 83.85% | 87.991 | 46.685 | 6.917 |
| DABS-greedy | 2.24% | 8.418 | 43.258 | 6.473 |
| DABS-batch、DABS-fair | 1.99% | 8.331 | 43.431 | 6.453 |
| RAP-greedy、RAP-batch、RAP-fair | 0.00% | 5.555 | 44.823 | 6.347 |

- **RAP-batch 與 RR 同分。** 三組 RngRun 的封包事件與 PHY 紀錄在移除 run ID 後逐筆一致。RAP-batch 每組有 1,996 筆 LL head 預測，其中 1,992 筆確實使用經驗機率。原版 RAP-batch 是 5.01% miss 與 40.123 Mbps BE goodput。這次同時修正多個機制，個別貢獻仍待單因素實驗拆解。
- **RAP-batch 在本場景優於 DABS-batch。** 逐組配對後，平均 LL miss 少 1.99 個百分點，LL P95 少 2.775 ms，BE goodput 多 1.392 Mbps。DABS-batch 達到 RR 的 96.9% BE goodput，LL 逾期率和 P95 仍高於 RR。
- **Queue-Age 可說明只依佇列年齡排序的取捨。** 此負載下它的 BE goodput 比 RR 多 1.862 Mbps，LL miss 達 83.85%。加入 BE debt 權重後，DABS-fair 與 DABS-batch、RAP-fair 與 RAP-batch 的四項指標各自相同。

這次只在固定通道、週期性 LL、單一 BE 負載與 3 組配對 RngRun 驗證。簡報可說 RAP-batch 在本場景達到 RR 水準，並改善 DABS-batch 在此場景的取捨。跨負載、突發流量、通道變化、飢餓保證及未實際選用動作的預測準確度仍待驗證。配對區間用於描述這 3 組實驗的變動。

## 驗證與追蹤檔

- 19 項單元測試通過。用 ns-3 另外確認唯讀預覽會略過已過期封包，保留其佇列位置及下一個封包原有的序號。正式矩陣的 33 組皆通過封包、RU 與 scheduler／PHY 一致性驗收。
- 逐筆檢查 36,437 個有效計畫，36,433 個實際站台集合與計畫相同，4 個集合縮減，沒有加入計畫以外站台。追蹤檔另記錄 47 筆沒有合格佇列頭時仍收到 BE ACK 的債務更新。按 BE 人數分組的 RAP 路徑另做了一次 1 s 煙霧測試。
- 用同一套 WSL 工具鏈另外編譯原版 `747783b`，重跑 RR 與 Queue-Age 各 3 組。修正前後的 42 份對照 trace 校驗碼及所有衍生欄位皆一致。與先前保存的歷史 manifest 比對時，有 4 份 Queue-Age scheduler／PHY trace 校驗碼不同，衍生欄位全數一致。兩次比對明細見 [驗證紀錄](../evidence/predictive-ofdma/corrected-five-second/verification.json)。
- 已核對 231 份原始追蹤檔與 33 份 run metadata 的 SHA256。每 run 的指標、平均值、配對差值、來源與核對明細見 [修正版證據](../evidence/predictive-ofdma/corrected-five-second/)。
