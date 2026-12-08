"""Normalised multi-PD data model.

PD69-9/18 comes from data.py plus every override the user confirmed in this session; other PDs come from
pdin/pd_<file>.py dicts written by the transcription agents (schema in pdin/CONVENTIONS.md)."""
import datetime, glob, importlib.util, os, re

HERE = os.path.dirname(os.path.abspath(__file__))
import sys
sys.path.insert(0, HERE)
import config
import data as d918

ITEMS = ["ต้นทุนผ้า", "ต้นทุนริบ", "ต้นทุนรีด/พิมพ์", "ต้นทุนปัก", "ต้นทุนปก", "ต้นทุนกระดุม", "ต้นทุนซิป",
         "ต้นทุนห่วง", "ต้นทุนเทปสะท้อนแสง", "ต้นทุนเชือก", "ต้นทุนอื่นๆ", "ค่าแรง"]
TOTAL_ITEMS = ITEMS[4:11]
DASH = "Dash (—) on sheet = 0 kg, left blank"
COLOURS = {"W": "white", "B": "black", "R": "red", "O": "orange", "GR": "green", "BL": "blue", "DB": "navy",
           "GY": "grey", "Y": "yellow", "V": "purple", "P": "pink", "PC": "pink", "BR": "brown", "BS": "sky blue",
           "OB": "orange", "OS": "orange", "RPB": "maroon"}


def be_date(dt):
    dd, mm, be = dt
    return datetime.date(be - 543, mm, dd)


def stacks(pg):
    w = pg["w"]
    items = list(w.items()) if isinstance(w, dict) else [(i + 1, v) for i, v in enumerate(w)]
    items += list((pg.get("extra") or {}).items())
    return sorted(items, key=lambda x: x[0])


def is_rib(code):
    return bool(re.match(r"^R(PL|CS|TK|CM|IB)", code or ""))


def colour(code):
    seg = code.split("/", 1)[1].split("-")[0] if "/" in code else code
    seg = seg.replace("(LAB)", "").replace("(LAB", "")
    m = re.match(r"[A-Z]+", seg)
    key = m.group(0) if m else seg
    return COLOURS.get(key, COLOURS.get(key[:2], COLOURS.get(key[:1], seg)))


def recon(pg):
    tot = round(sum(w for _, w in stacks(pg) if w is not None), 2)
    return round(tot - (pg.get("left") or 0) - pg["nt"], 2)


# ---------------------------------------------------------------- PD69-9/18 (session-confirmed)
def _pd918():
    over = {
        (2, 5): (0.80, "Middle digit overwritten (23.72 vs 23.92); 23.72 makes the sheet reconcile with NT"),
        (3, 14): (0.75, "Last digit unclear (23.62 vs 23.69); 23.62 makes the sheet reconcile with NT"),
        (5, 17): (0.60, "Sheet is 0.04 kg short of NT + leftover; this cell (23.71 vs 23.75) is the most likely misread"),
        (7, 30): (0.80, "Digit overwritten (23.72 vs 23.77); 23.77 makes the sheet reconcile with NT"),
        (8, 1): (0.93, "Written with comma as decimal mark"), (8, 2): (0.93, "Written with comma as decimal mark"),
        (8, 3): (0.93, "Written with comma as decimal mark"), (8, 4): (0.93, "Written with comma as decimal mark"),
        (8, 5): (0.93, "Written with comma as decimal mark"),
        (12, 24): (0.90, "Ink faded"),
        (14, 1): (0.90, "'2' resembles '9' (21.02 vs 21.09); 21.02 makes the sheet reconcile"),
        (16, 1): (0.80, "Second digit unclear (19.16 vs 19.96); 19.16 makes the sheet reconcile"),
        (16, 2): (0.80, "Last digit unclear (20.27 vs 20.24); 20.27 makes the sheet reconcile"),
        (16, 3): (0.90, "Read as 22.04 (16 plies, heavier roll)"),
    }
    blank = {(2, 1): DASH, (4, 28): DASH, (7, 1): DASH, (8, 34): DASH, (9, 20): DASH, (11, 1): DASH, (12, 13): DASH,
             (13, 2): DASH, (3, 20): "Arrow on sheet (same roll as stack 19 continued) = 0 kg, left blank"}
    nt_conf = {1: .98, 2: .85, 3: .95, 4: .97, 5: .92, 6: .97, 7: .95, 8: .93, 9: .93, 10: .98, 11: .97, 12: .97, 13: .97,
               14: .97, 15: .98, 16: .97, 17: .98, 18: .98}
    s3 = {
        1: "Leftover field shows '–' with a handwritten remark; recorded as 0",
        2: "3rd digit of NT overwritten (787.49 vs 789.49); 789.49 matches stack total − leftover. Leftover 9.92 kg reused as stack 1 on 946/47285",
        3: "NT written as 770.2",
        5: "Leftover 5.01 kg reused as stack 1 on 946/47286. Stack total − leftover is 0.04 kg below NT (see Stack Weights)",
        6: "Leftover field shows '–' with a handwritten remark; recorded as 0",
        7: "Leftover field shows '–' with a handwritten remark; recorded as 0",
        8: "NT digits partly unclear; value confirmed by stack total",
        9: "Last digit of เลขที่ covered by the blue PD mark; 47289 confirmed by the user (47285 is page 5; 47289 fits the date sequence). NT first digit unclear; confirmed by stack total",
        10: "Leftover field shows '–' with a handwritten remark; recorded as 0",
        11: "Leftover field shows '–' with a handwritten remark; recorded as 0",
        12: "Leftover field shows '–' with a handwritten remark; recorded as 0",
        13: "2nd digit of เลขที่ covered by the blue PD mark; 47801 inferred (book 957 = nos. 47801–47850)",
        14: "Rib fabric (cuff + neck), red", 15: "Rib fabric (cuff + neck), red/maroon; NT written in the stack-10 row",
        16: "Rib fabric (cuff + neck), orange", 17: "Rib fabric (cuff + neck), green; NT written in the stack-10 row",
        18: "Rib fabric (cuff + neck), green",
    }
    sizes = {1: [("46x29", None, "")], 2: [("46x29", None, "")],
             3: [("46x29", 2115, "Adult-size table"), ("46x29", 1557, "Child-size table")],
             4: [("46x29", 3042, "Adult-size table"), ("46x29", 558, "Child-size table")],
             5: [("48x30", None, "")], 6: [("48x30", None, "")], 7: [("46x29", None, "")], 8: [("46x29", None, "")],
             9: [("48x30", None, "")], 10: [("46x29", None, "")], 11: [("48x30", None, "")],
             12: [("48x30", 2208, "Adult-size table; count written in left margin"),
                  ("48x30", 1104, "Child-size table; count written in left margin")],
             13: [("48x30", None, "")], 14: [("46x29", None, "")], 15: [(None, None, "No size written on sheet")],
             16: [("46x29", None, "")], 17: [("46x29", None, "")], 18: [("46x29", None, "")]}
    cumulative = {1: 3600, 2: 7200, 3: 10872, 4: 14472, 5: 17672, 6: 20872, 7: 24472, 8: 28072, 9: 31272, 10: 32442,
                  11: 35642, 12: 38954, 13: 40058, 14: 20026, 15: 8816, 16: 10032, 17: 8968, 18: 10032}
    mark = {1: 9, 2: 9, 3: 9, 4: 9, 5: 8, 6: 8, 7: 9, 8: 9, 9: 8, 10: 9, 11: 8, 12: 8, 13: 8, 14: 76, 15: 76, 16: 76, 17: 76, 18: 76}
    reconciled = {1, 2, 3, 4, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18}
    pages = []
    for pg in d918.pages:
        p = pg["p"]
        q = dict(pg)
        q.update(work_order=d918.WO, cumulative=cumulative[p], mark=mark[p], sizes=sizes[p], nt_conf=nt_conf[p],
                 notes=s3.get(p, ""), default_conf=0.97 if p in reconciled else 0.90,
                 stack_conf={st: v for (pp, st), v in over.items() if pp == p},
                 blank_notes={st: v for (pp, st), v in blank.items() if pp == p},
                 cut_no_inferred=p in (9, 13),
                 cum_comment="Blank on the sheet. This is the first table of the order, so cumulative = its own cut pieces (3,600)." if p == 1 else None)
        pages.append(q)
    labels = {"PLI380/W-JST-72": "Body fabric", "RPL/R(LAB)-JST-32": "Rib (cuff + neck) – red",
              "RPL/O7-JST-32": "Rib (cuff + neck) – orange", "RPL/GR(LAB)-JST-32": "Rib (cuff + neck) – green"}
    po_note = ("PO 19457 (PO.xlsx tab '69': opened 7/9/69, job Customer 033, sales Sales A, Mill 01), which lists all four "
               "inventory codes of this order; confirmed by the user.")
    rm = []
    for code in labels:
        extra = (" Note: PO 19457 has only 800 kg ordered / 706.24 kg received of this code, but the cutting orders used "
                 "8,980 kg, so most body fabric likely came from other PLI380/W POs (19431, 19456, 19459 — all also "
                 "72.90/kg).") if code.startswith("PLI380") else ""
        rm.append(dict(code=code, line="ต้นทุนริบ" if is_rib(code) else "ต้นทุนผ้า", po=19457, tab="69", weight=None, unit="kg", po_note="",
                       po_comment=po_note + extra, po_confirmed=True))
    inputs = {  # field -> (value, comment, confirmed)
        "customer": ("Customer 033", "Customer provided by the user.", True),
        "sales": ("Sales A", "From PO.xlsx tab '69', PO 19457 (job Customer 033), SALES column; confirmed by the user.", True),
        "print_supplier": ("Supplier 06", "Name written above the Thai Machio logo on 946/47281 ('Supplier 06. 17'); confirmed by the user. "
                                    "No ใบรายละเอียดงาน in the scan, but every cutting order says พิมพ์ซับทั้งตัว, so this is the print "
                                    "supplier and 17/pc goes in ต้นทุนรีด/พิมพ์.", True),
        "ต้นทุนรีด/พิมพ์": (17, "Print cost per piece: '17' next to the supplier name above the logo on 946/47281. Confirmed by the user.", True),
        "ค่าแรง": (7.25, "Labour (ค่าแรง) per piece: '7.25' written above ใบสั่งตัด on 946/47281. Confirmed by the user.", True),
        "price": (49.5, "Selling price: 'ขาย 49.5' on the วันที่ row of 946/47281. Confirmed by the user.", True),
        "ต้นทุนอื่นๆ": (12000, "ค่ารถ 12,000 (one-time logistics) written at the top of 946/47281; entered as an order total "
                              "in ต้นทุนอื่นๆ as instructed by the user.", True),
    }
    notes = {"ต้นทุนอื่นๆ": "ค่ารถ 12,000 (ค่าขนส่ง ครั้งเดียว)", "ค่าแรง": "เขียนบนใบสั่งตัด 946/47281",
             "ราคาขาย": "\"ขาย 49.5\" บนใบสั่งตัด 946/47281"}
    return dict(pd=d918.PK, source="20261130094225.pdf", work_order=d918.WO, pages=pages, labels=labels, rm=rm,
                inputs=inputs, item_notes=notes, issues=[])


# ---------------------------------------------------------------- agent-transcribed PDs
def _load(path):
    spec = importlib.util.spec_from_file_location(os.path.basename(path)[:-3], path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.PD


def _po_override(pd, code):
    """Fabric PO per code when a PD uses several fabric POs (Settings/materials.json → po_by_code)."""
    x = (config.load_settings("materials").get(pd) or {}).get("po_by_code", {}).get(code)
    return (x["po"], x.get("note", "")) if x else None


def _from_agent(raw):
    pd = raw["pd"]
    job = raw.get("job") or {}
    top = raw.get("top_notes") or {}
    pages, skipped = [], []
    for i, pg in enumerate(raw["pages"]):
        if not pg.get("code") or pg.get("nt") is None:
            skipped.append(f"Cutting order {pg.get('book')}/{pg.get('no')} ({pg.get('section') or ''}) left out of the workbook: "
                           f"no inventory code / NT on the sheet ({pg.get('pcs')} pcs). {pg.get('notes') or ''}"[:400])
            continue
        q = dict(pg)
        q["pdf_page"] = pg.get("p")
        q["p"] = i + 1
        q["left"] = pg.get("left") or 0
        q.setdefault("extra", {})
        q.setdefault("sizes", [(None, None, "No size written on sheet")])
        q["work_order"] = pg.get("work_order") or job.get("work_order")
        q["nt_conf"] = pg["nt_conf"] if pg.get("nt_conf") is not None else 0.95
        q["default_conf"] = 0.97 if abs(recon(q)) < 0.005 else 0.90
        q["stack_conf"] = {int(k): v for k, v in (pg.get("stack_conf") or {}).items()}
        q["blank_notes"] = {}
        q["cut_no_inferred"] = "infer" in (pg.get("notes") or "").lower()
        q["cum_comment"] = None
        q["type"] = pg.get("type") or ""
        q["detail"] = pg.get("detail") or ""
        q["amount"] = pg.get("amount") or ""
        q["name"] = pg.get("name") or job.get("job_name") or ""
        txt_ = (pg.get("notes") or "") + " " + " ".join(map(str, (raw.get("issues") or [])))
        q["unit"] = pg.get("unit") or ("yd" if ("หลา" in txt_ or "yard" in txt_.lower()) else "kg")
        q["notes"] = ((f"[{pg['section']}] " if pg.get("section") else "") + (pg.get("notes") or ""))
        if pg.get("extra_components"):
            q["notes"] += " | Extra components not in NT: " + "; ".join(f"{c.get('label')}: {c.get('yd')} yd for {c.get('pcs')} pcs" for c in pg["extra_components"])
        pages.append(q)
    codes = list(dict.fromkeys(p["code"] for p in pages))
    body = [c for c in codes if not is_rib(c)]
    labels = {}
    for c in codes:
        if is_rib(c):
            labels[c] = f"Rib – {colour(c)}"
        else:
            labels[c] = "Body fabric" if len(body) == 1 else f"Body fabric – {colour(c)}"
    po_job = job.get("fabric_po")
    packs = {p.get("code"): p for p in (raw.get("packing") or []) if p.get("code")}
    rm = []
    for c in codes:
        pk = packs.get(c, {})
        po = pk.get("po") or po_job
        ovr = _po_override(pd, c)
        if ovr:
            po = ovr[0]
        unit = next((p["unit"] for p in pages if p["code"] == c), "kg")
        rm.append(dict(code=c, line="ต้นทุนริบ" if is_rib(c) else "ต้นทุนผ้า", po=po, unit=unit, po_note=ovr[1] if ovr else "",
                       tab=str(pk.get("po_year") or job.get("fabric_po_year") or "69"),
                       weight=pk.get("swatch_weight"),
                       po_comment=("Fabric PO from " + ("the packing list" if pk.get("po") else "ใบรายละเอียดงาน (PO.NO.)")
                                   + f"; transcribed from {raw.get('source_pdf')} — not yet confirmed. " + (ovr[1] if ovr else "")) if po else
                       "No fabric PO found in the scan.", po_confirmed=False))
    src = raw.get("source_pdf")
    inputs = {}
    def add(field, value, where):
        if value not in (None, ""):
            inputs[field] = (value, f"Transcribed from {src}: {where}. Not yet confirmed.", False)
    add("customer", job.get("customer"), "ชื่อลูกค้า on ใบสั่งงาน")
    add("sales", job.get("sales"), "name above the logo on ใบสั่งงาน")
    print_sup = job.get("print_supplier")
    emb_sup = job.get("emb_supplier")
    add("print_supplier", print_sup, "ใบรายละเอียดงาน, พิมพ์ circled")
    add("emb_supplier", emb_sup, "ใบรายละเอียดงาน, ปัก circled")
    add("ต้นทุนรีด/พิมพ์", job.get("print_price"), "ราคา on ใบรายละเอียดงาน (พิมพ์)")
    add("ต้นทุนปัก", job.get("emb_price"), "ราคา on ใบรายละเอียดงาน (ปัก)")
    if not print_sup and not emb_sup and top.get("supplier_name"):   # name above the logo, form missing
        add("print_supplier", top.get("supplier_name"), "name above the Thai Machio logo on the cutting order (ปัก/พิมพ์ not stated)")
        add("ต้นทุนรีด/พิมพ์", top.get("supplier_price"), "price next to the name above the logo")
    add("ค่าแรง", top.get("labour"), "number above ใบสั่งตัด")
    sell_top, sell_job = top.get("sell"), job.get("selling_price")
    add("price", sell_top if sell_top is not None else sell_job,
        "'ขาย' on the วันที่ row" if sell_top is not None else "ราคาขาย on ใบรายละเอียดงาน")
    issues = list(raw.get("issues") or []) + skipped
    if sell_top is not None and sell_job is not None and abs(float(sell_top) - float(sell_job)) > 1e-9:
        issues.append(f"Selling price differs: ขาย {sell_top} on the cutting order vs ราคาขาย {sell_job} on ใบรายละเอียดงาน")
    for item, v in (top.get("totals") or {}).items():
        if item in TOTAL_ITEMS:
            add(item, v, f"'{item.replace("ต้นทุน", "")}' total written at the top of the cutting order")
        else:
            issues.append(f"Top-of-sheet amount not mapped to a cost line: {item} = {v}")
    notes = {}
    if top.get("labour") is not None:
        notes["ค่าแรง"] = "เขียนบนใบสั่งตัด"
    if sell_top is not None:
        notes["ราคาขาย"] = f'"ขาย {sell_top:g}" บนใบสั่งตัด' + (" = ราคาขาย ในใบรายละเอียดงาน" if sell_job is not None and float(sell_job) == float(sell_top) else "")
    elif sell_job is not None:
        notes["ราคาขาย"] = f"ราคาขาย {float(sell_job):g} ในใบรายละเอียดงาน"
    for item in TOTAL_ITEMS:
        if item in inputs:
            notes[item] = f"{item.replace("ต้นทุน", "")} {float(inputs[item][0]):,.2f} (ยอดรวม เขียนบนใบสั่งตัด)"
    return dict(pd=pd, source=src, work_order=job.get("work_order") or (pages[0].get("work_order") if pages else None), pages=pages,
                labels=labels, rm=rm, inputs=inputs, item_notes=notes, issues=issues, job=job, top=top)


def map_prices(path=None):
    """Unit price from the Inventory Map 'Original' text (qty, unit price, value) — a 1 Jul 2025 stock valuation."""
    import openpyxl
    out = {}
    ws = openpyxl.load_workbook(path or config.MAP_FILE, read_only=True, data_only=True)["Master"]
    for r in ws.iter_rows(min_row=5, values_only=True):
        if isinstance(r[3], str) and isinstance(r[1], str):
            nums = re.findall(r"[\d,]+\.\d+", r[1])
            if len(nums) >= 3:
                out[r[3].strip().replace(" ", "")] = float(nums[-2].replace(",", ""))
    return out


def load_all(pdin_dir=None):
    """All PDs with every confirmation/rule from Settings/ applied."""
    pdin_dir = pdin_dir or config.TRANSCRIPTS
    names = config.load_settings("names")
    policy = config.load_settings("policy")
    confs = {} if os.environ.get("TM_NO_CONFIRMATIONS") else config.load_settings("confirmations")
    materials = config.load_settings("materials")
    tol = policy.get("reconcile_tolerance_kg", 0.005)
    price_over = {(x["pd"], x["code"]): x["price"] for x in policy.get("price_overrides", [])}
    name_fix = names.get("customer_name_fixes", {})
    pds = [_pd918()]
    files = sorted(glob.glob(os.path.join(pdin_dir, "pd_*.py"))) if pdin_dir != config.TRANSCRIPTS else config.transcript_files()
    for f in files:
        try:                                   # one broken transcription must not stop the whole pipeline
            pd_ = _from_agent(_load(f))
            if pd_["pages"]:
                pds.append(pd_)
            else:
                print(f"WARNING: {os.path.basename(f)} has no usable cutting orders — skipped", file=sys.stderr)
        except Exception as e:
            print(f"WARNING: {os.path.basename(f)} could not be loaded ({type(e).__name__}: {e}) — skipped", file=sys.stderr)
    mp = map_prices()
    for pd in pds:
        P = pd["pd"]
        c = confs.get(P) or {}
        for pg in pd["pages"]:
            pg["pd"] = P
        for rm in pd["rm"]:
            rm["qty"] = None
        for x in (materials.get(P) or {}).get("extra", []):
            pd["rm"].append(dict(code=x["code"], line=x["line"], po=x["po"], tab=policy.get("po_tab_default", "69"), weight=None,
                                 unit=x["unit"], qty=x["qty"], po_note="", po_confirmed=False, extra_note=x["note"],
                                 po_comment=(f"PO {x['po']} (same PO as the main fabric of this colour)." if x["po"] else
                                             "No PO for this material (stock); price falls back to the Inventory Map.")))
            pd["issues"].append("Extra material added to Raw Material Cost: " + x["note"])
        for rm in pd["rm"]:
            rm["map_price"] = mp.get(rm["code"].replace(" ", ""))
            rm["price_override"] = price_over.get((P, rm["code"]))
        for field, val in (c.get("inputs") or {}).items():
            pd["inputs"][field] = (val, "Confirmed by the user.", True)
        for field in c.get("inputs_confirmed", []):
            if field in pd["inputs"]:
                v, cm, _ = pd["inputs"][field]
                pd["inputs"][field] = (v, cm.replace("Not yet confirmed.", "Confirmed by the user."), True)
        for rm in pd["rm"]:
            po_set = (c.get("po") or {}).get(rm["code"])          # PO confirmed/corrected per code in the review page
            if po_set is not None:
                rm["po"], rm["po_confirmed"] = po_set, True
                rm["po_comment"] = f"PO {po_set} confirmed by the user."
            qty_set = (c.get("extra_qty") or {}).get(rm["code"])
            if qty_set is not None and rm.get("qty") is not None:
                rm["qty"], rm["qty_confirmed"] = qty_set, True
            if c.get("po_confirmed") and rm.get("po"):
                rm["po_confirmed"] = True
                rm["po_comment"] = rm["po_comment"].replace("not yet confirmed", "confirmed by the user")
            if c.get("weight_confirmed"):
                rm["weight_confirmed"] = True
            if rm["code"] in c.get("extra_qty_confirmed", []) and rm.get("qty") is not None:
                rm["qty_confirmed"] = True
        for pg in pd["pages"]:
            fix = (c.get("cut_no_fix") or {}).get(cut_no(pg))      # corrected cutting-order number
            if fix:
                pg["book"], pg["no"] = fix.split("/", 1)
                pg["cut_no_inferred"] = False
            cno = cut_no(pg)
            if cno in (c.get("cumulative") or {}):
                pg["cumulative"], pg["cum_confirmed"] = c["cumulative"][cno], True
            if cno in (c.get("sizes_fix") or {}):
                pg["sizes"] = [(c["sizes_fix"][cno], n_, "Size confirmed by the user") if s is None else (s, n_, nt_)
                               for s, n_, nt_ in pg["sizes"]]
                pg["sizes_confirmed"] = True
            if cno in c.get("sizes_none", []):
                pg["sizes_confirmed"] = True
                pg["sizes"] = [(None, None, "No size written on the sheet (checked by the user)") if s is None else (s, n_, nt_)
                               for s, n_, nt_ in pg["sizes"]]
            if cno in c.get("cut_no_confirmed", []):
                pg["cut_no_inferred"] = False
                pg["notes"] = ((pg.get("notes") or "") + " Cutting order no. confirmed by the user.").strip()
            if cno in c.get("cumulative_confirmed", []):
                pg["cum_confirmed"] = True
            ntv = (c.get("nt") or {}).get(cno)
            if ntv is not None:
                old_nt = pg["nt"]
                pg["nt"], pg["nt_conf"] = ntv, 1.0
                if ntv != old_nt:
                    pg["notes"] = (f"NT {ntv:g} as written, confirmed by the user (was read as {old_nt:g}). "
                                   f"Stack total − leftover = {old_nt:g}, so the sheet itself is {old_nt - ntv:+.2f} off its NT. "
                                   + ("Leftover 9.92 kg reused as stack 1 on 946/47285" if cno == "946/47282" else ""))
                else:
                    pg["notes"] = ((pg.get("notes") or "") + " NT confirmed by the user.").strip()
            touched = False
            for st_s, val in ((c.get("stacks") or {}).get(cno) or {}).items():
                st = int(st_s)
                w = pg["w"]
                if isinstance(w, dict):
                    old = w.get(st); w[st] = val
                else:
                    old = w[st - 1]; w[st - 1] = val
                pg["stack_conf"][st] = (1.0, f"Checked against the paper sheet and confirmed by the user ({val:g}"
                                             + (f"; was read as {old:g}" if old not in (None, val) else "") + ")")
                touched = True
            if touched:
                diff = recon(pg)
                pg["default_conf"] = 0.97     # suspicious cell confirmed, so the other clear readings are trusted
                pending = [st for st, (cf, _) in pg["stack_conf"].items() if cf < 0.97]
                extra = ("Stack readings confirmed by the user; the sheet now reconciles." if abs(diff) < tol else
                         f"Stack readings confirmed by the user; still {diff:+.2f} off NT — stack(s) {', '.join(map(str, pending))} still to check."
                         if pending else
                         f"Stack readings confirmed by the user; the remaining {diff:+.2f} difference is on the sheet itself.")
                pg["notes"] = ((pg.get("notes") or "") + " " + extra).strip()
                if abs(diff) < tol:
                    pg["reconciles"], pg["recon_diff"] = True, 0.0
            for bad, good in name_fix.items():
                pg["name"] = (pg.get("name") or "").replace(bad, good)
    return pds


def cut_no(pg):
    return f"{pg['book']}/{pg['no']}"
