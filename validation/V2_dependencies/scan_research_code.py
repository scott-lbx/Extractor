"""V2: read-only compatibility scan of the research code under Python 3.9 (compile only, never executed)."""
import ast, sys, re, json, pathlib
root = pathlib.Path(sys.argv[1])
files = sorted(list((root / "Extractor").glob("*.py")) + list((root / "Classifier").glob("*.py")) + list(root.glob("*.py")))
PAT = {"cuda/GPU": r"\.cuda\(|cuda|device\(", "open3d 視窗": r"draw_geometries|o3d\.visualization", "plt.show": r"plt\.show\(",
       "寫死路徑": r"[A-Za-z]:[\\/]|/home/|/Users/", "旋轉 X 90°": r"rotation_matrix\(.*pi\s*/\s*2|np\.radians\(90|-np\.pi/2|np\.pi/2"}
rows = []
for f in files:
    src = f.read_text(encoding="utf-8", errors="replace")
    r = {"file": str(f.relative_to(root)), "lines": src.count("\n") + 1}
    try:
        tree = ast.parse(src, feature_version=(3, 9)); r["py39_parse"] = "OK"
    except SyntaxError as e:
        r["py39_parse"] = f"FAIL line {e.lineno}: {e.msg}"; tree = None
    try:
        compile(src, str(f), "exec"); r["compile"] = "OK"
    except SyntaxError as e:
        r["compile"] = f"FAIL line {e.lineno}"
    r["imports"] = sorted({(n.module or "").split(".")[0] if isinstance(n, ast.ImportFrom) else a.name.split(".")[0]
                           for n in ast.walk(tree) if isinstance(n, (ast.Import, ast.ImportFrom))
                           for a in (n.names if isinstance(n, ast.Import) else [n])}) if tree else []
    r["top_level_statements"] = sum(1 for n in tree.body if not isinstance(n, (ast.Import, ast.ImportFrom, ast.FunctionDef, ast.ClassDef))
                                    and not (isinstance(n, ast.Expr) and isinstance(n.value, ast.Constant))) if tree else None
    r["has_main_guard"] = "__name__" in src and "__main__" in src
    r["flags"] = {k: len(re.findall(p, src)) for k, p in PAT.items() if re.search(p, src)}
    rows.append(r)
print(json.dumps(rows, ensure_ascii=False, indent=1))
