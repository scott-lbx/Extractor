# V2　相依套件與 Python 3.9 相容性

> 執行日期：2026-12-13（第 1 批）｜程式：`validation/V2_dependencies/`（`smoke_test.py`、`scan_research_code.py`、`scan_result.json`、`requirements_core_py39.txt`）
> 結論等級：**通過**（Windows 實機安裝仍需在 Rhino 8 上確認一次）

## 目的
1. 核心層可能用到的套件，在 Rhino 8 內建的 CPython 3.9（Windows x64）上能不能直接安裝？
2. 研究程式有沒有 Python 3.10 以上才有的語法？
3. 研究程式還有哪些地方需要核心層在包成 API 時處理？

## 方法
1. 用 `pip download --only-binary=:all: --platform win_amd64 --python-version 3.9` 逐一查詢，找出每個套件**最後一個有 cp39／Windows x64 現成安裝檔（wheel）的版本**。只接受現成安裝檔，不接受需要編譯的原始碼。
2. 用 `uv` 建立 Python 3.9.25 環境，安裝這組版本。跑一個小型冒煙測試：
   - 訓練 RF（參數與研究程式 exp3 相同）並輸出機率。
   - 用 trimesh 建立盒子，計算凸包和最小外框盒。
   - 計算 CSR 稀疏矩陣乘法，也就是預覽權重的運算。
   - 用 joblib 存檔後讀回，結果一致。
3. 用 Python 3.9 的語法解析器，掃描 `Extractor/`、`Classifier/` 和根目錄的全部 15 支 .py。只解析、編譯，不執行。同時掃描 GPU、視窗、寫死路徑等關鍵字。

## 結果

### 1. 套件版本（cp39、Windows x64 都有現成安裝檔）
| 套件 | 最新可用版本 | 用途 | 外掛執行時需要 |
|---|---|---|---|
| numpy | 2.0.2 | 全部 | ✅ |
| scipy | 1.13.1 | 凸包、稀疏矩陣、KD-tree | ✅ |
| scikit-learn | 1.6.1 | RF 分類、PCA | ✅ |
| joblib / threadpoolctl | 1.5.3 / 3.7.0 | 模型存取（sklearn 相依） | ✅ |
| trimesh | 4.12.2 | mesh 處理 | ✅ |
| networkx | 3.2.1 | trimesh 的選用相依 | 視核心層需要 |
| shapely | 2.0.7 | 平面輪廓（SL） | 視核心層需要 |
| rtree | 1.4.1 | 空間索引（trimesh 選用） | 視核心層需要 |
| pandas | 2.3.3 | 研究程式讀寫 CSV | ❌ 只在離線使用 |
| alphashape | 1.3.1 | 3D_mesh_IOU.py | ❌ 只在離線使用 |
| matplotlib | 3.9.4 | 畫圖 | ❌ 只在離線使用 |
| open3d | 0.19.0 | **只用於開視窗顯示** | ❌ 外掛中禁止開視窗 |
| torch | 2.8.0（CPU） | CA 原版流程 | ⚠ 見下方 |
| tqdm | 4.70.1 | 進度條 | ❌ 改用 F6 進度回報 |

**冒煙測試**：在 Python 3.9.25 上全部通過，耗時 0.09 秒（以 `python validation/V2_dependencies/smoke_test.py` 執行）。

建議給核心層的鎖版本清單：`validation/V2_dependencies/requirements_core_py39.txt`。

### 2. 研究程式的語法相容性
**全部 15 支程式都能用 Python 3.9 解析和編譯**，沒有 `match`、`X | Y` 型別註解等 3.10 以上的語法。

### 3. 包成 API 時要處理的地方（只是記錄，研究程式沒有修改）
| 程式 | 發現 | 對應規格書條文 |
|---|---|---|
| `Extractor/Skeleton_A_0412.py`（M） | 開 Open3D 視窗 4 處；輸出前固定繞 X 軸轉 90°（第 75–81 行）；41 行程式寫在模組最上層 | 不開視窗、不旋轉座標、import 時不能有副作用 |
| `Extractor/Surface_OB_0412.py`（OB） | 開視窗 2 處；固定轉 90°（第 152 行）；寫死路徑 1 處 | 同上；不寫死路徑 |
| `Extractor/Surface_SL_0412.py`（SL） | 開視窗 2 處；固定轉 90°（第 93 行） | 同上 |
| `Extractor/Skeleton_CA_0412.py`（CA） | 使用 CUDA 8 處；`import utils`，但 `utils` 不在 repo 裡；`dilation = 5` 寫死；讀取 `./input/` 相對路徑 | CPU 版、不寫死參數與路徑 |
| `Classifier/exp3_…py`（正式分類器） | 80 行程式寫在模組最上層，import 就會開始訓練；沒有存模型 | 需提供 `rank_methods` 函式與已訓練的模型檔 |
| `Classifier/Classify_Pro.py` | 使用 torch 與 CUDA | 不在正式流程中 |

## 結論
1. **Rhino 8 的 Python 3.9 環境可以裝得起核心層需要的全部套件**，而且都有現成安裝檔，不必在使用者電腦上編譯。
2. 研究程式**語法上沒有相容問題**。需要調整的是結構，例如寫在模組最上層的程式、視窗、旋轉、路徑、CUDA，這些已經寫在規格書第 1 節的 6 條原則中，本次只是用程式找出具體位置。
3. 一個新發現的注意事項：**RF 模型檔和 scikit-learn 的版本要一致**。用不同版本的 sklearn 存檔和讀檔，可能出現警告甚至結果不同，所以核心層交付的模型檔必須用鎖定的 1.6.1 訓練。

## 對文件的影響（建議）
- **核心層 API 介面規格書第 10 節（執行環境）**：附上這份鎖版本清單；加一條「模型檔必須用與執行環境相同的 scikit-learn 版本訓練，F1 `get_api_info` 回傳中應包含 sklearn 版本」。
- **核心層 API 介面規格書第 12 節（交付物）**：在 `requirements.txt` 項目註明 numpy 2.0.2、scipy 1.13.1、scikit-learn 1.6.1 是 cp39 的上限版本。
- **CA 的 CPU 版**：如果核心層打算沿用 torch 的 CPU 版，安裝檔約 200 MB，會讓外掛套件變大很多。建議改用 numpy／scipy 實作，或另外確認這個大小可以接受。

## 限制
- 冒煙測試是在 **Linux** 的 Python 3.9 上跑的；Windows 版只確認了安裝檔存在，沒有實際安裝。
- Rhino 8 的 Python 套件安裝機制（`# r:` 註解或 `pip` 指令）和實際行為，例如能不能裝 numpy 2.x、和 Rhino 內建套件會不會衝突，**需在 Rhino 8 實機確認**。
- 掃描使用關鍵字比對，可能有漏網或誤判，具體行號仍以閱讀原始碼為準。
