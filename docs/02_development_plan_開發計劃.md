# Rhino 7 外掛開發計劃（MPD：Multi-Path Deformation）

> 狀態：規劃稿（v0.1，2026-12-13）。技術決策的理由見 [`01_discussion_目標與技術討論.md`](./01_discussion_目標與技術討論.md)。
> 前提：Rhino 7、Windows、**沒有獨立顯卡**；外掛主體用 C#（RhinoCommon / .NET Framework 4.8），Python 只用在離線訓練和驗證。
>
> ⚠️ **2026-12-13 更新**：核心邏輯由同事負責，外掛不能修改，因此本計劃中「C# 移植特徵、分類、萃取、變形」的項目**暫停**，等 Rhino 版本（R8-Py 或 R7-Sidecar）確定後改版。見 [`03_routes_and_api_技術路線比較與API需求.md`](./03_routes_and_api_技術路線比較與API需求.md)。

---

## 1. 系統架構（概念圖）

```
┌──────────────────────── Rhino 7 外掛（C#, .rhp）────────────────────────┐
│                                                                          │
│  UI 層        Eto 側邊面板（part 清單／方法切換／分數）＋ 指令            │
│               MPD_Extract │ MPD_Edit │ MPD_SwitchMethod │ MPD_Bake        │
│                     │                                                    │
│  互動層       自訂 Gumball ＋ DisplayConduit（即時預覽，不寫入文件）      │
│                     │                                                    │
│  核心層       Features(15D) → Router(RF 推論＋CA 修正＋使用者偏好)        │
│               Extractors: M / OB / SL / CA(CPU)                          │
│               Deformers : CurveSkin / TrilinearFFD / MVC2D / SphereSkin   │
│               PartState（UserData 存檔）、Undo                            │
│                     │                                                    │
│  資料層       router_model.json（離線訓練產出）、history.jsonl（偏好紀錄）│
└──────────────────────────────────────────────────────────────────────────┘
                      ▲ 匯出模型 / golden 測試資料
┌──────────── 離線 Python（研究 repo，CPU 即可）────────────┐
│ 特徵 CSV 產生 → 訓練 RF → 匯出 JSON 樹                    │
│ 用 Kai 版本／原腳本產生 golden 輸出 → 給 C# 單元測試比對   │
└───────────────────────────────────────────────────────────┘
```

---

## 2. 你的電腦目前缺什麼（環境檢查清單）

### 2.1 軟體

| # | 項目 | 用途 | 狀態 |
|---|---|---|---|
| 1 | Rhino 7（確認是最新 SR，記下版本號） | 執行與除錯外掛 | ✅ 已有（請回報 SR 版本） |
| 2 | **Visual Studio 2022 Community** ＋「.NET 桌面開發」工作負載 | 寫與編譯 C# 外掛 | ⬜ 待裝 |
| 3 | **.NET Framework 4.8 Developer Pack** | Rhino 7 外掛的目標框架 | ⬜ 待確認 |
| 4 | **RhinoCommon 7.x NuGet 套件**（專案內引用，不用另外安裝） | Rhino API | ⬜ 建專案時加入 |
| 5 | Rhino 7 專案範本（v7 的 VS 範本；沒有也可以：手動建 net48 類別庫、引用 RhinoCommon、輸出改成 .rhp） | 建立專案 | ⬜ 待確認 |
| 6 | Git（加上 GitHub 帳號權限） | 版本控制 | ⬜ 待確認 |
| 7 | **Python 3.10+**，加上 `numpy scipy trimesh rtree scikit-learn joblib pandas`（`open3d` 可選，只用來看結果） | 離線訓練、產生 golden 資料 | ⬜ 待裝 |
| 8 | （可選）Math.NET Numerics、MIConvexHull（NuGet） | 線性代數、3D 凸包 | 建專案時再決定 |

### 2.2 資料與程式資產

| # | 項目 | 在哪裡 | 狀態 |
|---|---|---|---|
| 1 | 訓練用的 OBJ（1641 個 part） | Drive：`Multi-Path Deformation/obj_files` | ⬜ 下載到本機（不要 commit 進 repo，`.gitignore` 已排除） |
| 2 | 標籤 `labels_extension.csv` | repo 根目錄 | ✅ |
| 3 | **可部署的 RF 模型** | **不存在** | ⬜ P0 要產出 |
| 4 | 15 維特徵 CSV | **不存在**（exp3 是在記憶體裡算完就丟） | ⬜ P0 要產出 |
| 5 | CA 原版缺的 `utils.py` | 不在 repo | ⬜ 跟竣毅要（只有對照原版 CA 時才需要） |
| 6 | 測試場景 .3dm：2～3 件已分割的家具（各自包含 M／OB／SL／CA 類部件） | 要自己準備 | ⬜ |
| 7 | Kai 的參考實作 `obj_to_xyz.py`、`rhino_proxy_router.py` | Drive | ✅ 當作規格和 golden 來源 |

### 2.3 硬體

- 沒有顯卡 → 原版 CA（CUDA）不能用 → **CA 走 CPU 版**（已納入計劃）。
- 請回報：CPU 型號和核心數、記憶體大小。這會影響平行化的策略和高面數 mesh 的對策。

---

## 3. 開發階段

> 時程是以一人、兼職的速度估計，給個量級參考就好；P1 做完後會依實測結果重新估計。

### P0｜環境與資料準備（約 1 週）
- [ ] 完成 2.1、2.2 的安裝和下載。
- [ ] 統計 OBJ 的頂點和面數分布（決定效能策略）。
- [ ] 在 Python 寫「特徵匯出」工具：照 exp3 的 `compute_features` 規格，對所有 part 輸出 15D CSV（含 name、label、group）。
- [ ] 訓練正式 RF。**除了原本的 mixed CV，另外做 group CV（按家具分組）**，評估對新家具的實際表現。
- [ ] 把模型匯出成 `router_model.json`（樹的節點陣列、特徵順序、類別順序、CA 門檻與 margin、schema 版本）。
- [ ] 用 Python 對大約 30 個代表性 part 產生 golden 資料：特徵、機率、M／OB／SL 的點。
- **完成標準**：有模型 JSON、golden 資料夾，以及一份描述 mesh 規模的簡短報告。

### P1｜技術驗證 Spike（約 2 週）—— 先處理最大的未知
- [ ] Rhino 7 Hello 外掛：可以載入、有一個指令、有一個 Eto 面板。
- [ ] **Spike A：自訂 Gumball 加 conduit 即時預覽** —— 拖一個點的同時，畫面上的 mesh 用簡單的平移權重跟著變形。量測 fps。
- [ ] **Spike B：OB 的三線性 FFD** 從頭到尾跑一次（最簡單的方法）：選一個 part → 8 角點 → 拖曳 → 預覽 → 放開寫入 → Undo。
- [ ] 驗證 RhinoCommon 7 有沒有需要的 API（3D 凸包、`Mesh.IsPointInside`、RTree、Gumball 相關類別）。
- **完成標準**：在你的電腦上，對實際大小的 part 拖曳預覽達到 ≥ 30 fps。沒達到就先處理效能策略（代理 mesh），再往下做。

### P2｜MVP：三種方法加完整流程（約 4～5 週）
- [ ] C# 移植：15D 特徵、RF 推論、CA 修正 → 跟 golden 比對（容許誤差另外定）。
- [ ] C# 移植：M、OB、SL 萃取，加上控制點簡化（M 4～8 點、SL 8～12 點）→ 跟 golden 比對。
- [ ] 變形器：M（沿曲線 skinning）、OB（FFD）、SL（2D MVC）。
- [ ] 指令與 UI：
  - `MPD_Extract`：多選 → 分類 → 萃取 → 依方法上色。
  - 面板：part 清單、方法分數、切換方法。
  - `MPD_Edit`：Gumball 編輯加即時預覽。
  - `MPD_Bake`：產生新 mesh，放到新圖層。
- [ ] 切換方法的語意：先烘焙目前的變形，再用新方法重新萃取。
- [ ] Undo／Redo 完整支援。
- **完成標準**：一張已分割的椅子，從框選到 Bake 全程可以操作，拖曳流暢，結果可以 Undo。

### P3｜CA（CPU 版）（約 2～3 週）
- [ ] CPU 版 CA 萃取：內部點採樣（RTree 加 inside 判斷）、coverage 加 greedy；背景執行緒、進度提示、可以取消。
- [ ] CA 變形器：以球心為骨點的 skinning，半徑改成縮放把手（可選）。
- [ ] 跟 Kai 的 CPU 預覽版或原版 CA 的輸出做視覺比對。
- **完成標準**：CA 類部件可以完成編輯流程，萃取時 UI 不會凍結。

### P4｜UX 打磨與存檔（約 2 週）
- [ ] 方法的配色和圖示、hover 時顯示分數、控制點大小隨視圖縮放。
- [ ] 快捷鍵（例如 Tab 循環切換方法、Esc 取消這次拖曳）。
- [ ] 狀態存進 UserData：存檔再開之後還能繼續編輯。
- [ ] 錯誤處理：非封閉 mesh、退化 mesh、太大的 mesh 都要給清楚的提示，**不能偷偷改用別的方法**。

### P5｜加分 B：偏好學習（約 1～2 週）
- [ ] 紀錄格式（建議跟使用者實驗的紀錄格式共用）。
- [ ] 第一版：類別先驗重新加權；第二版：kNN 相似形狀加權。
- [ ] 面板顯示調整原因，加上「重置偏好」按鈕。

### P6｜封裝與測試（約 1 週）
- [ ] 打包成 Yak 套件或 .rhi 安裝檔。
- [ ] 安裝說明、操作 GIF。
- [ ] 小規模使用者測試，收集回饋並調整優先順序。

### 之後再評估
- 部件之間的接合連動（匯入時偵測接觸點，記錄接合關係，編輯時傳播位移）。
- 從骨架重建 NURBS／B-Rep（得崙論文的路線）。
- Rhino 8 版本（屆時可以評估 .NET 7 和 CPython 的重用）。

---

## 4. 驗證與品質

| 類型 | 做法 |
|---|---|
| 演算法一致性 | C# 單元測試讀 golden 資料：特徵誤差 < 1e-6（相對）；分類結果完全一致；萃取的點用集合距離比較 |
| 效能 | 內建計時，在 Rhino 指令列印出每個階段的毫秒數；固定一組 benchmark 場景 |
| 互動 | 每個階段結束後錄一段操作影片，留作紀錄 |
| 回歸 | 每次更新模型 JSON 都要重跑 golden 測試 |

---

## 5. 建議的 repo 結構（之後真的寫程式時）

```
Extractor/                 ← 原研究程式（不改動，或只做最小修改）
Classifier/
docs/                      ← 本次的討論與計劃
tools/python/              ← P0：特徵匯出、訓練、模型匯出、golden 產生
plugin/MPD.Rhino7/         ← C# 外掛
  Core/ (Features, Router, Extractors, Deformers)
  UI/   (Panel, Commands, Gumball, Conduits)
  Tests/ (golden 比對)
```

---

## 6. 下一步（等你確認）

1. 回覆討論文件第 5 節的 8 個問題。
2. 依第 2 節完成環境安裝，回報 Rhino 7 的 SR 版本、CPU、記憶體。
3. 確認後從 **P0** 開始。第一個實作項目建議是「15D 特徵匯出加正式 RF 訓練」，這部分在雲端也能先做好。
