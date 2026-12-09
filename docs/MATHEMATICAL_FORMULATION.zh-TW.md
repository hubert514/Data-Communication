# DABS／RAP-OFDMA 數學定義

本文件描述**實際程式**的目標函數。這是受期限與 Lyapunov 方法啟發的線上 heuristic；沒有 hard deadline、穩定性或公平性定理。

## 狀態與可觀測性

在 AP 的第 `t` 次下行 MU 決策，候選 `i` 須有 BA agreement、指定 TID 的非空佇列與可窺視的 head MPDU。候選資料包括 AID、LL/BE 類別、queue bytes、head bytes、應用層產生時間 `g_i`、MAC enqueue 時間、原 RR 次序與 airtime credit。LL 的期限為 `d_i=g_i+10 ms`，剩餘 slack `s_i=d_i-now`。`TimestampTag` 在 `OnOffApplication::SendPacket()` 送入 socket 前附加；決策不得從未來 RX 讀取。MAC queue age 與應用層期限不同。

`S` 為最多 `K=4` 個候選 AID 的集合。固定原 ns-3 等尺寸 RU 規則；搜尋只選 STA，不選 RU。8 個皆合格時評估 `C(8,1)+...+C(8,4)=162` 組。超過 12 個候選時依當下 RR 次序截斷搜尋池，這是**有偏的 bounded search**，不是通用 beam search。原始 `TryAddMpdu`、`FinalizeTxVector` 只在最後真正執行路徑調用；搜尋使用無副作用 proxy。

## 預測

冷啟動 batch PPDU 服務時間 proxy（ns）：

`T_hat(S) = clamp(0.5*(120000 + 600*max_i(min(queueBytes_i,max(headBytes_i,4096)))*|S|/4) + 0.5*EWMA_service, 100000, 5500000)`。

其中固定 120 µs、600 ns/byte 是初始工程近似；`EWMA_service` 由**已完成建構的 PPDU TX duration**回饋更新，並非成功應用層交付時間。它包含 PHY data/preamble 的實際時長回饋，但 control/ACK、retry、channel access 與每 STA 相異 MCS 沒有完整 action-specific 模型。後者屬重要模型風險。

`T_defer = T_hat(S) + EWMA_opportunity`；opportunity 為兩次實際排程決策的間隔。DABS 使用 `I[T_hat<=s_i]` 與 `I[T_defer<=s_i]`。**預設**以全域最近至多 64 筆已執行 PPDU duration `x_j` 與機會間隔 `o_j` 使用經驗 CDF：`p_serve=(1/n)Σ I[x_j*T_hat/EWMA_service<=s_i]`，`p_defer=(1/n)Σ I[x_j*T_hat/EWMA_service+o_j<=s_i]`。不足 8 筆回退 DABS。另有 `--conditional-history` ablation：以 batch 中 BE 人數（0–4）分層，分層 EWMA 與該層的 `x_j,o_j` 估計；該層不足 8 筆則回退 DABS。分層版本在探索 run 表現較差，故保留為可重現的研究對照，正式預設不啟用。兩者都只是 action-conditioned 縮放近似；歷史樣本是既有 policy 執行後取得，並非每個未執行組合的真實 counterfactual。

## 效用與 debt

對未逾期 LL、且 `i∈S`，DABS/RAP 加 `5*max(0,p_serve-p_defer)+4*p_serve`。第一項是當次選取相對延後的期限利益；第二項處理兩者都可能達標時的零效用 tie。已逾期 head 不獲得及時交付效用，但**不從佇列刪除**；若選中，加 4 的 recovery service reward，避免永久飢餓。BE 每個入選者加 `0.25*min(queueBytes,1200)/1200`。公平版再加 `0.15*min(Z_i/1200,4)`。每組減 `0.05*T_hat/1 ms`，另加極小 RR 次序 tie-break。所有項皆無量綱；係數是在首輪 smoke 暴露 LL 飢餓後修正的工程設定，**不是**經獨立 calibration 最佳化的通用參數。EDF 與 P1/P2 是相同候選集合上的簡單 LL score baseline，詳見設計文件；其名稱不代表完全復刻未在 PR17 實作的歷史版本。

BE byte debt 更新：`Z_i←clamp(Z_i + min(r_target*Δt,queuedBytes_i) - ACKedBytes_i,0,100000)`。只對有 demand 的 BE 累積，`Δt` 使用實際相鄰機會間隔（上限 1 s），ACKed bytes 是 MAC 端成功 MPDU 回饋。固定 `r_target=0.9*該 BE offered rate`，未證明可行，也未包含完整 capacity admission control；100 KB 上限避免無界增長。服務欠額與實際 BE goodput／gap 必須一起評估。

## 搜尋與執行落差

Batch variant 枚舉集合；greedy variant 逐次加入最高邊際 score 的候選，無正增益時停止。組合的 score 依 PPDU proxy 評估，但 BA/queue/head 資格只在決策前快照。最終 ns-3 原路徑可因 TXOP、RU、A-MPDU、retry 或 acknowledgment 限制改變結果。`predictive.csv` 分別記 planned 與 executed AID、service duration、搜尋數與 runtime；mismatch 應讀取實際 trace，不能假定零。原 RR fill 可能補足未選滿 4 人的批次。
