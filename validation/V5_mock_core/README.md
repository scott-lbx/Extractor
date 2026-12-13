# V5　替身核心＋核心層 API 自動驗收測試

依據：《核心層 API 介面規格書》v0.2（`docs/report_src/core_api_spec.html`）

| 資料夾 | 內容 | 給誰用 |
|---|---|---|
| `mpd_core_mock/` | 替身核心：F1～F9 全部函式、資料型別、`CoreError`。演算法是簡化版，**不是研究演算法** | 外掛層：正式核心交付前，用它開發介面 |
| `conformance/` | 自動驗收測試（pytest，278 項），逐條對應規格書 12.2 驗收清單與第 3、4、6～10 節 | 核心層：交付前自行執行；外掛層：驗收時執行 |
| `mutants/` | 10 個「故意違反規格」的核心，用來證明驗收測試抓得到錯 | 驗收測試的維護者 |

## 執行方式（Python 3.9 以上；需要 numpy、scipy、trimesh、pytest）

```bash
# 測替身核心（預設）
python -m pytest validation/V5_mock_core/conformance -q

# 測正式核心：模組名稱用 --core 指定（或設定環境變數 MPD_CORE_MODULE）
python -m pytest validation/V5_mock_core/conformance -q --core mpd_core

# 只跑效能項目（規格書第 9 節）
python -m pytest validation/V5_mock_core/conformance -q -m perf
```

正式核心只要把套件放在 Python 路徑上（例如 `pip install -e .`），**不需要修改任何測試程式**。
測試只使用規格書定義的欄位名稱；若正式核心沒有提供 `MeshInput` 類別，測試會用自己的同名資料類別傳入。
