"""Regression check: compare every cell VALUE of two workbooks (formula text and styling ignored).
Usage: python -I regress.py new.xlsx reference.xlsx"""
import sys, io, openpyxl
sys.stdout.reconfigure(encoding="utf-8")
a = openpyxl.load_workbook(sys.argv[1], data_only=True)
b = openpyxl.load_workbook(sys.argv[2], data_only=True)
diffs, cells = [], 0
for ws in b.worksheets:
    if ws.title not in a.sheetnames:
        diffs.append(f"missing sheet {ws.title}"); continue
    wa = a[ws.title]
    for row in ws.iter_rows():
        for c in row:
            v1, v2 = wa[c.coordinate].value, c.value
            cells += 1
            same = (v1 == v2) or (isinstance(v1, (int, float)) and isinstance(v2, (int, float)) and abs(v1 - v2) < 1e-6) \
                   or (v1 in (None, "") and v2 in (None, ""))
            if not same:
                diffs.append(f"{ws.title}!{c.coordinate}: new={v1!r} ref={v2!r}")
print(f"compared {cells} cells | differences: {len(diffs)}")
for d in diffs[:40]:
    print("  ", d)
