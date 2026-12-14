"""V6: confirm type existence and the KeyboardHookEvent signature from RhinoCommon.dll metadata (types missing in the XML docs).
Usage: python check_types_dll.py <RhinoCommon.dll>   (needs: pip install dnfile)"""
import sys
import dnfile

pe = dnfile.dnPE(sys.argv[1])
types = {"%s.%s" % (t.TypeNamespace, t.TypeName): t for t in pe.net.mdtables.TypeDef}
for q in ["Rhino.UI.Gumball.GumballObject", "Rhino.UI.Gumball.GumballDisplayConduit", "Rhino.UI.Gumball.GumballPickResult",
          "Rhino.UI.Gumball.GumballAppearanceSettings", "Rhino.Display.DisplayConduit"]:
    print(q, "EXISTS" if q in types else "MISSING")
for t in pe.net.mdtables.TypeDef:
    if str(t.TypeName) == "KeyboardHookEvent":
        for m in t.MethodList:
            if str(m.row.Name) == "Invoke":
                sig = bytes(m.row.Signature.value if hasattr(m.row.Signature, "value") else m.row.Signature)
                # ECMA-335 sig: 0x20 HASTHIS, param count, return type (0x01 = void), params (0x08 = int32)
                print("KeyboardHookEvent.Invoke params=%s signature=%s (return void=%s)" %
                      ([str(p.row.Name) for p in m.row.ParamList], sig.hex(), sig[2] == 0x01))
