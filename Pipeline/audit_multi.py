"""Independent multi-PD audit: recompute from the transcriptions (pdmodel) and compare with Excel's cached values."""
import sys, io, os, openpyxl
from collections import defaultdict
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pdmodel import load_all, stacks, cut_no, is_rib, ITEMS, be_date
import english
from english import tr


class Row(dict):
    """Row keyed by the (English) header; also accepts the original Thai header names used below."""
    def __getitem__(self, k):
        return super().__getitem__(k) if k in self else super().__getitem__(tr(k))

PDS = load_all()
wb = openpyxl.load_workbook(sys.argv[1], data_only=True)
ok, issues, data_flags = [], [], []
def check(name, cond, detail=""):
    (ok if cond else issues).append(f"{name}: {detail}")
close = lambda a, b, tol=0.005: a not in (None, "") and b not in (None, "") and abs(float(a) - float(b)) <= tol

def table(ws, hdr_row=1):
    hdr = [c.value for c in ws[hdr_row]]
    return hdr, [Row(zip(hdr, r)) for r in ws.iter_rows(min_row=hdr_row + 1, values_only=True) if r[0]]

_, CS = table(wb["Cutting Summary"]); csx = {(r["Primary Key"], r["Cutting Order No. (เล่มที่/เลขที่)"], r["Inventory Code (รหัสสินค้า)"]): r for r in CS}
_, SW = table(wb["Stack Weights"]); sw = defaultdict(float)
for r in SW:
    if r["Weight (kg)"] is not None: sw[(r["Primary Key"], r["Cutting Order No. (เล่มที่/เลขที่)"], r["Inventory Code (รหัสสินค้า)"])] += r["Weight (kg)"]
_, SB = table(wb["Size Breakdown"]); sb = defaultdict(float)
for r in SB:
    sb[(r["PD"], r["Cutting Order No. (เล่มที่/เลขที่)"], r["Inventory Code (รหัสสินค้า)"])] += r["Pieces Cut"] or 0
    check("SB check col", r["Check: Σ Sizes − Cut Pieces"] == 0, f'{r["PD"]} {r["Cutting Order No. (เล่มที่/เลขที่)"]}')
_, OS = table(wb["Order Summary"]); _, RM = table(wb["Raw Material Cost"])
ovh = [c.value for c in wb["Overview"][2]]
OV = {r[0]: Row(zip(ovh, r)) for r in wb["Overview"].iter_rows(min_row=3, values_only=True) if r[0] and str(r[0]).startswith("PD")}

for pd in PDS:
    P = pd["pd"]
    for pg in pd["pages"]:
        key = (P, cut_no(pg), pg["code"]); r = csx.get(key)
        check("CS row", r is not None, key)
        if not r: continue
        st = round(sum(w for _, w in stacks(pg) if w is not None), 2)
        check("CS NT", close(r["Net Weight NT (kg)"], pg["nt"]), key)
        check("CS stack−left", close(r["Stack Total − Leftover (kg)"], st - pg["left"]), f"{key} {r['Stack Total − Leftover (kg)']} vs {st - pg['left']:.2f}")
        check("CS check", close(r["Check: (Stack Total − Leftover) − NT"], round(st - pg["left"] - pg["nt"], 2)), key)
        check("SW sum", close(sw[key], st), key)
        check("SB sum", sb[key] == pg["pcs"], f"{key} {sb[key]} vs {pg['pcs']}")
        if abs(st - pg["left"] - pg["nt"]) > 0.005:
            data_flags.append(f"{P} {cut_no(pg)}: stacks − leftover − NT = {st - pg['left'] - pg['nt']:+.2f} kg")
        if pg.get("mark") and pg["pcs"] % pg["mark"]:
            data_flags.append(f"{P} {cut_no(pg)}: pcs {pg['pcs']} not a multiple of mark {pg['mark']} ({pg['pcs']/pg['mark']:g} plies)")
        if pg.get("plies_total") and pg.get("mark") and pg["plies_total"] * pg["mark"] != pg["pcs"]:
            data_flags.append(f"{P} {cut_no(pg)}: plies {pg['plies_total']} × mark {pg['mark']} ≠ pcs {pg['pcs']}")
    by = defaultdict(list)
    for pg in pd["pages"]:
        by[pg["code"]].append(pg)
    for code, pgs in by.items():
        run = 0
        for pg in sorted(pgs, key=lambda p: (be_date(p["date"]), p["book"], p["no"])):
            run += pg["pcs"]
            if pg.get("cumulative") is not None and pg["cumulative"] != run:
                data_flags.append(f"{P} {code} {cut_no(pg)}: written cumulative {pg['cumulative']} vs running total {run}")
        o = next((x for x in OS if x["Primary Key"] == P and x["Inventory Code (รหัสสินค้า)"] == code), None)
        check("OS row", o is not None, (P, code))
        if o:
            check("OS count", o["# of cutting orders"] == len(pgs), (P, code))
            check("OS cut", o["Cut Pieces"] == sum(p["pcs"] for p in pgs), (P, code))
            check("OS NT", close(o["Total NT (kg)"], sum(p["nt"] for p in pgs)), (P, code))
            check("OS left", close(o["Total Leftover (kg)"], sum(p["left"] for p in pgs)), (P, code))
            exp = "Complete" if o["Cut Pieces"] >= (o["Order Amount (pcs)"] or 0) else "In progress"
            check("OS status", o["Status"] == exp, (P, code))
        m = next((x for x in RM if x["PD"] == P and x["Inventory Code (รหัสสินค้า)"] == code), None)
        check("RM row", m is not None, (P, code))
        if m:
            check("RM kg", close(m["Net Weight Utilized"], sum(p["nt"] for p in pgs)), (P, code))
            price = m["Price (THB / unit)"]
            if price in (None, ""):
                data_flags.append(f"{P} {code}: no fabric price (PO {m['Fabric PO #']} + code not found in PO.xlsx)")
            else:
                check("RM total", close(m["Total Cost of Raw Materials (THB)"], float(price) * m["Net Weight Utilized"], 0.01), (P, code))
    o = OV.get(P); check("OV row", o is not None, P)
    if not o: continue
    order = o["Order Amount (pcs)"] or 0
    rm_line = lambda line: sum((x["Total Cost of Raw Materials (THB)"] or 0) for x in RM if x["PD"] == P and x["Cost Line (Overview)"] in (line, tr(line)))
    check("OV fabric", close(o["ต้นทุนผ้า (รวม)"] or 0, rm_line("ต้นทุนผ้า"), 0.01), P)
    check("OV rib", close(o["ต้นทุนริบ (รวม)"] or 0, rm_line("ต้นทุนริบ"), 0.01), P)
    tot = pu = 0
    for it in ITEMS:
        t, u = float(o[f"{it} (รวม)"] or 0), float(o[f"{it} / ตัว"] or 0)
        tot += t; pu += u
        if order: check("OV pu×order", close(u * order, t, 0.01), f"{P} {it}")
    check("OV total", close(o["รวมต้นทุน (รวม)"], tot, 0.01), P)
    price = o["ราคาขาย / ตัว"]
    if price not in (None, ""):
        check("OV margin", close(o["Gross Margin (รวม)"], float(price) * order - tot, 0.01), P)
    body_cum = max([p["cumulative"] for p in pd["pages"] if p.get("cumulative") and not is_rib(p["code"])] or [0])
    body_cut = max([sum(p["pcs"] for p in pd["pages"] if p["code"] == c) for c in {p["code"] for p in pd["pages"] if not is_rib(p["code"])}] or [0])
    rib_cut = sum(pg["pcs"] for pg in pd["pages"] if is_rib(pg["code"]))
    check("OV shirts", o["Cumulative Cut Pieces (Shirts)"] == body_cut, f"{P} {o['Cumulative Cut Pieces (Shirts)']} vs {body_cut}")
    check("OV ribs", (o["Cumulative Cut Pieces (Ribs)"] or 0) == rib_cut, P)
    # cost-sheet block
    for ws in wb.worksheets:
        if not ws.title.startswith("Cost "): continue
        rows = [r for r in range(1, ws.max_row + 1) if ws.cell(r, 2).value == P]
        if not rows: continue
        r0 = rows[0]
        lab = {ws.cell(r, 2).value: r for r in range(r0, r0 + 70) if isinstance(ws.cell(r, 2).value, str)}
        for it in ITEMS:
            rr = lab.get(it) or lab.get(tr(it))
            check("Cost sheet line", rr and close(ws.cell(rr, 4).value or 0, o[f"{it} (รวม)"] or 0, 0.001), f"{P} {it}")
        gm = lab.get("Gross Margin")
        if price not in (None, ""):
            check("Cost sheet margin", gm and close(ws.cell(gm, 4).value, o["Gross Margin (รวม)"], 0.01), P)

for ws in wb.worksheets:
    for row in ws.iter_rows(min_row=2):
        for x in row:
            if isinstance(x.value, str) and x.value.startswith("#") and x.value[:2] in ("#N", "#V", "#R", "#D", "#C"):
                issues.append(f"Error value {ws.title}!{x.coordinate}: {x.value}")

n_th, ex_th = english.count_thai(openpyxl.load_workbook(sys.argv[1]))
check("English only (no Thai text left)", n_th == 0, f"{n_th} Thai strings, e.g. " + " | ".join(ex_th[:5]))
print(f"PASSED {len(ok)} checks")
print(f"WORKBOOK ISSUES {len(issues)}")
for s in issues: print("  -", s)
print(f"DATA FLAGS {len(data_flags)}")
for s in data_flags: print("  *", s)
