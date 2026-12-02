"""Build the multi-PD costing workbook. Usage: python -I build_multi.py OUT.xlsx SIDECAR.json"""
import sys, os, json, calendar
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pdmodel import load_all, stacks, be_date, cut_no, is_rib, ITEMS, TOTAL_ITEMS
import english, lookups
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.comments import Comment
from openpyxl.utils import get_column_letter as L
from openpyxl.formatting.rule import CellIsRule, FormulaRule, DataBarRule
from openpyxl.worksheet.pagebreak import Break

import io
sys.stdout.reconfigure(encoding="utf-8")
OUT, SIDECAR = sys.argv[1], sys.argv[2]
PDS = load_all()
ALLPAGES = [pg for pd in PDS for pg in pd["pages"]]
chron = lambda pgs: sorted(pgs, key=lambda p: (p["pd"], be_date(p["date"]), p["book"], p["no"]))

F = "Arial"
HDR_FILL = PatternFill("solid", fgColor="1F3864")
CHK_FILL = PatternFill("solid", fgColor="595959")
HDR_FONT = Font(name=F, bold=True, color="FFFFFF", size=10)
BODY = Font(name=F, size=10)
NOTE = Font(name=F, size=9, italic=True, color="595959")
thin = Side(style="thin", color="BFBFBF")
BORDER = Border(left=thin, right=thin, top=thin, bottom=thin)
LOW_FILL = PatternFill(fill_type="solid", start_color="FCE4D6", end_color="FCE4D6")
NOFILL = PatternFill(fill_type=None)
GREEN = PatternFill(fill_type="solid", start_color="C6EFCE", end_color="C6EFCE")
ORANGE = PatternFill(fill_type="solid", start_color="F8CBAD", end_color="F8CBAD")
GROUP_FILL = PatternFill("solid", fgColor="D9E1F2")
MONEY = '#,##0.00;(#,##0.00);"-"'
CS, OS_, RM_ = "'Cutting Summary'!", "'Order Summary'!", "'Raw Material Cost'!"
side = {"rm_rows": [], "cost_supplier": []}
UNIT_TH = {"kg": "กก.", "yd": "หลา"}
qfmt = lambda unit: "#,##0.00" if unit == "kg" else f'#,##0.00 "{unit}"'

wb = Workbook()

def setup(ws, headers, widths, check_from=None):
    for c, h in enumerate(headers, 1):
        cell = ws.cell(row=1, column=c, value=h)
        cell.font, cell.border = HDR_FONT, BORDER
        cell.fill = CHK_FILL if (check_from and c >= check_from) else HDR_FILL
        cell.alignment = Alignment(horizontal="center", vertical="center")
    for c, w in enumerate(widths, 1):
        ws.column_dimensions[L(c)].width = max(w, len(headers[c - 1]) * 1.05 + 4)
    ws.freeze_panes = "B2"

def style_row(ws, r, ncols):
    for c in range(1, ncols + 1):
        cell = ws.cell(row=r, column=c)
        cell.font, cell.border = BODY, BORDER
        cell.alignment = Alignment(vertical="center")

# ================= Stack Weights =================
ws2 = wb.create_sheet("Stack Weights")
h2 = ["Primary Key", "Date (วันที่)", "Work Order No.", "Cutting Order No. (เล่มที่/เลขที่)",
      "Inventory Code (รหัสสินค้า)", "Stack (พับที่)", "Weight (kg)", "Confidence", "Notes"]
setup(ws2, h2, [14, 13, 15, 18, 24, 10, 12, 12, 70], check_from=9)
r = 2
for pg in chron(ALLPAGES):
    for st, w in stacks(pg):
        conf, note = None, ""
        if w is None:
            note = pg["blank_notes"].get(st, DASH_DEFAULT) if (DASH_DEFAULT := "Dash (—) / no weight on sheet = 0 kg, left blank") else ""
        else:
            conf, note = pg["stack_conf"].get(st, (pg["default_conf"], ""))
            if st > 30:
                note = (note + "; " if note else "") + "Extra stack written in the 5th column"
        vals = [pg["pd"], be_date(pg["date"]), pg["work_order"], cut_no(pg), pg["code"], st, w, conf, note]
        for c, v in enumerate(vals, 1):
            ws2.cell(row=r, column=c, value=v)
        style_row(ws2, r, len(h2))
        ws2.cell(row=r, column=2).number_format = "dd/mm/yyyy"
        ws2.cell(row=r, column=6).alignment = Alignment(horizontal="center")
        ws2.cell(row=r, column=7).number_format = qfmt(pg.get("unit", "kg")) if pg.get("unit", "kg") != "kg" else "0.00"
        ws2.cell(row=r, column=8).number_format = "0%"
        ws2.cell(row=r, column=9).font = NOTE
        r += 1
last2 = r - 1
ws2.auto_filter.ref = f"A1:I{last2}"
ws2.conditional_formatting.add(f"G2:H{last2}", FormulaRule(formula=['AND($H2<>"",$H2<0.97)'], fill=LOW_FILL))

# ================= Cutting Summary =================
ws3 = wb.create_sheet("Cutting Summary")
h3 = ["Primary Key", "Date (วันที่)", "Order Name (ชื่องาน)", "Work Order No.", "Cutting Order No. (เล่มที่/เลขที่)",
      "Type (แบบเสื้อ)", "Additional Details (รายละเอียด)", "Inventory Code (รหัสสินค้า)", "Description",
      "Order Amount (จำนวนที่ต้องการ)", "Order amount [sanitized]", "Net Weight NT (kg)", "Confidence",
      "Leftover Weight (kg) (ผ้าเหลือ)", "Stack Total − Leftover (kg)", "Cut Pieces (จำนวนตัด)", "Cut pieces per kg",
      "Cumulative Cut Pieces (จำนวนตัดสะสม)", "Check: (Stack Total − Leftover) − NT", "Notes"]
setup(ws3, h3, [14, 13, 20, 15, 18, 30, 26, 24, 30, 26, 14, 14, 12, 16, 16, 14, 14, 18, 18, 70], check_from=19)
ws3["B1"].comment = Comment("Thai Buddhist dates converted to Gregorian (2569 BE = 2026 CE).", "Claude")
ws3["I1"].comment = Comment("Description of the inventory code from 20250702_Thaimachio_Inventory_Map_Master_vF.xlsx, sheet "
                            "Master (Full Inventory Code → description), translated to English when the workbook is built.", "Claude")
ws3["K1"].comment = Comment("Formula: keeps only the digits from column J and returns them as a number.", "Claude")
ws3["O1"].comment = Comment("Sum of all stack weights on 'Stack Weights' for this PD + cutting order number, minus the leftover "
                            "weight in column N.", "Claude")
ws3["Q1"].comment = Comment("Cut pieces (column P) ÷ Net Weight NT (column L).", "Claude")
ws3["S1"].comment = Comment("0.00 means the transcribed stack weights agree with the written NT total.", "Claude")
DIGITS = ('=SUMPRODUCT(MID(0&J{r},LARGE(INDEX(ISNUMBER(--MID(J{r},ROW($1:$50),1))*ROW($1:$50),0),'
          'ROW($1:$50))+1,1)*10^ROW($1:$50)/10)')
cs_order = [pg for pd in PDS for pg in pd["pages"]]          # PDF order within each PD
for i, pg in enumerate(cs_order, start=2):
    note = pg["notes"]
    if pg.get("mark") and pg.get("pcs") and pg["pcs"] % pg["mark"]:
        note = (note + "; " if note else "") + f"pcs {pg['pcs']} is not a multiple of mark {pg['mark']}"
    vals = [pg["pd"], be_date(pg["date"]), pg["name"], pg["work_order"], cut_no(pg), pg["type"], pg["detail"], pg["code"],
            lookups.description(pg["code"]), pg["amount"], DIGITS.format(r=i), pg["nt"], pg["nt_conf"], pg["left"],
            f"=SUMIFS('Stack Weights'!$G:$G,'Stack Weights'!$A:$A,A{i},'Stack Weights'!$D:$D,E{i},'Stack Weights'!$E:$E,H{i})-N{i}",
            pg["pcs"], f'=IF(L{i}=0,"",P{i}/L{i})', pg.get("cumulative"), f"=ROUND(O{i}-L{i},2)", note]
    for c, v in enumerate(vals, 1):
        ws3.cell(row=i, column=c, value=v)
    style_row(ws3, i, len(h3))
    ws3.cell(row=i, column=2).number_format = "dd/mm/yyyy"
    for c in (12, 14, 15, 17):
        ws3.cell(row=i, column=c).number_format = qfmt(pg.get("unit", "kg")) if c != 17 else "#,##0.00"
    for c in (11, 16, 18):
        ws3.cell(row=i, column=c).number_format = "#,##0"
    ws3.cell(row=i, column=13).number_format = "0%"
    ws3.cell(row=i, column=19).number_format = "0.00;-0.00;0.00"
    ws3.cell(row=i, column=20).font = NOTE
    if pg["cut_no_inferred"]:
        ws3.cell(row=i, column=5).fill = LOW_FILL
    if pg["cum_comment"]:
        if not pg.get("cum_confirmed"):
            ws3.cell(row=i, column=18).fill = LOW_FILL
        ws3.cell(row=i, column=18).comment = Comment(pg["cum_comment"], "Claude")
n3 = len(cs_order) + 1
side["cs_last"] = n3
ws3.auto_filter.ref = f"A1:T{n3}"
ws3.conditional_formatting.add(f"L2:M{n3}", FormulaRule(formula=['AND($M2<>"",$M2<0.97)'], fill=LOW_FILL))
ws3.conditional_formatting.add(f"S2:S{n3}", CellIsRule(operator="notEqual", formula=["0"], fill=LOW_FILL))

# ================= Order Summary (one row per PD × fabric line) =================
ws1 = wb.active
ws1.title = "Order Summary"
h1 = ["Primary Key", "Order Name (ชื่องาน)", "Work Order No.", "Type (แบบเสื้อ)", "Fabric", "Inventory Code (รหัสสินค้า)",
      "Description", "# of cutting orders", "Order Amount (pcs)", "Cut Pieces", "Cut vs Ordered", "Status",
      "Total NT (kg)", "Total Leftover (kg)", "kg per Piece", "Pieces per kg"]
setup(ws1, h1, [14, 22, 15, 30, 26, 24, 26, 12, 14, 12, 12, 13, 14, 14, 12, 12])
ws1["B1"].comment = Comment("Most descriptive (longest) Order Name among this PD's cutting sheets for this inventory code.", "Claude")
ws1["D1"].comment = Comment("Most descriptive (longest) Type among this PD's cutting sheets for this inventory code.", "Claude")
ws1["H1"].comment = Comment("Number of cutting orders (ใบสั่งตัด) for this PD with this inventory code.", "Claude")
ws1["I1"].comment = Comment("Order amount [sanitized] of the first cutting sheet for this PD + inventory code.", "Claude")
ws1["L1"].comment = Comment("Complete when Cut Pieces (cutting orders in the scan) ≥ Order Amount, otherwise In progress.", "Claude")
ws1["O1"].comment = Comment("Total NT ÷ Cut Pieces: net fabric used per cut piece.", "Claude")
both = lambda i: f"({CS}$A$2:$A$500=$A{i})*({CS}$H$2:$H$500=F{i})"
def longest(col, i):
    rng = f"{CS}${col}$2:${col}$500"
    key = f"INDEX({both(i)}*LEN({rng}),0)"
    return f'=IFERROR(INDEX({rng},MATCH(MAX({key}),{key},0)),"")'
i = 2
for pd in PDS:
    for code, label in pd["labels"].items():
        vals = [pd["pd"], longest("C", i), pd["work_order"], longest("F", i), label, code,
                f'=IFERROR(INDEX({CS}$I$2:$I$500,MATCH(1,INDEX({both(i)},0),0)),"")',
                f"=COUNTIFS({CS}$A:$A,$A{i},{CS}$H:$H,F{i})",
                f'=IFERROR(INDEX({CS}$K$2:$K$500,MATCH(1,INDEX({both(i)},0),0)),"")',
                f"=SUMIFS({CS}$P:$P,{CS}$A:$A,$A{i},{CS}$H:$H,F{i})",
                f'=IF(N(I{i})=0,"",J{i}/I{i})',
                f'=IF(N(I{i})=0,"",IF(J{i}>=I{i},"Complete","In progress"))',
                f"=SUMIFS({CS}$L:$L,{CS}$A:$A,$A{i},{CS}$H:$H,F{i})",
                f"=SUMIFS({CS}$N:$N,{CS}$A:$A,$A{i},{CS}$H:$H,F{i})",
                f'=IF(J{i}=0,"",M{i}/J{i})', f'=IF(M{i}=0,"",J{i}/M{i})']
        for c, v in enumerate(vals, 1):
            ws1.cell(row=i, column=c, value=v)
        style_row(ws1, i, len(h1))
        ws1.cell(row=i, column=8).number_format = "0"
        for c in (9, 10):
            ws1.cell(row=i, column=c).number_format = "#,##0"
        ws1.cell(row=i, column=11).number_format = "0.0%"
        ws1.cell(row=i, column=12).alignment = Alignment(horizontal="center", vertical="center")
        for c in (13, 14):
            ws1.cell(row=i, column=c).number_format = "#,##0.00"
        ws1.cell(row=i, column=15).number_format = "0.0000"
        ws1.cell(row=i, column=16).number_format = "0.00"
        i += 1
last1 = i - 1
ws1.auto_filter.ref = f"A1:P{last1}"
ws1.conditional_formatting.add(f"L2:L{last1}", FormulaRule(formula=['$L2="Complete"'], fill=GREEN,
                               font=Font(name=F, size=10, bold=True, color="006100")))
ws1.conditional_formatting.add(f"L2:L{last1}", FormulaRule(formula=['$L2="In progress"'], fill=ORANGE,
                               font=Font(name=F, size=10, bold=True, color="843C0C")))

# ================= Size Breakdown =================
wsS = wb.create_sheet("Size Breakdown")
hS = ["PD", "Date (วันที่)", "Cutting Order No. (เล่มที่/เลขที่)", "Inventory Code (รหัสสินค้า)", "Size", "Pieces Cut",
      "Pieces Source", "Check: Σ Sizes − Cut Pieces", "Notes"]
setup(wsS, hS, [14, 13, 18, 24, 10, 12, 26, 16, 50], check_from=8)
wsS["F1"].comment = Comment("Count written next to the size on the sheet; if none is written, a formula pulling the whole "
                            "จำนวนตัด (Cutting Summary column P) for that PD + cutting order.", "Claude")
wsS["H1"].comment = Comment("Sum of Pieces Cut for this PD + cutting order minus its จำนวนตัด. 0 = sizes add up.", "Claude")
cs_pcs = lambda r: f'IFERROR(INDEX({CS}$P$2:$P$500,MATCH(1,INDEX(({CS}$A$2:$A$500=A{r})*({CS}$E$2:$E$500=C{r})*({CS}$H$2:$H$500=D{r}),0),0)),"")'
r = 2
for pg in chron(ALLPAGES):
    for size, pcs, note in pg["sizes"]:
        pcs_val, source = (f"={cs_pcs(r)}", "Assumed = จำนวนตัด (no count written)") if pcs is None else (pcs, "Written on sheet")
        vals = [pg["pd"], be_date(pg["date"]), cut_no(pg), pg["code"], size or "Not specified", pcs_val, source,
                f'=ROUND(SUMIFS($F:$F,$A:$A,A{r},$C:$C,C{r},$D:$D,D{r})-N({cs_pcs(r)}),0)', note]
        for c, v in enumerate(vals, 1):
            wsS.cell(row=r, column=c, value=v)
        style_row(wsS, r, len(hS))
        wsS.cell(row=r, column=2).number_format = "dd/mm/yyyy"
        wsS.cell(row=r, column=5).alignment = Alignment(horizontal="center", vertical="center")
        wsS.cell(row=r, column=6).number_format = "#,##0"
        wsS.cell(row=r, column=8).number_format = "#,##0;-#,##0;0"
        wsS.cell(row=r, column=9).font = NOTE
        if size is None and not pg.get("sizes_confirmed"):
            wsS.cell(row=r, column=5).fill = LOW_FILL
        r += 1
lastS = r - 1
wsS.auto_filter.ref = f"A1:I{lastS}"
wsS.conditional_formatting.add(f"H2:H{lastS}", CellIsRule(operator="notEqual", formula=["0"], fill=LOW_FILL))

# ================= Raw Material Cost =================
wsR = wb.create_sheet("Raw Material Cost")
hR = ["PD", "Fabric PO #", "Price (THB / unit)", "Fabric weight", "Inventory Code (รหัสสินค้า)", "Net Weight Utilized",
      "Total Cost of Raw Materials (THB)", "Cost Line (Overview)", "Unit", "Price Source", "Notes"]
setup(wsR, hR, [14, 16, 14, 14, 24, 16, 22, 20, 10, 22, 60])
wsR["J1"].comment = Comment("Where the price comes from: PO.xlsx (PO # + code), else the Inventory Map stock value (1 Jul 2025) when no PO price exists.", "Claude")
wsR["I1"].comment = Comment("Unit of the NT and of the PO price: kg normally; yd (หลา) when the cutting order crosses out ก.ก. and writes หลา.", "Claude")
wsR["B1"].comment = Comment("Input: fabric PO number (digits before /68 or /69 on ใบรายละเอียดงาน or the packing list). "
                            "Price is looked up from PO.xlsx using this PO # + the inventory code.", "Claude")
wsR["C1"].comment = Comment("Formula: price per kg from PO.xlsx (tab = PO's Thai year), column M (ราคา), on the row where "
                            "เลขที่ PO (E) = Fabric PO # and รหัสสินค้า (G) = Inventory Code. Blank if no row matches both.", "Claude")
wsR["D1"].comment = Comment("Input: digits after นน on the tape on the fabric swatch sheet (blank if not available).", "Claude")
wsR["F1"].comment = Comment("Sum of Net Weight NT on Cutting Summary for this PD and inventory code.", "Claude")
wsR["H1"].comment = Comment("Which Overview cost line this material rolls into (ต้นทุนผ้า or ต้นทุนริบ).", "Claude")
i = 2
for pd in PDS:
    for rm in pd["rm"]:
        vals = [pd["pd"], rm["po"], None, rm["weight"], rm["code"],
                rm["qty"] if rm.get("qty") is not None else f"=SUMIFS({CS}$L:$L,{CS}$A:$A,A{i},{CS}$H:$H,E{i})",
                f'=IF(N(C{i})=0,0,C{i}*F{i})', rm["line"], rm.get("unit", "kg"), None, rm.get("extra_note", "")]
        for c, v in enumerate(vals, 1):
            wsR.cell(row=i, column=c, value=v)
        style_row(wsR, i, len(hR))
        po = wsR.cell(row=i, column=2)
        po.alignment = Alignment(horizontal="center", vertical="center")
        po.comment = Comment(rm["po_comment"], "Claude")
        if not rm["po_confirmed"]:
            po.fill = LOW_FILL
        if rm["weight"] is not None and not rm.get("weight_confirmed"):
            wsR.cell(row=i, column=4).fill = LOW_FILL
            wsR.cell(row=i, column=4).comment = Comment("Swatch tape weight (digits after นน); transcribed, not yet confirmed.", "Claude")
        wsR.cell(row=i, column=3).number_format = "#,##0.00"
        wsR.cell(row=i, column=6).number_format = qfmt(rm.get("unit", "kg"))
        wsR.cell(row=i, column=9).alignment = Alignment(horizontal="center", vertical="center")
        wsR.cell(row=i, column=7).number_format = MONEY
        rm["row"] = i
        wsR.cell(row=i, column=11).font = NOTE
        if rm.get("qty") is not None and not rm.get("qty_confirmed"):
            wsR.cell(row=i, column=6).fill = LOW_FILL
            wsR.cell(row=i, column=6).comment = Comment("Quantity written on the sheet outside the NT; transcribed, not yet confirmed.", "Claude")
        side["rm_rows"].append({"row": i, "tab": rm["tab"], "map_price": rm.get("map_price"), "override": rm.get("price_override")})
        if rm.get("price_override") is not None:
            wsR.cell(row=i, column=3).comment = Comment(f"One-off price {rm['price_override']:g} from Cost69F, as instructed by the user "
                                                         f"(no PO price; Inventory Map stock value would be {rm.get('map_price')}).", "Claude")
        i += 1
wsR.auto_filter.ref = f"A1:K{i-1}"
wsR.conditional_formatting.add(f"C2:C{i-1}", FormulaRule(formula=['LEFT($J2,9)="Inventory"'], fill=LOW_FILL))

# ================= Overview (one row per PD) =================
wsO = wb.create_sheet("Overview")
info = ["PD", "Customer", "Sales Employee", "Order Name (ชื่องาน)", "Fabric Type / Description", "พิมพ์ Supplier",
        "ปัก Supplier", "Order Amount (pcs)", "Cumulative Cut Pieces (Shirts)", "Cumulative Cut Pieces (Ribs)"]
summ = ["รวมต้นทุน", "ราคาขาย", "Gross Margin"]
n_info, n_items = len(info), len(ITEMS)
pu_start = n_info + 1
pu_total, pu_price, pu_margin = pu_start + n_items, pu_start + n_items + 1, pu_start + n_items + 2
tt_start = pu_margin + 1
tt_total, tt_price, tt_margin = tt_start + n_items, tt_start + n_items + 1, tt_start + n_items + 2
AMT_COL = info.index("Order Amount (pcs)") + 1
TOTAL_ENTRY = set(range(4, 11))
for c1, c2, label in [(1, n_info, "Order"), (pu_start, pu_margin, "Per Unit (ต้นทุน / ตัว)"),
                      (tt_start, tt_margin, "Order Total (เป็นเงินทั้งสิ้น)")]:
    wsO.merge_cells(start_row=1, start_column=c1, end_row=1, end_column=c2)
    cell = wsO.cell(row=1, column=c1, value=label)
    cell.font = Font(name=F, bold=True, size=10, color="1F3864")
    cell.alignment = Alignment(horizontal="center", vertical="center")
    for c in range(c1, c2 + 1):
        wsO.cell(row=1, column=c).fill = GROUP_FILL
        wsO.cell(row=1, column=c).border = BORDER
heads = info + [f"{x} / ตัว" for x in ITEMS] + [f"{x} / ตัว" for x in summ] + [f"{x} (รวม)" for x in ITEMS] + [f"{x} (รวม)" for x in summ]
for c, h in enumerate(heads, 1):
    cell = wsO.cell(row=2, column=c, value=h)
    cell.font, cell.fill, cell.border = HDR_FONT, HDR_FILL, BORDER
    cell.alignment = Alignment(horizontal="center", vertical="center")
    wsO.column_dimensions[L(c)].width = max(14, len(h) * 1.05 + 4)
for c, w in zip(range(1, n_info + 1), [14, 18, 18, 22, 28, 20, 14, 14, 16, 16]):
    wsO.column_dimensions[L(c)].width = max(w, len(info[c - 1]) * 1.05 + 4)
wsO.freeze_panes = "B3"
wsO.cell(row=2, column=pu_start).comment = Comment("Fabric total (Raw Material Cost, cost line ต้นทุนผ้า) ÷ Order Amount.", "Claude")
wsO.cell(row=2, column=pu_start + 1).comment = Comment("Rib total (Raw Material Cost, cost line ต้นทุนริบ) ÷ Order Amount.", "Claude")
wsO.cell(row=2, column=6).comment = Comment("Print supplier (พิมพ์ circled on ใบรายละเอียดงาน, or name above the logo). "
                                            "Its price goes in ต้นทุนรีด/พิมพ์ / ตัว.", "Claude")
wsO.cell(row=2, column=7).comment = Comment("Embroidery supplier (ปัก circled). Its price goes in ต้นทุนปัก / ตัว. "
                                            "A job can have both.", "Claude")
wsO.cell(row=2, column=AMT_COL).comment = Comment("Largest order amount among this PD's body-fabric lines (Order Summary). Several body lines (e.g. body + sleeve colours) are panels of the same garments, so they are not added.", "Claude")
for k in range(2, n_items):
    wsO.cell(row=2, column=tt_start + k).comment = Comment(
        "Input: order TOTAL as written on the cutting order. Per-unit = this ÷ Order Amount." if k in TOTAL_ENTRY
        else "Per-unit cost × Order Amount.", "Claude")
FIELD_COL = {"customer": 2, "sales": 3, "print_supplier": 6, "emb_supplier": 7, "price": pu_price}
for k, item in enumerate(ITEMS):
    FIELD_COL[item] = tt_start + k if k in TOTAL_ENTRY else pu_start + k
OVROW = {}
for idx, pd in enumerate(PDS):
    r = 3 + idx
    OVROW[pd["pd"]] = r
    G_ = f"${L(AMT_COL)}{r}"
    bodym = f'MATCH(1,INDEX(({OS_}$A$2:$A$500=$A{r})*(LEFT({OS_}$E$2:$E$500,11)="Body fabric"),0),0)+1'
    vals = {1: pd["pd"],
            4: f'=IFERROR(INDEX({OS_}$B:$B,{bodym}),"")',
            5: f'=IFERROR(INDEX({OS_}$G:$G,{bodym}),"")',
            AMT_COL: f'=_xlfn.MAXIFS({OS_}$I:$I,{OS_}$A:$A,$A{r},{OS_}$E:$E,"Body fabric*")',
            AMT_COL + 1: f'=_xlfn.MAXIFS({OS_}$J:$J,{OS_}$A:$A,$A{r},{OS_}$E:$E,"Body fabric*")',
            AMT_COL + 2: f'=SUMIFS({OS_}$J:$J,{OS_}$A:$A,$A{r},{OS_}$E:$E,"Rib*")'}
    for k, line in enumerate(["ต้นทุนผ้า", "ต้นทุนริบ"]):
        vals[tt_start + k] = f'=SUMIFS({RM_}$G:$G,{RM_}$A:$A,$A{r},{RM_}$H:$H,"{line}")'
        vals[pu_start + k] = f'=IF(N({G_})=0,"",{L(tt_start + k)}{r}/{G_})'
    for k in range(2, n_items):
        pc, tc = L(pu_start + k), L(tt_start + k)
        if k in TOTAL_ENTRY:
            vals[pu_start + k] = f'=IF({tc}{r}="","",IF(N({G_})=0,"",{tc}{r}/{G_}))'
        else:
            vals[tt_start + k] = f'=IF({pc}{r}="","",{pc}{r}*{G_})'
    vals[pu_total] = f"=SUM({L(pu_start)}{r}:{L(pu_start + n_items - 1)}{r})"
    vals[pu_margin] = f'=IF({L(pu_price)}{r}="","",{L(pu_price)}{r}-{L(pu_total)}{r})'
    vals[tt_total] = f"=SUM({L(tt_start)}{r}:{L(tt_start + n_items - 1)}{r})"
    vals[tt_price] = f'=IF({L(pu_price)}{r}="","",{L(pu_price)}{r}*{G_})'
    vals[tt_margin] = f'=IF({L(tt_price)}{r}="","",{L(tt_price)}{r}-{L(tt_total)}{r})'
    for c in range(1, tt_margin + 1):
        cell = wsO.cell(row=r, column=c, value=vals.get(c))
        cell.font, cell.border = BODY, BORDER
        cell.alignment = Alignment(vertical="center")
        if c >= pu_start:
            cell.number_format = MONEY
    for c in (AMT_COL, AMT_COL + 1, AMT_COL + 2):
        wsO.cell(row=r, column=c).number_format = "#,##0"
    for c in (pu_total, pu_margin, tt_total, tt_margin):
        wsO.cell(row=r, column=c).font = Font(name=F, size=10, bold=True)
    for field, (v, comment, confirmed) in pd["inputs"].items():
        cell = wsO.cell(row=r, column=FIELD_COL[field], value=v)
        cell.comment = Comment(comment, "Claude")
        cell.fill = NOFILL if confirmed else LOW_FILL
        if FIELD_COL[field] >= pu_start:
            cell.number_format = MONEY
note_row = 3 + len(PDS) + 1
wsO.cell(row=note_row, column=1, value="Input cells: Customer, Sales Employee, suppliers, per-unit รีด/พิมพ์, ปัก and ค่าแรง, order "
         "totals ปก–อื่นๆ, selling price; everything else is calculated. Light orange = transcribed from handwriting, not yet "
         "confirmed (see cell comment).").font = NOTE

# ================= Cost sheets (one tab per month, one A4 block per PD) =================
NAVY = "1F3864"
TILE_FILL, SEC_FILL, HEAD_FILL, TOTAL_FILL = (PatternFill("solid", fgColor=c) for c in ("F2F5FA", "D9E1F2", "1F3864", "EEF2F8"))
thin_navy, med_navy = Side(style="thin", color="8EA9DB"), Side(style="medium", color=NAVY)
GRID = Border(left=thin, right=thin, top=thin, bottom=thin)
OVS, CSS, OSS, RMS, SBS = "Overview!", "'Cutting Summary'!", "'Order Summary'!", "'Raw Material Cost'!", "'Size Breakdown'!"
LEFT, RIGHT, CENTER = (Alignment(horizontal=h, vertical="center", indent=1 if h == "left" else 0) for h in ("left", "right", "center"))
LBL, VAL, CNT = Font(name=F, size=9, color="595959"), Font(name=F, size=10, bold=True), "#,##0"

def month_tab(pd):
    yy, mm = pd[2:4], int(pd.split("-")[1].split("/")[0])
    return f"Cost {calendar.month_abbr[mm]} {yy}"

cost_tabs = {}
for pd in PDS:
    cost_tabs.setdefault(month_tab(pd["pd"]), []).append(pd)

def make_cost_sheet(name, pds):
    ws = wb.create_sheet(name)
    ws.sheet_view.showGridLines = False
    for col, w in zip("ABCDEFGHIJKLM", [2, 24, 14, 16, 11, 2, 22, 13, 12, 12, 13, 2, 8]):
        ws.column_dimensions[col].width = w
    ws.column_dimensions["M"].hidden = True

    def put(cell, value, *, font=None, fill=None, fmt=None, align=None, border=None):
        c = ws[cell]
        c.value = value
        c.font = font or BODY
        if fill: c.fill = fill
        if fmt: c.number_format = fmt
        if align: c.alignment = align
        if border: c.border = border
        return c

    def merge(rng, value=None, **kw):
        ws.merge_cells(rng)
        return put(rng.split(":")[0], value, **kw)

    def section(row, left, right, title):
        merge(f"{left}{row}:{right}{row}", title, font=Font(name=F, bold=True, size=10, color=NAVY), fill=SEC_FILL,
              align=Alignment(vertical="center", indent=1))
        ws.row_dimensions[row].height = 18

    def header_cells(row, cols_labels):
        for col, label in cols_labels:
            put(f"{col}{row}", label, font=Font(name=F, bold=True, size=9, color="FFFFFF"), fill=HEAD_FILL, align=CENTER, border=GRID)

    def status_cf(rng, first):
        ws.conditional_formatting.add(rng, FormulaRule(formula=[f'{first}="Complete"'], fill=GREEN, font=Font(name=F, bold=True, color="006100")))
        ws.conditional_formatting.add(rng, FormulaRule(formula=[f'{first}="In progress"'], fill=ORANGE, font=Font(name=F, bold=True, color="843C0C")))

    def block(r0, pd):
        M, PDc = f"$M${r0}", f"$B${r0}"
        ov = lambda c: f"INDEX({OVS}${L(c)}:${L(c)},{M})"
        txt = lambda e: f'=IF({e}="","—",{e})'
        codes = list(pd["labels"])
        unit_of = {r["code"]: r.get("unit", "kg") for r in pd["rm"]}
        body_codes = [c for c in codes if not is_rib(c)]
        body_code = body_codes[0] if body_codes else codes[0]
        os_row = lambda code: f"MATCH(1,INDEX(({OSS}$A$2:$A$500={PDc})*({OSS}$F$2:$F$500=\"{code}\"),0),0)"
        os_val = lambda col, code: f"IFERROR(INDEX({OSS}${col}$2:${col}$500,{os_row(code)}),\"\")"
        rm_row = lambda code: f"MATCH(1,INDEX(({RMS}$A$2:$A$500={PDc})*({RMS}$E$2:$E$500=\"{code}\"),0),0)"
        rm_val = lambda col, code: f"IFERROR(INDEX({RMS}${col}$2:${col}$500,{rm_row(code)}),\"\")"
        first_rm = lambda col, line: (f'IFERROR(INDEX({RMS}${col}$2:${col}$500,MATCH(1,INDEX(({RMS}$A$2:$A$500={PDc})*'
                                      f'({RMS}$H$2:$H$500="{line}"),0),0)),"")')
        ws.row_dimensions[r0].height = 30
        put(f"B{r0}", pd["pd"], font=Font(name=F, bold=True, size=18, color=NAVY), align=Alignment(vertical="center"))
        merge(f"C{r0}:I{r0}", "ใบคำนวณต้นทุนสินค้า  ·  Product Costing Sheet", font=Font(name=F, bold=True, size=14, color=NAVY), align=CENTER)
        put(f"M{r0}", f"=MATCH(B{r0},{OVS}$A:$A,0)")
        merge(f"J{r0}:K{r0}", f'=IF(COUNTIFS({OSS}$A:$A,{PDc},{OSS}$L:$L,"In progress")>0,"In progress","Complete")',
              font=Font(name=F, bold=True, size=10), align=CENTER)
        status_cf(f"J{r0}:K{r0}", f"$J${r0}")
        merge(f"B{r0+1}:K{r0+1}", f'={ov(4)}&"   ·   ใบสั่งงาน "&{os_val("C", body_code)}&"   ·   ตัดผ้า "'
              f'&TEXT(_xlfn.MINIFS({CSS}$B:$B,{CSS}$A:$A,{PDc}),"dd/mm/yyyy")&" – "&TEXT(_xlfn.MAXIFS({CSS}$B:$B,{CSS}$A:$A,{PDc}),"dd/mm/yyyy")',
              font=Font(name=F, size=10, color="595959"), align=Alignment(vertical="center"))
        for col in "BCDEFGHIJK":
            ws[f"{col}{r0+1}"].border = Border(bottom=med_navy)
        k = r0 + 3
        tiles = [("B", "C", "ต้นทุน / ตัว", f"={ov(pu_total)}", MONEY, f'="รวม "&TEXT({ov(tt_total)},"#,##0.00")&" บาท"'),
                 ("D", "E", "ราคาขาย / ตัว", f"={ov(pu_price)}", MONEY, f'="รวม "&TEXT({ov(tt_price)},"#,##0.00")&" บาท"'),
                 ("G", "H", "Gross Margin / ตัว", f"={ov(pu_margin)}", MONEY, f'="รวม "&TEXT({ov(tt_margin)},"#,##0.00")&" บาท"'),
                 ("I", "K", "Margin %", f'=IF(N({ov(pu_price)})=0,"",{ov(pu_margin)}/{ov(pu_price)})', "0.0%", '="ของราคาขาย"')]
        for c1, c2, label, f_val, fmt, f_sub in tiles:
            merge(f"{c1}{k}:{c2}{k}", label, font=LBL, fill=TILE_FILL, align=LEFT)
            merge(f"{c1}{k+1}:{c2}{k+1}", f_val, font=Font(name=F, bold=True, size=18, color=NAVY), fill=TILE_FILL, fmt=fmt, align=LEFT)
            merge(f"{c1}{k+2}:{c2}{k+2}", f_sub, font=Font(name=F, size=9, color="595959"), fill=TILE_FILL, align=LEFT)
            for rr in range(k, k + 3):
                for col in range(ord(c1), ord(c2) + 1):
                    cell = ws[f"{chr(col)}{rr}"]
                    cell.fill = TILE_FILL
                    cell.border = Border(left=thin_navy if chr(col) == c1 else None, right=thin_navy if chr(col) == c2 else None,
                                         top=thin_navy if rr == k else None, bottom=thin_navy if rr == k + 2 else None)
        ws.row_dimensions[k + 1].height = 28
        for c1 in ("G", "I"):
            ws.conditional_formatting.add(f"{c1}{k+1}", CellIsRule(operator="lessThan", formula=["0"], font=Font(name=F, bold=True, size=18, color="C00000")))
            ws.conditional_formatting.add(f"{c1}{k+1}", CellIsRule(operator="greaterThan", formula=["0"], font=Font(name=F, bold=True, size=18, color="006100")))
        s = r0 + 7
        section(s, "B", "E", "ข้อมูลงาน   Order details")
        fields = [("ชื่อลูกค้า", txt(ov(2)), None), ("พนักงานขาย", txt(ov(3)), None), ("ชื่องาน", txt(ov(4)), None),
                  ("แบบเสื้อ", txt(os_val("D", body_code)), None), ("เลขที่ใบสั่งงาน", txt(os_val("C", body_code)), None),
                  ("เลขที่ใบตัดผ้า", f'=COUNTIF({CSS}$A:$A,{PDc})&" ใบ  (ดูแท็บ Cutting Summary)"', None),
                  ("เลขที่ใบสั่งซื้อผ้า (PO)", txt(f"INDEX({RMS}$B:$B,MATCH({PDc},{RMS}$A:$A,0))"), "0"),
                  ("บริษัท (ผ้า)", None, None), ("ชนิดผ้า", txt(ov(5)), None),
                  ("น้ำหนักผ้า (นน)", txt(f"INDEX({RMS}$D:$D,MATCH({PDc},{RMS}$A:$A,0))"), None),
                  ("คนพิมพ์ / รีด", txt(ov(6)), None), ("คนปัก", txt(ov(7)), None),
                  ("ORDER (ตัว)", f"={ov(AMT_COL)}", CNT), ("จำนวนตัวที่ตัด (เสื้อ)", f"={ov(AMT_COL + 1)}", CNT),
                  ("จำนวนริบที่ตัด", f"={ov(AMT_COL + 2)}", CNT)]
        for j, (label, f_val, fmt) in enumerate(fields):
            rr = s + 1 + j
            put(f"B{rr}", label, font=LBL, align=LEFT, border=Border(bottom=thin))
            merge(f"C{rr}:E{rr}", f_val, font=VAL, fmt=fmt, align=LEFT)
            for col in "CDE":
                ws[f"{col}{rr}"].border = Border(bottom=thin)
            if label == "บริษัท (ผ้า)":         # fabric supplier from PO.xlsx col C, looked up here so it can be in English
                po0 = next((m.get("po") for m in pd["rm"] if m.get("po")), None)
                ws[f"C{rr}"] = lookups.po_supplier(po0, pd["rm"][0]["tab"] if pd["rm"] else "69")
        left_end = s + len(fields)
        if body_codes:
            main_body = max(body_codes, key=lambda c: sum(p["pcs"] for p in pd["pages"] if p["code"] == c))
            body_codes = [main_body]
        sizes = sorted({sz for pg in pd["pages"] if pg["code"] in body_codes for sz, _, _ in pg["sizes"] if sz})
        section(s, "G", "K", "ขนาดเสื้อ   Sizes" + (f" ({body_codes[0]})" if body_codes else ""))
        header_cells(s + 1, [("G", "Size"), ("H", "จำนวน (ตัว)"), ("I", "สัดส่วน")])
        tr = s + 2 + len(sizes)
        for j, size in enumerate(sizes):
            rr = s + 2 + j
            put(f"G{rr}", size, font=VAL, align=CENTER, border=GRID)
            crit = "".join(f'+SUMIFS({SBS}$F:$F,{SBS}$A:$A,{PDc},{SBS}$D:$D,"{c}",{SBS}$E:$E,G{rr})' for c in body_codes) or "0"
            put(f"H{rr}", f"={crit.lstrip('+')}", fmt=CNT, align=RIGHT, border=GRID)
            put(f"I{rr}", f'=IF(N(H{tr})=0,"",H{rr}/H{tr})', fmt="0.0%", align=RIGHT, border=GRID)
        put(f"G{tr}", "รวม", font=VAL, fill=TOTAL_FILL, align=CENTER, border=GRID)
        put(f"H{tr}", f"=SUM(H{s+2}:H{tr-1})" if sizes else 0, font=VAL, fill=TOTAL_FILL, fmt=CNT, align=RIGHT, border=GRID)
        put(f"I{tr}", f"=SUM(I{s+2}:I{tr-1})" if sizes else "", font=VAL, fill=TOTAL_FILL, fmt="0.0%", align=RIGHT, border=GRID)
        if sizes:
            ws.conditional_formatting.add(f"I{s+2}:I{tr-1}", DataBarRule(start_type="num", start_value=0, end_type="num", end_value=1, color="8EA9DB"))
        cs0 = tr + 2
        section(cs0, "G", "K", "สถานะการตัด   Cutting status")
        header_cells(cs0 + 1, [("G", "Fabric"), ("H", "Order"), ("I", "Cut"), ("J", "Cut vs Order"), ("K", "Status")])
        for j, code in enumerate(codes):
            rr = cs0 + 2 + j
            put(f"G{rr}", pd["labels"][code].replace("Rib (cuff + neck)", "Rib"), align=LEFT, border=GRID)
            put(f"H{rr}", f"={os_val('I', code)}", fmt=CNT, align=RIGHT, border=GRID)
            put(f"I{rr}", f"={os_val('J', code)}", fmt=CNT, align=RIGHT, border=GRID)
            put(f"J{rr}", f"={os_val('K', code)}", fmt="0.0%", align=RIGHT, border=GRID)
            put(f"K{rr}", f"={os_val('L', code)}", font=Font(name=F, size=9, bold=True), align=CENTER, border=GRID)
        status_cf(f"K{cs0+2}:K{cs0+1+len(codes)}", f"K{cs0+2}")
        right_end = cs0 + 1 + len(codes)
        c0 = max(left_end, right_end) + 2
        section(c0, "B", "K", "ต้นทุน   Cost breakdown")
        header_cells(c0 + 1, [("B", "รายละเอียด"), ("C", "ต้นทุน / ตัว"), ("D", "เป็นเงินทั้งสิ้น"), ("E", "% ต้นทุน")])
        merge(f"G{c0+1}:K{c0+1}", "ที่มา / หมายเหตุ", font=Font(name=F, bold=True, size=9, color="FFFFFF"), fill=HEAD_FILL, align=CENTER)
        ws[f"F{c0+1}"].fill = HEAD_FILL
        tot_row = c0 + 2 + n_items
        kg = lambda line: f'SUMIFS({RMS}$F:$F,{RMS}$A:$A,{PDc},{RMS}$H:$H,"{line}")'
        notes = {
            "ต้นทุนผ้า": f'=IF({kg("ต้นทุนผ้า")}=0,"",IF(COUNTIFS({RMS}$A:$A,{PDc},{RMS}$H:$H,"ต้นทุนผ้า")>1,COUNTIFS({RMS}$A:$A,{PDc},{RMS}$H:$H,"ต้นทุนผ้า")&" รายการ (หลาย PO / ราคา)  ·  ดูตาราง ผ้าที่ใช้ ด้านล่าง","PO "&{first_rm("B","ต้นทุนผ้า")}&"  ·  "&TEXT({kg("ต้นทุนผ้า")},"#,##0.00")&" "&IF({first_rm("I","ต้นทุนผ้า")}="yd","หลา","กก.")&" × "&TEXT({first_rm("C","ต้นทุนผ้า")},"0.00")&" บาท/"&IF({first_rm("I","ต้นทุนผ้า")}="yd","หลา","กก.")))',
            "ต้นทุนริบ": f'=IF({kg("ต้นทุนริบ")}=0,"","PO "&{first_rm("B","ต้นทุนริบ")}&"  ·  "&TEXT({kg("ต้นทุนริบ")},"#,##0.00")&" "&IF({first_rm("I","ต้นทุนริบ")}="yd","หลา","กก.")&" ("&COUNTIFS({RMS}$A:$A,{PDc},{RMS}$H:$H,"ต้นทุนริบ")&" สี) × "&TEXT({first_rm("C","ต้นทุนริบ")},"0.00")&" บาท/"&IF({first_rm("I","ต้นทุนริบ")}="yd","หลา","กก."))',
            "ต้นทุนรีด/พิมพ์": f'=IF({ov(6)}="","",{ov(6)}&"  ·  "&TEXT({ov(pu_start + 2)},"0.00")&" บาท/ตัว")',
            "ต้นทุนปัก": f'=IF({ov(7)}="","",{ov(7)}&"  ·  "&TEXT({ov(pu_start + 3)},"0.00")&" บาท/ตัว")',
        }
        for ki, item in enumerate(ITEMS):
            rr = c0 + 2 + ki
            put(f"B{rr}", item, align=LEFT, border=GRID)
            put(f"C{rr}", f"=N({ov(pu_start + ki)})", fmt=MONEY, align=RIGHT, border=GRID)
            put(f"D{rr}", f"=N({ov(tt_start + ki)})", fmt=MONEY, align=RIGHT, border=GRID)
            put(f"E{rr}", f'=IF(N(D{tot_row})=0,"",IF(D{rr}=0,"",D{rr}/D{tot_row}))', fmt="0.0%", align=RIGHT, border=GRID)
            merge(f"G{rr}:K{rr}", notes.get(item, pd["item_notes"].get(item, "")), font=Font(name=F, size=9, color="595959"), align=LEFT)
            for col in "GHIJK":
                ws[f"{col}{rr}"].border = Border(bottom=thin)
        ws.conditional_formatting.add(f"E{c0+2}:E{tot_row-1}", DataBarRule(start_type="num", start_value=0, end_type="num", end_value=1, color="8EA9DB"))
        rows = [("รวมต้นทุน", f"={ov(pu_total)}", f"={ov(tt_total)}", f'=IF(N(D{tot_row})=0,"",1)', ""),
                ("ราคาขาย", f"={ov(pu_price)}", f"={ov(tt_price)}", "", pd["item_notes"].get("ราคาขาย", "")),
                ("Gross Margin", f"={ov(pu_margin)}", f"={ov(tt_margin)}", f'=IF(N(D{tot_row+1})=0,"",D{tot_row+2}/D{tot_row+1})', "Margin % ของราคาขาย")]
        for j, (label, f_pu, f_tt, f_pct, note) in enumerate(rows):
            rr = tot_row + j
            bold = Font(name=F, size=10, bold=True, color=NAVY if label != "ราคาขาย" else "000000")
            for col, v, fmt, al in (("B", label, None, LEFT), ("C", f_pu, MONEY, RIGHT), ("D", f_tt, MONEY, RIGHT), ("E", f_pct, "0.0%", RIGHT)):
                put(f"{col}{rr}", v, font=bold, fill=TOTAL_FILL, fmt=fmt, align=al,
                    border=Border(left=thin, right=thin, bottom=thin, top=med_navy if j == 0 else thin))
            merge(f"G{rr}:K{rr}", note, font=Font(name=F, size=9, color="595959"), align=LEFT)
        gm = f"B{tot_row+2}:E{tot_row+2}"
        ws.conditional_formatting.add(gm, FormulaRule(formula=[f"$D${tot_row+2}>0"], fill=GREEN))
        ws.conditional_formatting.add(gm, FormulaRule(formula=[f"$D${tot_row+2}<0"], fill=ORANGE))
        f0 = tot_row + 4
        section(f0, "B", "K", "ผ้าที่ใช้   Fabric used")
        header_cells(f0 + 1, [("B", "Inventory Code"), ("C", "PO"), ("D", "ราคา / หน่วย"), ("E", "ใช้"), ("G", "เป็นเงิน"),
                              ("H", "ตัดได้ (ตัว)"), ("I", "ตัว / หน่วย"), ("J", "ใช้ / ตัว"), ("K", "ผ้าเหลือคืน")])
        ws[f"F{f0+1}"].fill = HEAD_FILL
        for j, rmr in enumerate(pd["rm"]):
            rr = f0 + 2 + j
            code, R_ = rmr["code"], rmr["row"]
            unit_of[code] = rmr.get("unit", "kg")
            is_extra = rmr.get("qty") is not None
            for col, v, fmt, al in [("B", code + (" *" if is_extra else ""), None, LEFT), ("C", f'=IF({RMS}B{R_}="","—",{RMS}B{R_})', "0", CENTER),
                                    ("D", f"={RMS}C{R_}", MONEY, RIGHT), ("E", f"={RMS}F{R_}", f'#,##0.00 "{UNIT_TH[unit_of[code]]}"', RIGHT),
                                    ("G", f"={RMS}G{R_}", MONEY, RIGHT),
                                    ("H", "" if is_extra else f'=SUMIFS({CSS}$P:$P,{CSS}$A:$A,{PDc},{CSS}$H:$H,"{code}")', CNT, RIGHT),
                                    ("I", f'=IF(N(E{rr})=0,"",H{rr}/E{rr})', "0.00", RIGHT),
                                    ("J", f'=IF(N(H{rr})=0,"",E{rr}/H{rr})', f'0.0000 "{UNIT_TH[unit_of[code]]}"', RIGHT),
                                    ("K", "" if is_extra else f'=SUMIFS({CSS}$N:$N,{CSS}$A:$A,{PDc},{CSS}$H:$H,"{code}")', f'#,##0.00 "{UNIT_TH[unit_of[code]]}"', RIGHT)]:
                put(f"{col}{rr}", v, fmt=fmt, align=al, border=GRID)
        ft = f0 + 2 + len(pd["rm"])
        mixed = len({r.get("unit", "kg") for r in pd["rm"]}) > 1
        if any(r.get("qty") is not None for r in pd["rm"]):
            merge(f"B{ft+1}:K{ft+1}", "* วัสดุเพิ่มเติมที่ไม่อยู่ใน NT ของใบตัดผ้า (ดูหมายเหตุในแท็บ Raw Material Cost)", font=Font(name=F, size=8, italic=True, color="808080"), align=LEFT)
            ft_note = 1
        else:
            ft_note = 0
        for col, v, fmt, al in (("B", "รวม" + (" (กก. + หลา)" if mixed else ""), None, LEFT), ("E", "" if mixed else f"=SUM(E{f0+2}:E{ft-1})", "#,##0.00", RIGHT),
                                ("G", f"=SUM(G{f0+2}:G{ft-1})", MONEY, RIGHT), ("K", "" if mixed else f"=SUM(K{f0+2}:K{ft-1})", "#,##0.00", RIGHT)):
            put(f"{col}{ft}", v, font=VAL, fill=TOTAL_FILL, fmt=fmt, align=al, border=GRID)
        for col in "CDHIJ":
            ws[f"{col}{ft}"].fill, ws[f"{col}{ft}"].border = TOTAL_FILL, GRID
        k0 = ft + 2 + ft_note
        section(k0, "B", "K", "ตรวจสอบ   Checks")
        n_cs, ok_nt = f"COUNTIF({CSS}$A:$A,{PDc})", f"COUNTIFS({CSS}$A:$A,{PDc},{CSS}$S:$S,0)"
        sz_tot, cut_tot = f"SUMIFS({SBS}$F:$F,{SBS}$A:$A,{PDc})", f"SUMIFS({CSS}$P:$P,{CSS}$A:$A,{PDc})"
        low = f"COUNTIFS('Stack Weights'!$A:$A,{PDc},'Stack Weights'!$H:$H,\"<0.97\")"
        nowt = f'COUNTIFS({RMS}$A:$A,{PDc},{RMS}$D:$D,"<>")'
        noprice = f'COUNTIFS({RMS}$A:$A,{PDc},{RMS}$C:$C,"")'
        checks = [(f'=IF({ok_nt}={n_cs},"✓","⚠")', f'={ok_nt}&" / "&{n_cs}&" ใบตัดผ้า: น้ำหนักพับรวม − ผ้าเหลือ = NT"&IF({ok_nt}={n_cs},""," (ดูคอลัมน์ Check ในแท็บ Cutting Summary)")'),
                  (f'=IF({sz_tot}={cut_tot},"✓","⚠")', f'="Size Breakdown รวม "&TEXT({sz_tot},"#,##0")&" ชิ้น = จำนวนตัดทุกใบตัดผ้า (เสื้อ + ริบ) "&TEXT({cut_tot},"#,##0")&" ชิ้น"'),
                  (f'=IF({noprice}=0,"✓","⚠")', f'=IF({noprice}=0,"ราคาผ้าครบทุกรหัส (จาก PO.xlsx)",{noprice}&" รหัสผ้ายังไม่มีราคา (ไม่พบ PO + รหัสใน PO.xlsx)")'),
                  (f'=IF({low}=0,"✓","•")', f'={low}&" ค่าน้ำหนักพับที่อ่านจากลายมือมีความมั่นใจต่ำกว่า 97% (สีส้มในแท็บ Stack Weights)"'),
                  (f'=IF({nowt}=0,"•","✓")', f'=IF({nowt}=0,"ยังไม่มีข้อมูลน้ำหนักผ้า (นน)","มีข้อมูลน้ำหนักผ้า")')]
        for j, (f_icon, f_text) in enumerate(checks):
            rr = k0 + 1 + j
            put(f"B{rr}", f_icon, font=Font(name=F, size=11, bold=True), align=Alignment(horizontal="right", vertical="center"))
            merge(f"C{rr}:K{rr}", f_text, font=Font(name=F, size=9), align=LEFT)
            ws.conditional_formatting.add(f"B{rr}", FormulaRule(formula=[f'B{rr}="✓"'], font=Font(color="006100", bold=True)))
            ws.conditional_formatting.add(f"B{rr}", FormulaRule(formula=[f'B{rr}="⚠"'], font=Font(color="C00000", bold=True)))
        end = k0 + len(checks) + 2
        merge(f"B{end}:K{end}", f"สร้างจากแท็บ Overview / Order Summary / Cutting Summary / Raw Material Cost / Size Breakdown  ·  "
              f"แหล่งข้อมูล: {pd['source']}, PO.xlsx, Inventory Map", font=Font(name=F, size=8, italic=True, color="808080"), align=LEFT)
        return end

    r0, end = 2, 1
    for pd in sorted(pds, key=lambda p: p["pd"]):
        end = block(r0, pd)
        ws.row_breaks.append(Break(id=end))
        r0 = end + 2
    ws.print_area = f"A1:L{end}"
    ws.page_setup.paperSize, ws.page_setup.orientation = ws.PAPERSIZE_A4, "portrait"
    ws.page_setup.fitToWidth, ws.page_setup.fitToHeight = 1, 0
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    ws.print_options.horizontalCentered = True
    ws.page_margins.left = ws.page_margins.right = 0.4
    ws.page_margins.top = ws.page_margins.bottom = 0.5
    return ws

cost_sheets = [make_cost_sheet(name, pds) for name, pds in sorted(cost_tabs.items(),
               key=lambda kv: (kv[0][-2:], list(calendar.month_abbr).index(kv[0].split()[1])))]

# ================= Read Me =================
ws4 = wb.create_sheet("Read Me")
lines = [
    ("Source", "PD packages: " + ", ".join(f"{pd['pd']} ({pd['source']})" for pd in PDS)),
    ("Tabs", "Cost <Mon YY>: printable costing sheet, one A4 block per PD of that month. Overview: one row per PD (costs, price, "
             "margin). Raw Material Cost: fabric PO, price, kg used per PD × inventory code. Order Summary: one row per PD × fabric "
             "line. Cutting Summary: one row per cutting order. Size Breakdown: pieces per size. Stack Weights: one row per stack (พับที่)."),
    ("Dates", "Converted from Thai Buddhist year (69 = 2569 BE) to Gregorian (2026)."),
    ("Blank weights", "A dash (—) or arrow in the weight column means 0 kg; those stacks are listed with a blank weight and a note."),
    ("Confidence", "How sure the handwritten number was read correctly. Every sheet was checked: NT = stack total − leftover. 97% = "
                   "clear reading on a sheet that reconciles; 90% = clear reading on a sheet that does not fully reconcile; ≤ 80% = "
                   "ambiguous digit (see Notes). Light orange = below 97% confidence, inferred, or transcribed but not yet confirmed."),
    ("Formulas", "All roll-ups match on PD + inventory code. Cutting Summary I = Inventory Map lookup; K = digits of J; O = stack "
                 "total − leftover; Q = pieces ÷ NT; grey S = O − NT. Raw Material Cost C = price from PO.xlsx (PO # + code). Overview: "
                 "fabric/rib per unit = Raw Material Cost total ÷ Order Amount; ปก–อื่นๆ are order totals (per unit = total ÷ order); "
                 "รีด/พิมพ์, ปัก, ค่าแรง are per unit (total = per unit × order). Blank cost = no cost for that item."),
    ("Sizes", "Only the size numbers (e.g. 48x30). A written count is used; otherwise all จำนวนตัด is assumed to be that size."),
]
ws4.column_dimensions["A"].width, ws4.column_dimensions["B"].width = 16, 120
for i, (k, v) in enumerate(lines, start=1):
    ws4.cell(row=i, column=1, value=k).font = Font(name=F, bold=True, size=10)
    c = ws4.cell(row=i, column=2, value=v)
    c.font, c.alignment = BODY, Alignment(vertical="top")

wb._sheets = cost_sheets + [wsO, wsR, ws1, ws3, wsS, ws2, ws4]
wb.active = 0
untranslated = english.translate_workbook(wb)          # English-only output (Settings/english.json)
side["untranslated"] = sorted(untranslated)
wb.save(OUT)
side["cost_tabs"] = [ws.title for ws in cost_sheets]
with open(SIDECAR, "w", encoding="utf-8") as fh:
    json.dump(side, fh, ensure_ascii=False, indent=1)
print("saved", OUT, "| PDs:", [pd["pd"] for pd in PDS], "| cutting orders:", len(ALLPAGES), "| stack rows:", last2 - 1,
      "| cost tabs:", side["cost_tabs"])
for pd in PDS:
    for msg in pd["issues"]:
        print("ISSUE", pd["pd"], "-", msg)
