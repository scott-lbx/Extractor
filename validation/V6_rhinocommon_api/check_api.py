"""V6: static check that the RhinoCommon APIs the plugin layer plans to use exist in RhinoCommon 8.x.
Usage: python check_api.py <RhinoCommon.xml> [<RhinoCommon.dll>]  -> prints JSON. Existence only; behaviour needs Rhino."""
import json, re, sys
import xml.etree.ElementTree as ET

CHECKS = [
    # (group, member-name prefix in XML doc id, purpose)
    ("鍵盤", "E:Rhino.RhinoApp.KeyboardEvent", "全域鍵盤事件（↑↓ 攔截候選 A）"),
    ("鍵盤", "T:Rhino.RhinoApp.KeyboardHookEvent", "KeyboardEvent 的委派型別"),
    ("鍵盤", "M:Rhino.Input.Custom.GetBaseClass.AcceptCustomMessage", "Get 指令接受自訂訊息（候選 B）"),
    ("鍵盤", "M:Rhino.Input.Custom.GetBaseClass.PostCustomMessage", "從事件送訊息給進行中的 Get"),
    ("鍵盤", "M:Rhino.Input.Custom.GetBaseClass.AddOption", "指令列選項（候選 C：可點的「下一種骨架」）"),
    ("鍵盤", "M:Rhino.Input.Custom.GetBaseClass.AcceptNothing", "Enter 完成"),
    ("鍵盤", "M:Rhino.Input.Custom.GetBaseClass.AcceptString", "接受鍵入字串（候選 D）"),
    ("鍵盤", "M:Rhino.Input.Custom.GetBaseClass.AcceptNumber", "接受數字輸入"),
    ("鍵盤", "M:Rhino.UI.RhinoEtoApp", "Eto 主視窗相關（候選 E：Eto 層級攔截）"),
    ("選取與拖曳", "T:Rhino.Input.Custom.GetPoint", "自訂拖曳指令"),
    ("選取與拖曳", "M:Rhino.Input.Custom.GetPoint.OnMouseMove", "拖曳中逐格事件"),
    ("選取與拖曳", "M:Rhino.Input.Custom.GetPoint.OnDynamicDraw", "拖曳中繪製預覽"),
    ("選取與拖曳", "E:Rhino.Input.Custom.GetPoint.MouseMove", "拖曳事件（事件版）"),
    ("選取與拖曳", "E:Rhino.Input.Custom.GetPoint.DynamicDraw", "預覽繪製（事件版）"),
    ("選取與拖曳", "M:Rhino.Input.Custom.GetPoint.SetBasePoint", "拖曳基準點"),
    ("選取與拖曳", "M:Rhino.Input.Custom.GetPoint.Constrain", "鎖軸／平面約束"),
    ("選取與拖曳", "T:Rhino.Input.Custom.GetObject", "框選 parts"),
    ("選取與拖曳", "P:Rhino.Input.Custom.GetObject.GeometryFilter", "只選 mesh"),
    ("選取與拖曳", "T:Rhino.UI.MouseCallback", "全域滑鼠事件（hover 高亮）"),
    ("選取與拖曳", "M:Rhino.UI.MouseCallback.OnMouseMove", "hover"),
    ("選取與拖曳", "M:Rhino.UI.MouseCallback.OnMouseDown", "點選"),
    ("選取與拖曳", "T:Rhino.Input.Custom.PickContext", "Rhino 內建點選判定"),
    ("選取與拖曳", "M:Rhino.Input.Custom.PickContext.PickFrustumTest", "點／線／面的點選測試"),
    ("Gumball", "T:Rhino.UI.Gumball.GumballObject", "Gumball 本體"),
    ("Gumball", "T:Rhino.UI.Gumball.GumballDisplayConduit", "Gumball 顯示與拖曳"),
    ("Gumball", "M:Rhino.UI.Gumball.GumballDisplayConduit.PickGumball", "點到 Gumball 的哪一軸"),
    ("Gumball", "M:Rhino.UI.Gumball.GumballDisplayConduit.UpdateGumball", "拖曳中更新"),
    ("Gumball", "P:Rhino.UI.Gumball.GumballDisplayConduit.TotalTransform", "拖曳累積的變換"),
    ("Gumball", "T:Rhino.UI.Gumball.GumballPickResult", "點選結果"),
    ("Gumball", "T:Rhino.UI.Gumball.GumballAppearanceSettings", "外觀（只顯示移動軸）"),
    ("顯示", "T:Rhino.Display.DisplayConduit", "自訂顯示（骨架線、半透明 mesh）"),
    ("顯示", "M:Rhino.Display.DisplayConduit.CalculateBoundingBox", "顯示範圍"),
    ("顯示", "M:Rhino.Display.DisplayConduit.PostDrawObjects", "在物件後繪製"),
    ("顯示", "M:Rhino.Display.DisplayConduit.DrawForeground", "前景繪製（控制點、●○○）"),
    ("顯示", "M:Rhino.Display.DisplayPipeline.DrawMeshShaded", "畫半透明 mesh"),
    ("顯示", "M:Rhino.Display.DisplayPipeline.DrawLines", "整批畫骨架線"),
    ("顯示", "M:Rhino.Display.DisplayPipeline.DrawPoints", "整批畫控制點"),
    ("顯示", "M:Rhino.Display.DisplayPipeline.Draw2dText", "畫 ●○○ 位置指示"),
    ("顯示", "P:Rhino.Display.DisplayMaterial.Transparency", "透明度"),
    ("顯示", "T:Rhino.Display.CustomDisplay", "簡易自訂顯示"),
    ("顯示", "M:Rhino.RhinoDoc.Views.Redraw", "重繪"),
    ("顯示", "T:Rhino.Display.DisplayBitmap", "（備用）"),
    ("Mesh 寫回", "M:Rhino.Geometry.Collections.MeshVertexList.SetVertex", "逐點設定頂點"),
    ("Mesh 寫回", "M:Rhino.Geometry.Collections.MeshVertexList.AddVertices", "整批加入頂點"),
    ("Mesh 寫回", "M:Rhino.Geometry.Collections.MeshVertexList.ToFloatArray", "整批讀出 float 陣列"),
    ("Mesh 寫回", "M:Rhino.Geometry.Collections.MeshVertexList.ToPoint3dArray", "整批讀出"),
    ("Mesh 寫回", "M:Rhino.Geometry.Collections.MeshVertexList.UseDoublePrecisionVertices", "雙精度頂點"),
    ("Mesh 寫回", "M:Rhino.Geometry.Collections.MeshVertexList.Destroy", "清空頂點（整批替換用）"),
    ("Mesh 寫回", "M:Rhino.Geometry.Collections.MeshVertexList.Clear", "清空頂點"),
    ("Mesh 寫回", "M:Rhino.Geometry.Mesh.CreateFromArrays", "整批從陣列建立 mesh（若存在）"),
    ("Mesh 寫回", "M:Rhino.Geometry.Collections.MeshVertexNormalList.ComputeNormals", "重算法向量"),
    ("Mesh 寫回", "M:Rhino.Geometry.Mesh.RebuildNormals", "重建法向量"),
    ("Mesh 寫回", "M:Rhino.Geometry.Collections.MeshFaceList.AddFaces", "整批加入面"),
    ("Mesh 寫回", "M:Rhino.Runtime.InteropWrappers", "原生陣列包裝"),
    ("Bake／文件", "T:Rhino.DocObjects.Tables.LayerTable", "圖層"),
    ("Bake／文件", "M:Rhino.DocObjects.Tables.LayerTable.Add", "新增圖層"),
    ("Bake／文件", "M:Rhino.DocObjects.Tables.LayerTable.FindByFullPath", "依完整路徑找圖層"),
    ("Bake／文件", "P:Rhino.DocObjects.Layer.ParentLayerId", "子圖層"),
    ("Bake／文件", "T:Rhino.DocObjects.Tables.GroupTable", "群組"),
    ("Bake／文件", "M:Rhino.DocObjects.Tables.GroupTable.Add", "新增群組"),
    ("Bake／文件", "M:Rhino.DocObjects.ObjectAttributes.AddToGroup", "物件加入群組"),
    ("Bake／文件", "M:Rhino.DocObjects.ObjectAttributes.SetUserString", "物件 UserString"),
    ("Bake／文件", "M:Rhino.Collections.ArchivableDictionary", "二進位 UserData 容器"),
    ("Bake／文件", "T:Rhino.DocObjects.Custom.UserData", "自訂 UserData（二進位存檔）"),
    ("Bake／文件", "P:Rhino.RhinoDoc.Strings", "文件字串（DocumentUserText）"),
    ("Bake／文件", "M:Rhino.DocObjects.Tables.StringTable.SetString", "設定文件字串"),
    ("Bake／文件", "M:Rhino.DocObjects.Tables.ObjectTable.Hide", "隱藏原始 part"),
    ("Bake／文件", "M:Rhino.DocObjects.Tables.ObjectTable.Show", "顯示原始 part"),
    ("Bake／文件", "M:Rhino.DocObjects.Tables.ObjectTable.AddMesh", "Bake mesh"),
    ("Bake／文件", "M:Rhino.DocObjects.Tables.ObjectTable.Replace", "取代物件幾何"),
    ("Bake／文件", "M:Rhino.DocObjects.Tables.ObjectTable.Delete", "刪除上次 Bake"),
    ("Undo", "M:Rhino.RhinoDoc.BeginUndoRecord", "開始一個 Undo 步驟"),
    ("Undo", "M:Rhino.RhinoDoc.EndUndoRecord", "結束 Undo 步驟"),
    ("Undo", "M:Rhino.RhinoDoc.AddCustomUndoEvent", "自訂 Undo（外掛狀態）"),
    ("Undo", "E:Rhino.RhinoDoc.BeginOpenDocument", "開檔事件（還原編輯狀態）"),
    ("Undo", "E:Rhino.RhinoDoc.EndOpenDocument", "開檔完成"),
    ("Undo", "E:Rhino.RhinoDoc.BeginSaveDocument", "存檔事件（寫入編輯狀態）"),
    ("執行緒", "M:Rhino.RhinoApp.InvokeOnUiThread", "背景萃取完成後回到 UI 執行緒"),
    ("執行緒", "E:Rhino.RhinoApp.Idle", "閒置時處理背景結果"),
    ("執行緒", "M:Rhino.UI.StatusBar.UpdateProgressMeter", "狀態列進度條（CA）"),
    ("執行緒", "M:Rhino.UI.StatusBar.ShowProgressMeter", "顯示進度條"),
    ("執行緒", "E:Rhino.RhinoApp.EscapeKeyPressed", "Esc 取消長時間運算"),
]


def main(xml_path):
    names = [m.get("name") for m in ET.parse(xml_path).getroot().iter("member")]
    out = []
    for group, key, purpose in CHECKS:
        hits = [n for n in names if n == key or n.startswith(key + "(") or n.startswith(key + ".") or n.startswith(key + "`")]
        sig = sorted(set(hits))[:4]
        out.append({"group": group, "api": key, "purpose": purpose, "found": bool(hits), "count": len(hits), "examples": sig})
    return out, len(names)


if __name__ == "__main__":
    res, n = main(sys.argv[1])
    print(json.dumps({"members_in_xml": n, "checks": res}, ensure_ascii=False, indent=1))
