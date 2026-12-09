# Predictive OFDMA：相關研究與可成立的研究主張

查核日期：2026-12-09。以下只列可查證的原始論文或官方文件；沒有取得全文時明確標示。文獻比較是研究定位，不構成「全球首創」證明。

| 文獻 | 已知方法與證據範圍 | 與本專案的關係 |
|---|---|---|
| Yi-An Tai 等，*LOMAS: Latency-driven OFDMA Scheduling Design in Wi-Fi 6 Networks*，ICNP 2025，DOI [10.1109/ICNP65844.2025.11192340](https://doi.org/10.1109/ICNP65844.2025.11192340) | **僅公開摘要**：商用 Wi-Fi 6 NIC 上的下行低延遲 OFDMA 設計，同時考量效率與公平性；摘要報告移動 LL client 在 20 ms 要求下，多 35.4–78.3% 封包達標，吞吐損失 0.8%。無全文，不能推定其完整演算法或直接比較數字。 | 已涵蓋「DL LL＋公平性」主題；本專案不得宣稱第一個做此題目。可比較明確的 batch counterfactual、風險校準與 ns-3 可重現性。 |
| Mohit Jain 等，*A Deadline-Aware Scheduler for Smart Factory using WiFi 6*，MobiHoc 2024，DOI [10.1145/3641512.3686387](https://doi.org/10.1145/3641512.3686387)，[作者全文](https://faculty.iiitd.ac.in/~arani/assets/pdf/mobihoc24.pdf) | **已讀公開全文**：以上行、週期性、已知 arrival/deadline 的 factory traffic 建模 synchronized RU 批次；證明問題困難，提出 LSDS／LSDSF 近似演算法。論文顯示 EDF 在其設定下可能錯失關鍵封包。 | 支持整組選擇的重要性，但其上行、先知式到達假設與本專案的線上下行設定不同；不能把其近似保證移植到此 heuristic。 |
| L. Tassiulas、A. Ephremides，*Stability Properties of Constrained Queueing Systems and Scheduling Policies for Maximum Throughput in Multihop Radio Networks*，IEEE TAC 1992，[作者機構存檔](https://drum.lib.umd.edu/items/571fda52-aefb-4497-9a2d-69d8c7c907b9) | **已讀摘要**：受共同可啟動服務集合限制的佇列系統，以 MaxWeight 型服務選擇達到吞吐穩定區域。 | 本專案的 BE debt 是相近直覺；802.11ax 非等時決策、TXOP、ACK、流量與風險估計使其定理不能直接適用。 |
| M. J. Neely，*Stochastic Network Optimization with Application to Communication and Queueing Systems*，2010；另見[作者的 drift-plus-penalty 論文](https://ee.usc.edu/stochastic-nets/docs/universal-cdc2010.pdf) | **已讀公開論文相關章節**：以虛擬佇列表示時間平均限制，在明確模型假設下推導效用與穩定性界。 | BE 服務欠額採其啟發；本實作沒有完整隨機漂移上界或容量可行性證明，應稱 Lyapunov-inspired heuristic。 |
| Huasen Wu 等，*Application-Level Scheduling With Probabilistic Deadline Constraints*，IEEE/ACM TON 2016，DOI [10.1109/TNET.2015.2416256](https://doi.org/10.1109/TNET.2015.2416256) | **僅公開摘要／書目**：研究應用層完成時間及期限違反機率限制。 | 機率期限限制並非新概念；本專案可能有價值的是其在 802.11ax DL MU batch 的可觀測線上估計與校準。 |
| Muhammad Inamullah、Bhaskaran Raman、Nadeem Akhtar，*Will My Packet Reach On Time?: Deadline-Based Uplink OFDMA Scheduling in 802.11ax WLANs*，MSWiM 2020，DOI [10.1145/3416010.3423232](https://doi.org/10.1145/3416010.3423232) | **僅可核對書目與公開資訊，未取得全文**：題名直接表明 802.11ax 上行期限排程已有研究；不能推斷其詳細預測器或效能。 | 強化本專案不能聲稱 Wi-Fi 6 中首次做 deadline-aware OFDMA；差異需限縮為下行、實際可觀測風險校準及同一基準上的 batch 比較，且仍待實證。 |
| William Wei-Liang Li 等，*Slow Adaptive OFDMA Systems Through Chance Constrained Programming*，IEEE Transactions on Signal Processing 58(7), 2010，DOI [10.1109/TSP.2010.2046434](https://doi.org/10.1109/TSP.2010.2046434)，[MIT 存檔](https://dspace.mit.edu/entities/publication/ddf51e2a-39f5-4e77-807f-4f8b2a96e71f) | **已核對原始論文存檔摘要**：以機率速率需求的 chance constraints 與安全可解近似設計慢速 OFDMA 子載波配置。 | 證明 risk-aware OFDMA resource allocation 並非新方向；其跨時間尺度的子載波／功率決策與本研究 Wi-Fi 6 AP 逐批 STA 選擇不同，不能套用其保證。 |
| ns-3，[*Wi-Fi Model Design Documentation*](https://www2.nsnam.org/docs/models/html/wifi-design.html) | **已讀官方文件與 pinned ns-3.49 source**：`MultiUserScheduler` 在 AP 取得 TXOP 後選 DL/UL frame exchange；官方 RR 使用 airtime credits，依候選 STA 分配等尺寸 RU。 | 本專案保留原候選可行性、`TryAddMpdu()`、`FinalizeTxVector()`、RU 與 ACK 行為，只改候選順序；不能宣稱完成 joint RU optimization。 |

EDF（最早期限優先）與 Least Slack Time 是標準排程基準；它們不預測下一次 OFDMA 機會或整個 PPDU 批次。MaxWeight、虛擬佇列、機率期限限制與 batch optimization 都有既有研究。可檢驗的**本專案貢獻假說**是：在相同 802.11ax DL 實驗管線中，對選與不選的相對期限風險建模、用 ACK 回饋更新 BE debt、並檢驗整組搜尋相對 Top-K 的代價與效果。這需要與 RR、Queue-Age、EDF、原 P1/P2 公平比較，並報告失敗情境及 prediction calibration，才能成立。

目前**不能成立**的說法：首次提出 deadline-aware Wi-Fi 6 OFDMA、首次使用公平性債務、任何理論期限／穩定性保證、RAP 一定優於 DABS、與 LOMAS 性能直接可比、或適用商用 AP。LOMAS 只取得摘要，若日後取得全文須更新逐項比較。
