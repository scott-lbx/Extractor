# 雲端技術驗證計畫（無 Rhino 環境）

> 目的：在還沒有 Rhino 8 的情況下，先在雲端環境完成能做的技術驗證，降低外掛層開發風險。
> 執行方式：排程每 5 小時執行一批（1～2 項），全部完成後產出總結報告（md＋PDF）。
> 依據文件：`docs/report_src/core_api_spec.html`（核心層 API 介面規格書 v0.2）、`docs/report_src/plugin_dev_plan.html`（外掛層開發計劃書 v0.3）、`docs/05_ui_ux_使用者介面詳細討論.md`（v1.0）。

---

## 0. 每次執行的規則（排程啟動時照做）

1. `cd /home/user/Extractor`，`git fetch origin claude/magical-heisenberg-bpqqa8`，切到該分支並更新到最新（`git merge --ff-only FETCH_HEAD`；若本地沒有分支就 `git checkout -B claude/magical-heisenberg-bpqqa8 FETCH_HEAD`）。
2. 讀下方「進度表」，找出**第一個狀態為「未開始」的批次**，執行該批次的全部項目。
3. **不可修改**：`Extractor/`、`Classifier/`、`prediction results/`、repo 根目錄的研究程式與資料。這些是核心層／研究的內容，只能讀取。
4. 程式碼放 `validation/<項目代號>_<簡稱>/`；結果報告寫 `docs/validation/results/<項目代號>_<簡稱>.md`（繁體中文；用「外掛層」「核心層」描述分工，不寫人名）。圖表存 `docs/validation/results/img/`。
5. 每份結果報告的固定格式：**目的 → 方法 → 結果（數字、表格、圖）→ 結論（通過／有條件通過／需實機確認）→ 對文件的影響（建議修改哪份文件的哪一節）→ 限制**。
6. 安裝套件用 `pip install --user` 或 `uv`；不要改動系統以外的設定。需要網路的步驟只用允許的主機（PyPI、api.nuget.org、github.com 等）。
7. 每項工作以約 1 小時為上限。做不完時，把已完成的部分寫進報告，狀態標「部分完成」並說明缺什麼，**不要卡住**。
8. 更新進度表（狀態、完成日期、結果檔、一句話結論），commit（訊息以 `validation:` 開頭）並 push 到 `claude/magical-heisenberg-bpqqa8`。
9. 用繁體中文向使用者簡短回報本批結果（3～6 行重點＋結果檔路徑）。
10. 若所有 V1～V7 都已「完成」或「部分完成」，執行 **V8 總結報告**，完成後用 `update_trigger` 將排程停用（排程 ID 見文末），並告知使用者。

---

## 1. 進度表

| 批次 | 項目 | 狀態 | 完成日期 | 結果檔 | 一句話結論 |
|---|---|---|---|---|---|
| 第 1 批 | V1 ↑↓ 次數與偏好學習模擬 | 完成 | 2026-12-13 | `results/V1_cycle_presses.md` | 有條件通過：新家具 87% 第一個就對、平均 0.18 次；SL／CA 較弱；建議偏好學習改為「相似形狀優先」 |
| 第 1 批 | V2 相依套件與 Python 3.9 相容性 | 完成 | 2026-12-13 | `results/V2_dependencies.md` | 通過：全部套件有 cp39 Windows wheel，研究程式語法相容；模型檔須用 sklearn 1.6.1 訓練 |
| 第 2 批 | V3 預覽權重運算效能 | 完成 | 2026-12-13 | `results/V3_preview_perf.md` | 通過：最大實際 part 每格約 4 ms；瓶頸在逐點寫回與法向量；建議規格書參考規模改為每 part 1.5 萬、每件家具 25 萬頂點 |
| 第 2 批 | V4 .3dm 存檔結構與狀態大小 | 完成 | 2026-12-13 | `results/V4_3dm_storage.md` | 通過：圖層樹、群組、UserString、取代上次 Bake 皆可行；完整 Binding 太大（大家具 +37 MB），建議只存控制點並延後重新 bind |
| 第 3 批 | V5 替身核心＋API 自動驗收測試 | 完成 | 2026-12-14 | `results/V5_mock_core.md` | 通過：替身核心 278 項全過（Py3.9／3.13）；10 個錯誤核心全被抓到；列出 14 項規格待釐清（圓柱方向、OB 上下、SL 籠子等） |
| 第 4 批 | V6 RhinoCommon API 靜態查核 | 完成 | 2026-12-14 | `results/V6_rhinocommon_api.md` | API 存在：82 項中 80 項存在（缺的 2 項是推測名稱）；鍵盤事件只能偵測、不能攔截，↑↓ 列最高風險；從 Python 整批寫頂點沒有現成方法，C# 輔助元件改為必要 |
| 第 4 批 | V7 點選判定演算法 | 完成 | 2026-12-14 | `results/V7_picking.md` | 有條件通過：判定 < 0.1 ms；椅子 ≥ 95%，櫃子／書櫃整體視角只有 53～84%，需聚焦優先＋縮小容差（6／4.5 px）＋縮放；切換聚焦改點 mesh |
| 第 5 批 | V8 總結報告（md＋PDF） | 完成 | 2026-12-14 | `驗證總結報告.md`、`雲端技術驗證總結報告.pdf` | 4 項通過、2 項有條件通過、V6 的 ↑↓ 需實機確認；列出 28 項文件修改建議與 10 項實機驗證清單 |

---

## 2. 各項規格

### V1 ↑↓ 次數與偏好學習模擬
- **要回答**：極簡介面的前提「第一個骨架就是對的，大部分 part 不用按 ↑↓」是否成立？偏好學習能把按鍵次數降多少？
- **資料**：`prediction results/exp3_rf_probability_routing_no_surface_scores_oof_predictions.csv`（1,641 筆，15 個特徵、`ground_truth`、`group`）；參數見同名 `_summary.json`（RF 500 棵、`max_features=0.5`、class weight M1／OB1／SL3／CA8、CA 機率修正規則的候選門檻）。
- **方法**：
  1. 用相同特徵與參數離線重訓 RF，取得 out-of-fold 機率；做兩種切分：混合 5-fold（與研究相同）與**依家具分組**的 GroupKFold（較接近「新家具」的真實情況）。
  2. 依機率排序（並套用 CA 修正規則；門檻取 summary 中的候選值做內層選擇，或取中間值並註明）得到 ↑↓ 循環順序。
  3. 指標：第一名正確率、**平均按鍵次數**（正確骨架的名次 − 1）、按 0 次／≤1 次的比例；分類別、分切分方式列表。
  4. 偏好學習模擬：依外掛層開發計劃書第 7 節的公式（類別偏好權重 × 相似形狀權重，平滑後正規化），讓模擬使用者依序處理家具（依 group 隨機排序），比較有／無偏好學習的累積按鍵次數；另做一個「使用者有個人偏好」情境（例如板狀件偏好 SL 而非 OB，依 `planarity`、`thickness_norm` 定義一個子集改標註），看學習多快跟上。
- **產出**：`docs/validation/results/V1_cycle_presses.md`＋圖（各類別按鍵次數分布、學習曲線）。
- **注意**：這是離線估計，不是正式模型；正式模型由核心層提供。標註只有單一正解，但實際上可能多種骨架都可接受，報告中需說明此限制。

### V2 相依套件與 Python 3.9 相容性
- **要回答**：核心層可能用到的套件，在 Rhino 8（CPython 3.9、Windows）能否直接安裝？研究程式有沒有 3.10 以上才有的語法？
- **方法**：
  1. `pip download --only-binary=:all: --platform win_amd64 --python-version 3.9 --implementation cp --no-deps -d <tmp>`：逐一檢查 numpy、scipy、scikit-learn、trimesh、joblib、networkx、rtree、shapely、open3d（只記錄，不列為必要），找出各套件**最後一個支援 cp39 win_amd64 的版本**。
  2. 用 `uv` 取得 Python 3.9，建立虛擬環境，安裝上述版本組合，跑 import 與簡單運算（例如 RF 訓練 100 筆、trimesh 建立 box 並算凸包）。
  3. 用 Python 3.9 對 `Extractor/*.py`、`Classifier/*.py` 做 `py_compile`（只編譯、不執行），並以 `ast` 掃描 3.10+ 語法（`match`、`X | Y` 型別註解）與 GPU／視窗相依（`cuda`、`open3d.visualization`、`plt.show`）。
- **產出**：`docs/validation/results/V2_dependencies.md`，含建議給核心層的 `requirements.txt`（鎖版本）與研究程式的相容性清單。

### V3 預覽權重運算效能
- **要回答**：拖曳時 `V = V₀ + W·ΔC`（scipy CSR）在每格 16 ms 預算中占多少？實際資料規模下是否綽綽有餘？
- **方法**：
  1. 頂點數 N ∈ {800, 5,000, 50,000, 200,000}；控制點 K ∈ {8, 12, 16}；每列非零值 ∈ {8, 16}；隨機產生符合規格的 W（每列和為 1）。
  2. 量測：`W @ dC`＋相加、轉成 float32 平坦陣列（模擬寫回前的準備）、法向量重算（trimesh 或 numpy 版本）；各重複 200 次取中位數與 p95。
  3. 對照組：Python 逐點迴圈（模擬「逐點寫回」的成本下限）。
  4. 記憶體：30 個 part 同時保存 W、V₀ 的總量。
  5. 參考 `prediction results/exp0_mesh_complexity_summary.csv` 的實際頂點數（平均約 800；CA 約 5,600），建議規格書第 9 節的「參考規模」應如何修正。
- **產出**：`docs/validation/results/V3_preview_perf.md`＋圖。註明雲端 CPU 與一般筆電的差異，數字只當量級參考；寫回 Rhino Mesh 的時間仍需實機測。

### V4 .3dm 存檔結構與狀態大小
- **要回答**：Bake 的圖層樹、群組、物件屬性做法在 .3dm 資料模型中是否可行？編輯狀態（含序列化的 Binding／預覽權重）存在檔案裡會多大？
- **方法**：
  1. `pip install rhino3dm`；建立 File3dm：圖層樹 `Chair::Edited::skeleton`、一個群組、數個 mesh 與曲線（屬性：名稱、圖層、群組、UserString）、文件字串（DocumentUserText）；寫檔再讀回，逐項比對。
  2. 模擬 F9 序列化：N ∈ {800, 5,000, 50,000} 的 CSR（float32 權重＋int32 索引）＋控制點，壓縮（zlib）與 base64 後的大小；存進 UserString 後檔案大小與讀回正確性。
  3. 比較三種策略：(a) 存完整 Binding；(b) 只存控制點位移，重開時重新 bind；(c) 混合（小 part 存完整、大 part 重 bind）。
- **產出**：`docs/validation/results/V4_3dm_storage.md`。註明 rhino3dm 不等於 Rhino 本體，Undo 行為與圖層 UI 仍需實機。

### V5 替身核心＋API 自動驗收測試
- **要回答**：規格書 v0.2 是否完整、可實作、無矛盾？能否提供一套「核心層交付時直接跑」的自動驗收測試？
- **方法**：
  1. 先完整讀 `docs/report_src/core_api_spec.html`（第 3～12 節）。
  2. 實作替身核心套件 `validation/V5_mock_core/mpd_core_mock/`，提供 F1～F9 全部函式與資料型別（dataclass）、`CoreError` 與錯誤碼。簡化演算法即可：M＝PCA 主軸分段中心線；OB＝外框 8 角（**照規格固定順序**）；SL＝PCA 平面投影的凸包重新取樣 8～12 點；CA＝k-means 球心。預覽權重：OB 三線性（exact）、SL 平面 mean value coordinates＋厚度方向不變、M 沿主軸分段線性、CA 距離反比取最近 k 個並正規化。`deform` 可直接套用 W（替身用）。
  3. 撰寫驗收測試 `validation/V5_mock_core/conformance/`（pytest），**以參數指定受測模組**（預設測替身；之後可改成正式核心 `mpd_core`）。逐條對應規格書 12.2 驗收清單與第 3、4、6、7、8、9 節：import 無副作用（無輸出、無檔案、無視窗）、F1 欄位、Ranking 分數和為 1 且 `order` 含四方法、Proxy 欄位與控制點數量範圍、OB 角點順序、座標不旋轉、W 的五個性質、deform 頂點數與順序、可重現性（seed）、錯誤碼（非法 mesh、不封閉）、F6 進度與取消、F7 單一失敗不影響整批、F8 欄位、F9 往返一致、效能（以 V3 修正後的參考規模）。
  4. 測試合成資料：用 trimesh 產生 box、細長圓柱、薄板、L 形、彎管等形狀（repo 中沒有 obj 檔）。
  5. 記錄實作過程中發現的**規格模糊或矛盾之處**。
- **產出**：程式碼＋`docs/validation/results/V5_mock_core.md`（測試清單、通過情況、規格問題清單、核心層如何使用這套測試）。

### V6 RhinoCommon API 靜態查核
- **要回答**：外掛層計畫用到的 RhinoCommon API 在 Rhino 8 是否存在？↑↓ 按鍵攔截有哪些可能的做法？
- **方法**：
  1. 從 api.nuget.org 取得 RhinoCommon 8.x 最新版的 nupkg（`https://api.nuget.org/v3-flatcontainer/rhinocommon/index.json` 找版本），解壓取得 `RhinoCommon.xml`（API 文件）。
  2. 查核清單（存在與否、簽章、說明）：`Rhino.RhinoApp.KeyboardEvent`；`Rhino.Input.Custom.GetPoint`（`OnMouseMove`、`OnDynamicDraw`、`AcceptNothing`、`AddOption`）、`GetObject`；`Rhino.UI.MouseCallback`；`Rhino.UI.Gumball.*`（`GumballObject`、`GumballDisplayConduit`、`GumballPickResult`）；`Rhino.Display.DisplayConduit`、`DisplayPipeline.DrawMeshShaded`、`DisplayMaterial.Transparency`；`Rhino.Geometry.Collections.MeshVertexList`（整批設定頂點的方法）、`Mesh.Normals.ComputeNormals`；`Rhino.DocObjects.Tables.LayerTable`、`GroupTable`、`ObjectAttributes.SetUserString`；`RhinoDoc.Strings`；`Rhino.DocObjects.Tables.ObjectTable.Hide/Show`；Undo 相關（`RhinoDoc.BeginUndoRecord`／`AddCustomUndoEvent`）。
  3. 在 github.com 的 `mcneel/rhino-developer-samples` 搜尋 Gumball、KeyboardEvent、DisplayConduit 的 Python／C# 範例，列出可參考的檔案。
  4. 整理 ↑↓ 攔截的候選做法與各自的風險，排出實機驗證的優先順序。
- **產出**：`docs/validation/results/V6_rhinocommon_api.md`。結論只能是「API 存在／不存在」，行為一律標「需實機確認」。

### V7 點選判定演算法
- **要回答**：「點控制點／點線段／點盒子的面／點 mesh」的判定邏輯在 30 個 part 的場景中是否可靠、夠快？
- **方法**：
  1. 純 Python＋numpy 實作 `validation/V7_picking/`：給定相機（view、projection、viewport 尺寸），將骨架點、線段、OB 面投影到螢幕；判定優先序：控制點（≤ 8 px）＞ 線段（≤ 6 px）＞ OB 面（點在投影四邊形內且最靠前）＞ mesh（射線與三角形）＞ 空白；聚焦中的 part 在距離相近時優先。
  2. 合成場景：椅子（9 part）、櫃子（20 part）、一件 30 part 以上的家具；多個視角；在每個可點元素附近隨機點擊（含不同像素偏移），統計正確率、歧義率（兩個候選距離差 < 2 px）、每次判定時間。
  3. 測試容差參數（4／6／8 px）的影響，給出建議值。
- **產出**：程式碼＋`docs/validation/results/V7_picking.md`。

### V8 總結報告
- 彙整 V1～V7：每項一句話結論、關鍵數字、結論等級（通過／有條件通過／需實機確認）。
- 「對現有文件的建議修改」清單（例如規格書第 9 節參考規模、開發計劃書 P1 項目與風險表），**只列建議，不直接改那些文件**。
- 「仍需 Rhino 8 實機驗證」清單，依風險排序，作為 P1 的實機測試清單。
- 產出：`docs/validation/驗證總結報告.md`，以及同內容的 PDF `docs/validation/雲端技術驗證總結報告.pdf`（HTML 原始檔放 `docs/report_src/validation_report.html`，樣式沿用 `docs/report_src/plugin_dev_plan.html` 的 CSS；用 `node docs/report_src/make_pdf.js <html 絕對路徑> <pdf 絕對路徑> "雲端技術驗證總結報告"` 輸出；需要中文字型 `fonts-noto-cjk`，沒有就 `apt-get install -y fonts-noto-cjk`）。輸出後以 `pdftoppm` 轉圖檢查版面。
- 用 `SendUserFile` 把 PDF 傳給使用者，然後停用排程。

---

## 3. 排程資訊

- 排程 ID：`trig_01R8Abras11uPr5dayGPkzDE`（排程名稱「雲端技術驗證（每 5 小時一批）」）
- 頻率：每天 UTC 00:45、05:45、10:45、15:45、20:45（約每 5 小時；午夜前後間隔 4 小時）
- 第一批：2026-12-13 10:45 UTC（台灣時間 18:45）
- 預計批次：5 批（第 1～4 批為驗證，第 5 批為總結報告）
- 狀態：2026-12-14 全部完成，排程已停用
