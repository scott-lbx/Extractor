# 技術路線比較與核心 API 需求（給同事）

> 狀態：討論稿（v0.1，2026-12-13）
> **前提變更**：核心邏輯（特徵計算、分類、萃取、變形、重新產生 mesh）**由同事開發和維護，外掛端不能修改**。我只負責 Rhino 外掛（UI／UX、互動、顯示）。
> 因此，`01` 文件決策 1 的建議「用 C# 重寫全部核心」**作廢**，以本文件為準。

---

## 1. 責任分界

| 項目 | 同事（核心） | 我（外掛） |
|---|---|---|
| 15D 特徵計算、RF 分類、CA 修正規則 | ✅ | ❌ 只呼叫 |
| 訓練與提供模型檔 | ✅ | ❌ |
| M／OB／SL／CA 萃取，以及「哪些點是可編輯的控制點」 | ✅ | ❌ |
| 綁定與變形演算法、重新產生 mesh | ✅ | ❌ |
| 把 Rhino Mesh 轉成核心吃的格式 | — | ✅（轉接層） |
| 選取、面板、Gumball、即時預覽顯示、Undo、存檔 | — | ✅ |
| 使用者偏好紀錄與重新排序 | 待討論（建議放外掛端，見 §5.6） | ✅ |
| Python 呼叫的「傳輸層」（只負責收送資料、不含演算法） | — | ✅（不修改核心檔案，只 import 核心） |

**原則**：外掛和核心之間只透過一份**有版本號的 API 合約**溝通。核心內部怎麼改都可以，只要合約不變，外掛就不需要改。

---

## 2. 核心是 Python，這件事決定了路線

核心是 Python，而且依賴 numpy、scipy、trimesh、scikit-learn。外掛要呼叫它，只有兩種方式：

1. **在 Rhino 程序裡直接 import**：只有 Rhino 8 的 CPython 3 做得到。
2. **在 Rhino 外面另開一個 Python 程序，用本機通訊呼叫**：Rhino 7、8 都可以。

Rhino 7 內建的 IronPython 2.7 不能 import numpy、scipy、sklearn，所以不能直接跑核心。

---

## 3. 路線比較

| 路線 | 說明 | 是否符合分工 | 即時預覽 | 安裝與散佈 | 開發與除錯 | 結論 |
|---|---|---|---|---|---|---|
| **R8-Py**：Rhino 8，外掛本身用 Python 3 寫 | 外掛直接 `import` 同事的套件；Script Editor 可以把 Python 專案發佈成 .rhp／Yak | ✅ 完全符合 | 🟡 可行，但每一幀從 numpy 轉成 Rhino Mesh 有成本，要特別處理（§4） | ✅ 最簡單：`# r: numpy, scipy…` 會自動安裝套件 | ✅ 跟同事同語言，直接在 Rhino 裡設中斷點 | **首選（如果能用 Rhino 8）** |
| **R8-C#＋Py**：Rhino 8，外掛用 C#，核心在 Rhino 內的 CPython | C# 透過 Rhino 8 的腳本執行 API 呼叫 Python | ✅ | ✅ C# 負責預覽最快 | 🟡 | ❌ 這組 API 的文件少，跨語言除錯困難，風險高 | 不建議 |
| **R7-Sidecar**：Rhino 7，C# 外掛，加上外部 Python 服務 | 同事的套件包成本機服務（localhost HTTP 或 named pipe），C# 外掛透過 JSON 或二進位格式呼叫 | ✅ 分界最清楚（程序邊界就是 API 邊界） | 🟡 每一幀都走 IPC 太慢，**一定要用權重方案（§4）** | ❌ 每台電腦都要有 Python 環境，或由同事用 PyInstaller 打包成 exe；還要處理服務啟動、關閉、連接埠、防火牆、防毒 | 🟡 兩個程序分開除錯 | **只能用 Rhino 7 時的唯一可行路線** |
| R8-Sidecar | 同上，但在 Rhino 8 | ✅ | 🟡 同上 | ❌ 同上 | 🟡 | 只有在核心套件跟 Rhino 8 內建的 Python 3.9 不相容時才用 |
| R7-C# 重寫核心 | 上一版的建議 | ❌ **違反分工**，而且會有兩份核心各自演化 | ✅ | ✅ | — | **淘汰** |
| R7-IronPython | 直接寫 Rhino 7 腳本 | — | ❌ | — | — | **淘汰**（不能 import numpy） |
| Hops（Grasshopper 呼叫 Python 服務） | Rhino 7、8 都支援 | ✅ | ❌ | 🟡 | 🟡 | 不符合需求（只能在 Grasshopper 裡用，不是 Rhino 外掛的操作方式） |

### 3.1 回答「是不是改用 Rhino 8 比較好？」

**是，在這個分工下 Rhino 8 明顯比較好，但不是「非用不可」。**

- 用 Rhino 8（R8-Py）：外掛直接呼叫同事的 Python。沒有額外服務、安裝簡單、同語言好溝通，Kai 的整合版也已經是用這個模式寫的（雖然還沒在實機上驗證）。
- 堅持 Rhino 7（R7-Sidecar）：做得出來，但要多付這些成本：
  1. 每台電腦都要裝或附帶 Python 執行環境。
  2. 要設計和維護一個本機服務（啟動、關閉、當掉重啟、連接埠衝突）。
  3. 即時預覽的資料要跨程序傳送，同事的 API **必須**提供權重形式的結果（§4）。
  4. 除錯要同時看兩個程序。

### 3.2 選 Rhino 8 時要注意的事

| 注意事項 | 影響 | 要誰處理 |
|---|---|---|
| Rhino 8 內建的 CPython 是 **3.9** 系列 | 同事的程式碼要相容 Python 3.9（例如不能用 `X \| Y` 型別寫法、`match` 語法），套件版本要有 3.9 的 wheel | 同事 |
| Python 套件安裝在 Rhino 的環境裡 | 同事指定的套件版本可能跟其他 Rhino 腳本衝突 | 同事提供 requirements；外掛端安裝 |
| `open3d` 視窗、硬寫路徑、import 時就開始訓練 | 在 Rhino 裡會卡住或出錯 | 同事：核心要做成「純函式、沒有副作用」的套件 |
| 重的運算（CA、大 mesh）在 Rhino 程序裡跑 | 會讓 UI 凍結 | 外掛：放到背景執行；同事：提供可以中斷、可以回報進度的介面 |
| 你的電腦要能裝 Rhino 8 | 授權（實驗室或學校授權） | 你確認 |

---

## 4. 即時預覽怎麼在「不碰核心」的前提下保持流暢

拖曳 Gumball 時，每一幀（16～33 ms）都要更新 mesh。如果每一幀都呼叫核心的 `deform()`：
- 在 Rhino 程序內（R8-Py）：numpy 運算本身很快，但 numpy 陣列轉成 Rhino Mesh 頂點時，如果是逐點迴圈會很慢（5 萬頂點可能要數十毫秒），要用整批記憶體複製的方法。
- 在外部服務（Sidecar）：每一幀都要經過 IPC 加序列化，大約 10～40 ms，很難順。

**建議的 API 設計：權重和最終結果分開**

```
綁定（一次，可以慢）：
  核心 bind(mesh, proxy) → Binding
      Binding 內含「預覽用的線性權重」：稀疏矩陣 W（頂點數 × 控制點數）

拖曳中（每一幀，要快）：
  外掛自己算  V' = V + W · ΔC        ← 只是矩陣乘法，沒有演算法邏輯
  （ΔC = 控制點的位移；外掛用 C# 或 numpy 算都可以）

放開滑鼠或 Bake（正式結果，可以慢一點）：
  核心 deform(binding, new_control_points) → 正式的新 mesh
```

- 這樣外掛只是「套用核心給的權重」，**沒有實作任何研究邏輯**，符合分工。
- 如果某個方法的變形不是線性的（例如 M 沿曲線彎曲時會旋轉），預覽和正式結果會有一點差異；放開滑鼠後以核心結果為準。同事可以在 API 註明每個方法的預覽是不是精確的。
- 這個設計在 R8-Py 和 R7-Sidecar 都適用，所以**就算版本還沒決定，也可以先跟同事約定這一點**。

---

## 5. 給同事的 API 需求清單（不管走哪條路線都需要）

> 以下是「外掛需要什麼」的規格，不限定同事怎麼實作。用虛擬簽名表示，實際的命名由同事決定。
> Kai 的整合版（`obj_to_xyz.py`、`rhino_proxy_router.py`）已經有一部分可以當起點（`extract_proxy`、`recommend`、`route_and_extract`）。

### 5.1 資料格式（雙方共用）

| 物件 | 欄位 | 備註 |
|---|---|---|
| `MeshInput` | `vertices (N×3 float)`、`faces (M×3 int)`、`part_id (str)` | 外掛從 Rhino Mesh 轉過來（四邊面先拆成三角面）。座標**不旋轉**，直接用 Rhino 文件座標 |
| `Proxy` | `method`、`points (K×3)`、`edges`、`roles`、`radii?`、`control_point_indices` | **`control_point_indices` 是新需求**：哪些點可以讓使用者拖曳（例如 M 從 20 點簡化成 6 個控制點） |
| `Ranking` | 四個方法各自的 `score`、`recommended`、`baseline_rf`、`ca_adjusted (bool)` | 外掛用來排序和顯示 |
| `Binding` | `part_id`、`method`、`preview_weights (稀疏)`、`preview_is_exact (bool)`、核心內部狀態（外掛不看內容） | 見 §4 |
| `Error` | `code`、`message`、`part_id` | 錯誤要明確，例如 `NOT_WATERTIGHT`、`DEGENERATE`、`TOO_LARGE`，**不能偷偷改用別的方法** |

### 5.2 函式

| # | 函式（虛擬簽名） | 用途 | 效能期望 | 優先度 |
|---|---|---|---|---|
| F1 | `get_api_version() → str` | 版本相容檢查 | — | P0 |
| F2 | `rank_methods(mesh) → Ranking` | 一次回傳**四個方法的分數**，不只第一名 | 每個 part < 100 ms | P0 |
| F3 | `extract(mesh, method, options?) → Proxy` | 萃取，並標出可拖曳的控制點 | M／OB／SL 每個 part < 200 ms | P0 |
| F4 | `bind(mesh, proxy) → Binding` | 建立綁定，附預覽權重 | 每個 part < 500 ms | P0 |
| F5 | `deform(binding, new_control_points) → MeshOutput` | 放開滑鼠或 Bake 時的正式結果（頂點和面） | < 200 ms | P0 |
| F6 | `extract_async / 進度回報 / 取消` | CA 這類慢的運算 | 不能卡住呼叫端 | P1 |
| F7 | `rank_methods_batch(meshes)` / `extract_batch(...)` | 多個 part 一起處理（減少呼叫次數） | — | P1 |
| F8 | `serialize(binding) / deserialize(...)` | 存檔再開後能繼續編輯 | — | P2 |
| F9 | `describe_methods() → 每個方法的名稱、說明、控制點語意、預覽是否精確` | 讓 UI 顯示說明文字 | — | P1 |

### 5.3 交付物

1. 一個**可以 import 的 Python 套件**：純函式、沒有寫死的路徑、沒有視窗、import 時沒有副作用。
2. **訓練好的模型檔**，加上模型版本和特徵 schema（目前 repo 裡沒有）。
3. `requirements.txt`，鎖定版本（如果走 R8-Py，要相容 Python 3.9）。
4. 範例輸入輸出（幾個 part 的 golden 資料），讓外掛端寫整合測試。
5. API 版本號和變更紀錄。
6. （只有走 R7-Sidecar 時）服務版本：啟動方式、連接埠、健康檢查，或打包好的 exe。

### 5.4 外掛端承諾的事

- 不修改核心檔案；傳輸層（如果有）只做資料轉換。
- 照 schema 傳資料；座標用 Rhino 文件座標。
- 回報問題時附上 part 的 mesh 和 API 版本，方便同事重現。

### 5.5 雙方要先講好的語意

1. **切換方法時，目前的變形怎麼處理**：用變形後的 mesh 重新萃取（建議），還是回到原始 mesh？這會影響核心要不要支援「以變形後的 mesh 當新基底」。
2. **控制點的數量**由誰決定：核心給預設值，外掛可以傳 `options` 調整？
3. **單位**：核心有沒有寫死跟尺寸相關的常數（例如 CA 的 `dilation = 5`）？外掛要不要傳文件單位？

### 5.6 偏好學習放哪一邊？

- **建議放外掛端**：它只是把核心回傳的 `Ranking` 依使用者紀錄重新排序，屬於 UX，不改分類邏輯。
- 如果之後要用累積的紀錄重新訓練模型，那部分是核心的工作，外掛只負責匯出紀錄（格式要事先跟同事約定）。

---

## 6. 建議的決策順序

1. **先確認能不能用 Rhino 8**（授權、你的電腦、同事願不願意相容 Python 3.9）。
   - 可以 → **R8-Py**
   - 不行 → **R7-Sidecar**
2. 不管哪條路線，都**先把 §5 的 API 需求和 §4 的權重方案交給同事討論**，這兩件事跟 Rhino 版本無關。
3. 同事交付 F1～F5 的第一版之前，外掛端可以先用 Kai 的整合版當暫時的替身，開發 UI 和互動，等正式 API 好了再換上。

> `02_development_plan_開發計劃.md` 裡的「C# 移植」相關項目，會在路線確定後改版。
