# V6　RhinoCommon API 靜態查核

> 執行日期：2026-12-14（第 4 批）｜程式：`validation/V6_rhinocommon_api/`（`check_api.py`、`check_types_dll.py`；結果在 `out/check_result_RhinoCommon_8.38.json`）
> 查核對象：NuGet 上的 RhinoCommon **8.38.26343.13001**（最新的 Rhino 8 正式版），讀取其中的 API 文件 `RhinoCommon.xml`（18,924 個成員）與 `RhinoCommon.dll` 的中繼資料
> 結論等級：**API 存在：通過**／**↑↓ 按鍵攔截：需實機確認，而且風險比原本評估的高**

## 目的
1. 外掛層計畫用到的 RhinoCommon API，在 Rhino 8 裡是否都存在？
2. ↑↓ 按鍵攔截有哪些可行做法？各有什麼風險？

## 方法
1. 從 api.nuget.org 下載 RhinoCommon 8.38 的套件，解壓出 API 文件，以程式逐項比對 82 個預定使用的 API。
2. 文件中查不到的型別，改用 dnfile 讀 DLL 的中繼資料確認；同時讀出鍵盤事件委派的**實際簽章**。
3. 本項只確認「API 存不存在」，**實際行為一律需要在 Rhino 8 實機確認**。
4. 原計畫要到 GitHub 查 McNeel 官方範例（rhino-developer-samples），但這個雲端環境只被授權存取本專案的 repo，所以這一步沒有做，留到實機階段。

## 結果

### 1. 各類 API 存在與否
| 類別 | 查核項目 | 結果 | 備註 |
|---|---|---|---|
| 選取與拖曳 | `GetObject`、`GetPoint`（`OnMouseMove`、`OnDynamicDraw`、`Constrain`、`SetBasePoint`）、`MouseCallback`（`OnMouseMove`／`Down`／`Up`）、`PickContext.PickFrustumTest` | ✅ 全部存在 | `PickFrustumTest` 有 9 種多載，可以直接拿來做點、線、面的點選判定 |
| Gumball | `GumballObject`、`GumballDisplayConduit`（`PickGumball`、`UpdateGumball`、`TotalTransform`）、`GumballPickResult`、`GumballAppearanceSettings` | ✅ 全部存在 | 型別在 XML 文件中沒有說明，但 DLL 中確實存在。可以自訂 Gumball，並只顯示移動軸 |
| 顯示 | `DisplayConduit`（`PostDrawObjects`、`DrawForeground`、`CalculateBoundingBox`）、`DrawMeshShaded`（可指定材質）、`DisplayMaterial.Transparency`、`DrawLines`、`DrawPoints`、`Draw2dText`、`ViewTable.Redraw` | ✅ 全部存在 | 半透明 mesh、骨架線、控制點、●○○ 位置指示都有對應 API |
| Mesh 寫回 | `MeshVertexList.SetVertex`（5 種多載）、`AddVertices`（Point3d／Point3f）、`Clear`、`Destroy`、`UseDoublePrecisionVertices`、`ComputeNormals`、`RebuildNormals`、`MeshVertexNormalList.SetNormals(Vector3f[])` | ⚠ 存在，但**沒有能直接吃 float 陣列的整批寫入** | 見下方說明 |
| Bake 與文件 | `LayerTable.Add`、`FindByFullPath`、`Layer.ParentLayerId`、`GroupTable.Add`、`ObjectAttributes.AddToGroup`、`SetUserString`、`RhinoDoc.Strings`、`ObjectTable.Hide`／`Show`／`AddMesh`／`Replace`／`Delete`、`UserData`、`ArchivableDictionary` | ✅ 全部存在 | 與 V4 的 .3dm 驗證一致；還有 `UserData` 可以存二進位資料 |
| Undo 與存檔 | `BeginUndoRecord`、`EndUndoRecord`、`AddCustomUndoEvent`、`BeginOpenDocument`、`EndOpenDocument`、`BeginSaveDocument` | ✅ 全部存在 | 「一次放開滑鼠＝一個 Undo 步驟」、「Bake 整批一個 Undo」都有 API 支援 |
| 執行緒與進度 | `RhinoApp.InvokeOnUiThread`、`RhinoApp.Idle`、`StatusBar.ShowProgressMeter`／`UpdateProgressMeter`、`RhinoApp.EscapeKeyPressed` | ✅ 全部存在 | 背景萃取後回到 UI 執行緒、CA 進度條、按 Esc 取消，都有對應 API |
| 鍵盤 | `RhinoApp.KeyboardEvent`、`GetBaseClass.PostCustomMessage`／`AcceptCustomMessage`、`AddOption`、`AcceptNothing`、`AcceptString`、`AcceptNumber`、`ShortcutKeySettings.SetMacro` | ✅ 存在，但有限制 | 見下一節 |

**82 項中有 80 項存在**（其中 5 個型別在 XML 文件中沒有說明，但 DLL 中確實存在；2 項是名稱寫法不同：`ViewTable.Redraw`、屬性 `UseDoublePrecisionVertices`）。另外 2 項（`Rhino.UI.RhinoEtoApp`、`Mesh.CreateFromArrays`）是我推測的名稱，RhinoCommon 裡沒有，不影響計畫。

### 2. 重要發現：↑↓ 攔截比預期困難
1. **`RhinoApp.KeyboardEvent` 只能「聽」，不能「攔」**：從 DLL 讀出的委派簽章是 `void KeyboardHookEvent(int key)`，沒有回傳值，也沒有「已處理」旗標。所以外掛可以知道使用者按了 ↑，但**沒辦法阻止 Rhino 自己對 ↑ 的反應**。
2. **方向鍵在 Rhino 已經有用途**：設定裡有 `RotateReverseKeyboard`、`PanReverseKeyboardAction`，代表方向鍵預設用來**旋轉或平移視圖**。快捷鍵清單 `ShortcutKey` 也只有 `PageUp`／`PageDown`，沒有單獨的 ↑↓，代表方向鍵不能被設定成快捷鍵。
3. **滑鼠滾輪備案不成立**：`MouseCallback` 沒有滾輪事件，所以計劃書的備案「Shift＋滾輪」無法用 RhinoCommon 實作。
4. **最可行的組合**：用 `KeyboardEvent` 偵測 ↑↓，再用 `PostCustomMessage` 通知正在等待輸入的 `MPD` 指令換骨架。但視圖會不會同時跟著旋轉，**必須實機確認**。

### 3. ↑↓ 攔截的候選做法（依實機驗證優先順序）
| 順序 | 做法 | 用到的 API | 風險 |
|---|---|---|---|
| 1 | `KeyboardEvent` 偵測 ↑↓，再用 `PostCustomMessage` 送給進行中的 `GetPoint` | 皆存在 | **高**：無法吃掉按鍵，視圖可能同時旋轉 |
| 2 | `MPD` 執行期間暫時把 PageUp／PageDown 設成「下一種／上一種骨架」，離開時還原 | `ShortcutKeySettings.SetMacro`、`GetMacro` | 中：會暫時改動使用者設定；Rhino 異常關閉時可能沒還原 |
| 3 | 指令列上放可以點的選項「下一種骨架」，可以用滑鼠點，也可以按選項的底線字母 | `AddOption` | **低**：一定可行，但不是按 ↑↓ |
| 4 | Eto 或 Windows 層級的鍵盤攔截 | 不在 RhinoCommon 內 | 高：要用平台專屬程式碼，維護成本高 |

**建議**：開發上**同時實作 3（保底）和 1**，P1 實機驗證 1 是否會讓視圖旋轉；如果會，改用 2，也就是用 PageUp／PageDown。

### 4. Mesh 寫回的發現（呼應 V3）
- `MeshVertexList` 沒有接受 `float[]` 或 numpy 緩衝區的整批寫入方法，只有逐點的 `SetVertex`，或用 `AddVertices(IEnumerable<Point3f>)` 整批加入。
- 從 Python 寫入時，不論哪一種都需要逐點建立 .NET 物件。依 V3 的量測，4 萬頂點的 Python 迴圈約 35 毫秒，超過一格。
- **建議把 P1 預定的「小型 C# 輔助元件」視為必要項目**：它只做一件事，就是接收 `float[]` 後在 C# 內迴圈呼叫 `SetVertex`，不含任何演算法。
- 法向量可以用 `SetNormals(Vector3f[])` 整批設定，也可以呼叫 `ComputeNormals` 交給 Rhino 重算。

## 結論
1. 外掛層計畫用到的 RhinoCommon API **全部存在**，包括自訂 Gumball、DisplayConduit、Undo、背景執行緒、圖層與群組。
2. **↑↓ 攔截是最大的不確定點**：API 只能偵測、不能攔截，方向鍵又已經有旋轉視圖的用途。這一點在 P1 的優先順序應該**排第一**。
3. 從 Python 整批寫入頂點沒有現成方法，**C# 輔助元件應該從「視情況」改成「必要」**。

## 對文件的影響（建議）
- **外掛層開發計劃書 P1**：
  - ↑↓ 驗證改成依上表 1→2→3 的順序。
  - 刪除「Shift＋滾輪」備案，因為 MouseCallback 沒有滾輪事件。
  - 「C# 輔助元件」改為必要項目，工作量很小，約 1～2 天。
- **使用者介面討論稿 v1.0（快捷鍵）**：保留 ↑↓ 為首選；在決策紀錄註明「實機若不可行，改用 PageUp／PageDown，指令列的『下一種骨架』選項永遠可用」。
- **外掛層開發計劃書風險表**：「↑↓ 按鍵接不到」維持高風險，並補上原因：只能偵測、無法攔截，而且與視圖旋轉衝突。

## 限制
- 只確認 API **存在**，沒有執行過，所有行為都需要 Rhino 8 實機確認。
- 查核的是 Windows 用的 net48 版本 API 文件；Rhino 8 的 net7.0 版本應該相同，但沒有逐項比對。
- 沒有查閱 McNeel 官方範例：這個雲端環境只被授權存取本專案的 repo。
