"""History database (Data/history.db, SQLite, English) for pricing recommendations and the chat panel.

Sources
  Reference/Cost69F.xlsx  — the user's own costing: one 36-row block per job per month tab ("Jan 69" …)  → jobs, job_fabrics, job_sizes
  Reference/PO.xlsx       — fabric purchase orders, one tab per Thai year (65–69)                       → po_lines
  the pipeline's PDs      — cutting orders / stacks / sizes transcribed from the scans                  → cutting_orders, stacks, sizes
Usage: python -I history.py            (rebuild)      python -I history.py --strings OUT.json  (list Thai strings for translation)"""
import sys, os, re, json, io, sqlite3, datetime, calendar, statistics, threading
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import config, english
from english import tr

COST69F = os.path.join(config.REFERENCE, "Cost69F.xlsx")
DB_PATH = os.path.join(config.DATA, "history.db")
TITLE = "ใบคำนวณต้นทุนสินค้า"
LINES = {  # Cost69F label → column
    "ต้นทุนผ้า": "cost_fabric", "ต้นทุนริบ": "cost_rib", "ต้นทุนรีด/พิมพ์": "cost_print", "ต้นทุนปัก": "cost_embroidery",
    "ต้นทุนปก": "cost_collar", "ต้นทุนกระดุม": "cost_buttons", "ต้นทุนซิป": "cost_zip", "ต้นทุนห่วง": "cost_loops",
    "ต้นทุนเทปสะท้อนแสง": "cost_reflective_tape", "ต้นทุนเชือก": "cost_cord", "ต้นทุนอื่นๆ": "cost_other", "ค่าแรง": "labour",
    "รวมต้นทุน": "total_cost", "ราคาขาย": "price", "Gross Margin": "margin",
}
COST_COLS = [c for c in LINES.values() if c.startswith("cost_")] + ["labour"]

# garment type / sleeve from the Thai job name (checked in this order)
GARMENT = [("ผ้ากันเปื้อน", "Apron"), ("โพกหัว", "Bandana"), ("แจ็ค", "Jacket"), ("แจ๊ค", "Jacket"), ("กั๊ก", "Vest"),
           ("ฮู้ด", "Hoodie"), ("การ์ว", "Lab coat / gown"), ("กาวน์", "Lab coat / gown"), ("กราว", "Lab coat / gown"),
           ("ชุดหมี", "Coverall"), ("เอี้ยม", "Overalls"), ("ปลอกแขน", "Arm sleeves"), ("ผ้าพันคอ", "Scarf"),
           ("ผ้าคลุม", "Cover cloth"), ("ชุด", "Uniform set"), ("คอจีน", "Mandarin-collar shirt"), ("ฮาวาย", "Hawaiian shirt"),
           ("โปโล", "Polo shirt"), ("คอปก", "Polo shirt"), ("ช๊อป", "Work shirt"), ("ช็อป", "Work shirt"), ("ช้อป", "Work shirt"),
           ("เชิ้ต", "Shirt"), ("เชิ๊ต", "Shirt"), ("คอวี", "V-neck T-shirt"), ("คอกลม", "Round-neck T-shirt"),
           ("กางเกง", "Trousers"), ("หมวก", "Cap"), ("กระเป๋า", "Bag"), ("ถุง", "Bag"), ("ผ้า", "Other textile"),
           ("เสื้อ", "T-shirt (other)")]
SLEEVE = [("แขนกุด", "Sleeveless"), ("แขนยาว", "Long"), ("แขนจั๊ม", "Short, cuffed"), ("แขนจั้ม", "Short, cuffed"),
          ("แขนจั๋ม", "Short, cuffed"), ("แขนสั้น", "Short"), ("สามส่วน", "3/4")]
NO_SLEEVE = {"Apron", "Bandana", "Trousers", "Cap", "Bag", "Other textile", "Vest", "Arm sleeves", "Scarf", "Cover cloth",
             "Overalls"}


def classify(name):
    n = name or ""
    g = next((v for k, v in GARMENT if k in n), "Other")
    s = next((v for k, v in SLEEVE if k in n), None)
    if s is None:
        s = "n/a" if g in NO_SLEEVE else "Short"          # sleeve not written on a T-shirt/polo/shirt = short
    return g, s


def _num(v):
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        return float(v)
    if isinstance(v, str):
        m = re.search(r"-?\d[\d,]*\.?\d*", v)
        if m:
            try:
                return float(m.group(0).replace(",", ""))
            except ValueError:
                return None
    return None


def _txt(v):
    return re.sub(r"\s+", " ", str(v)).strip() if v not in (None, "") else None


def parse_cost69f(path=COST69F):
    import openpyxl
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    jobs = []
    for ws in wb.worksheets:
        m = re.match(r"([A-Za-z]{3}) (\d{2})", ws.title)
        if not m:
            continue
        mon = list(calendar.month_abbr).index(m.group(1).title())
        year = 2500 + int(m.group(2)) - 543
        rows = [list(r) + [None] * 20 for r in ws.iter_rows(values_only=True)]
        for t, r in enumerate(rows):
            if r[1] != TITLE:
                continue
            blk = rows[t:t + 37]
            lab = {}
            for i, b in enumerate(blk):
                if b[0] not in (None, ""):
                    lab.setdefault(str(b[0]).strip(), (i, b))
            g = lambda k, col=1: (lab.get(k) or (None, [None] * 20))[1][col]
            price, order = _num(g("ราคาขาย")), _num(g("ORDER"))
            if not price or not order:
                continue
            pd_no = r[9]
            job = {"month": f"{year}-{mon:02d}", "month_label": ws.title, "pd": f"{str(r[8] or '').replace(' ', '')}{pd_no}" if pd_no else None,
                   "customer": _txt(g("ชื่อลูกค้า")), "sales": _txt(g("พนักงานขาย")), "job_name": _txt(g("ชื่องาน")),
                   "work_order": _txt(g("เลขที่ใบสั่งงาน")), "fabric_po": _txt(g("เลขที่ใบสั่งซื้อผ้า")),
                   "fabric_supplier": _txt(g("บริษัท")), "fabric_type": _txt(g("ชนิดผ้า")), "fabric_weight_g": _num(g("น้ำหนัก")),
                   "decorator": _txt(g("คนพิมพ์,รีด,ปัก")), "order_qty": order, "row": t + 1}
            hi = lab.get("รายละเอียด")
            job["pcs_cut"] = _num(hi[1][4]) if hi else None
            for k, col in LINES.items():
                job[col] = _num(g(k)) or 0.0
            # fabric lines: rows below the header with an inventory code in H, qty in F, price in G
            fabrics = []
            start = hi[0] + 1 if hi else 21
            for b in blk[start:start + 15]:
                code, qty, pr = _txt(b[7]), _num(b[5]), _num(b[6])
                if code and re.search(r"[A-Za-z].*[/-]", code) and qty:
                    fabrics.append({"code": code.replace(" ", ""), "qty": qty, "price": pr, "label": _txt(b[4]) or _txt(b[3]),
                                    "note": _txt(b[9])})
            job["fabrics"] = fabrics
            sizes = []
            group = "Adult"
            for b in blk[1:20]:
                if b[5] and "เด็ก" in str(b[5]):
                    group = "Kids"
                q = _num(b[8])
                if q and b[6]:
                    sizes.append({"group": group, "size": _txt(b[6]), "dims": _txt(b[7]), "qty": q})
                if b[5] and "ผ้ากันเปื้อน" in str(b[5]) and q:
                    sizes.append({"group": "Apron", "size": "Apron", "dims": None, "qty": q})
            job["sizes"] = sizes
            jobs.append(job)
    return jobs


def parse_po():
    import openpyxl
    wb = openpyxl.load_workbook(config.PO_FILE, read_only=True, data_only=True)
    out = []
    for ws in wb.worksheets:
        if not re.fullmatch(r"6\d", ws.title):
            continue
        for r in ws.iter_rows(min_row=2, values_only=True):
            r = list(r) + [None] * 14
            code, po = _txt(r[6]), r[4]
            if not code or po in (None, ""):
                continue
            d = r[3]
            date = None
            if isinstance(d, datetime.datetime):
                date = d.date().isoformat()
            elif _num(d):
                s = f"{int(_num(d)):06d}"
                try:
                    date = datetime.date(2500 + int(s[4:]) - 543, int(s[2:4]), int(s[:2])).isoformat()
                except ValueError:
                    date = None
            out.append({"year_tab": ws.title, "sales": _txt(r[0]), "job_name": _txt(r[1]), "supplier": _txt(r[2]), "date": date,
                        "po": _txt(po), "material": _txt(r[5]), "code": code.replace(" ", "").upper(), "color": _txt(r[7]),
                        "qty_ordered": _num(r[8]), "qty_received": _num(r[9]), "status": _txt(r[11]), "price": _num(r[12])})
    return out


def thai_strings():
    """All Thai strings history would store (for building the dictionary)."""
    s = set()
    for j in (parse_cost69f() if os.path.exists(COST69F) else []):      # shared repo: Cost69F.xlsx is not included
        for k in ("customer", "sales", "job_name", "fabric_supplier", "fabric_type", "decorator", "fabric_po", "work_order"):
            if english.has_thai(j.get(k)):
                s.add(english._norm(j[k]))
        for f in j["fabrics"]:
            for k in ("label", "note"):
                if english.has_thai(f.get(k)):
                    s.add(english._norm(f[k]))
        for z in j["sizes"]:
            for k in ("size", "dims"):
                if english.has_thai(z.get(k)):
                    s.add(english._norm(z[k]))
    for p in parse_po():
        for k in ("sales", "supplier", "material", "color", "status"):
            if english.has_thai(p.get(k)):
                s.add(english._norm(p[k]))
    return s


SCHEMA = """
CREATE TABLE jobs (job_id INTEGER PRIMARY KEY, source TEXT, month TEXT, month_label TEXT, pd TEXT, customer TEXT, sales TEXT,
  job_name TEXT, garment_type TEXT, sleeve TEXT, decoration TEXT, decorator TEXT, fabric_supplier TEXT, fabric_type TEXT,
  fabric_weight_g REAL, fabric_po TEXT, main_code TEXT, fabric_family TEXT, order_qty REAL, pcs_cut REAL, body_fabric_qty REAL,
  body_fabric_unit TEXT, body_fabric_price REAL, kg_per_piece REAL,
  cost_fabric REAL, cost_rib REAL, cost_print REAL, cost_embroidery REAL, cost_collar REAL, cost_buttons REAL, cost_zip REAL,
  cost_loops REAL, cost_reflective_tape REAL, cost_cord REAL, cost_other REAL, labour REAL, total_cost REAL, price REAL,
  margin REAL, margin_pct REAL, order_value REAL, order_cost REAL, order_margin REAL);
CREATE TABLE job_fabrics (job_id INTEGER, code TEXT, is_rib INTEGER, qty REAL, unit TEXT, price REAL, amount REAL, label TEXT, note TEXT);
CREATE TABLE job_sizes (job_id INTEGER, size_group TEXT, size TEXT, dims TEXT, qty REAL);
CREATE TABLE po_lines (year_tab TEXT, date TEXT, po TEXT, sales TEXT, job_name TEXT, supplier TEXT, material TEXT, code TEXT,
  color TEXT, qty_ordered REAL, qty_received REAL, status TEXT, price REAL);
CREATE TABLE cutting_orders (pd TEXT, cutting_order TEXT, date TEXT, code TEXT, order_name TEXT, garment_type_text TEXT,
  detail TEXT, unit TEXT, nt REAL, leftover REAL, stack_total REAL, pieces_cut REAL, cumulative REAL, mark REAL, reconciles INTEGER);
CREATE TABLE stacks (pd TEXT, cutting_order TEXT, code TEXT, stack INTEGER, weight REAL);
CREATE TABLE sizes (pd TEXT, cutting_order TEXT, code TEXT, size TEXT, count REAL);
CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT);
CREATE VIEW monthly AS SELECT month, COUNT(*) AS jobs, SUM(order_qty) AS pieces, SUM(order_value) AS revenue,
  SUM(order_cost) AS cost, SUM(order_margin) AS margin, ROUND(SUM(order_margin) / SUM(order_value), 4) AS margin_pct
  FROM jobs GROUP BY month ORDER BY month;
"""


def _rib(code):
    return bool(re.match(r"^R(PL|CS|TK|CM|IB|SO|TC)", code or ""))


def _scan_tables(db):
    """cutting_orders / stacks / sizes from the transcriptions (current Settings applied)."""
    from pdmodel import load_all, stacks as pstacks, cut_no, be_date, recon
    for pd in load_all():
        for pg in pd["pages"]:
            st = [(n, w) for n, w in pstacks(pg)]
            db.execute("INSERT INTO cutting_orders VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", (
                pd["pd"], cut_no(pg), be_date(pg["date"]).isoformat() if pg.get("date") else None, pg["code"], tr(pg.get("name")), tr(pg.get("type")),
                tr(pg.get("detail")), pg.get("unit", "kg"), pg["nt"], pg.get("left") or 0, sum(w or 0 for _, w in st),
                pg.get("pcs"), pg.get("cumulative"), pg.get("mark"), int(abs(recon(pg)) < 0.005)))
            for n, w in st:
                db.execute("INSERT INTO stacks VALUES (?,?,?,?,?)", (pd["pd"], cut_no(pg), pg["code"], n, w))
            for sz, cnt, _ in pg["sizes"]:
                db.execute("INSERT INTO sizes VALUES (?,?,?,?,?)", (pd["pd"], cut_no(pg), pg["code"], tr(sz) or "Not specified", cnt))


def refresh_scans(path=DB_PATH):
    """Without Cost69F.xlsx (e.g. the shared/anonymised repo): keep jobs / PO lines, refresh only the scanned PDs."""
    english.MISSING.clear()
    db = sqlite3.connect(path)
    try:
        for t in ("cutting_orders", "stacks", "sizes"):
            db.execute(f"DELETE FROM {t}")
        _scan_tables(db)
        db.execute("INSERT OR REPLACE INTO meta VALUES ('built', ?)", (datetime.datetime.now().isoformat(timespec="seconds"),))
        db.commit()
        jobs = db.execute("SELECT COUNT(*) FROM jobs").fetchone()[0]
    finally:
        db.close()
    return {"jobs": jobs, "untranslated": sorted(english.MISSING), "partial": True}


BUILD_LOCK = threading.Lock()          # one rebuild at a time inside this process


def build(path=DB_PATH):
    with BUILD_LOCK:
        return _build(path)


def _build(path):
    if not os.path.exists(COST69F):
        if os.path.exists(path):
            return refresh_scans(path)
        raise FileNotFoundError(f"{COST69F} is missing and there is no {path} to refresh.")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = f"{path}.{os.getpid()}.{threading.get_ident()}.tmp"     # unique per process/thread
    if os.path.exists(tmp):
        os.remove(tmp)
    db = sqlite3.connect(tmp)
    db.executescript(SCHEMA)
    english.MISSING.clear()
    jobs = parse_cost69f()
    for jid, j in enumerate(jobs, 1):
        g, s = classify(j["job_name"])
        deco = ("both" if j["cost_print"] and j["cost_embroidery"] else "print" if j["cost_print"] else
                "embroidery" if j["cost_embroidery"] else "none")
        body = [f for f in j["fabrics"] if not _rib(f["code"])]
        main = max(body, key=lambda f: f["qty"]) if body else (j["fabrics"][0] if j["fabrics"] else None)
        unit = "yd" if main and ("หลา" in (main.get("note") or "") + (main.get("label") or "")) else "kg"
        # all body (non-rib) fabric, every colour/panel and re-cuts, per ORDERED piece (costs are ÷ order qty)
        body_qty = sum(f["qty"] for f in body) if body else None
        pcs = j["order_qty"] or j["pcs_cut"]
        kgpp = body_qty / pcs if body_qty and pcs and unit == "kg" else None
        price, tc = j["price"], j["total_cost"] or sum(j[c] for c in COST_COLS)
        margin = price - tc
        fam = re.split(r"[/]", main["code"])[0] if main else None
        db.execute("INSERT INTO jobs VALUES (" + ",".join("?" * 43) + ")", (
            jid, "Cost69F.xlsx", j["month"], j["month_label"], j["pd"], tr(j["customer"]), tr(j["sales"]), tr(j["job_name"]),
            g, s, deco, tr(j["decorator"]), tr(j["fabric_supplier"]), tr(j["fabric_type"]), j["fabric_weight_g"],
            tr(j["fabric_po"]), main["code"] if main else None, fam, j["order_qty"], j["pcs_cut"], body_qty, unit,
            main["price"] if main else None, kgpp,
            *[j[c] for c in COST_COLS], tc, price, margin, margin / price if price else None,
            price * j["order_qty"], tc * j["order_qty"], margin * j["order_qty"]))
        for f in j["fabrics"]:
            db.execute("INSERT INTO job_fabrics VALUES (?,?,?,?,?,?,?,?,?)",
                       (jid, f["code"], int(_rib(f["code"])), f["qty"], unit if f is main else "kg", f["price"],
                        (f["qty"] or 0) * (f["price"] or 0), tr(f["label"]), tr(f["note"])))
        for z in j["sizes"]:
            db.execute("INSERT INTO job_sizes VALUES (?,?,?,?,?)", (jid, z["group"], tr(z["size"]), tr(z["dims"]), z["qty"]))
    for p in parse_po():
        db.execute("INSERT INTO po_lines VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)", (
            p["year_tab"], p["date"], p["po"], tr(p["sales"]), tr(p["job_name"], record=False), tr(p["supplier"]),
            tr(p["material"]), p["code"], tr(p["color"]), p["qty_ordered"], p["qty_received"], tr(p["status"]), p["price"]))
    _scan_tables(db)
    db.execute("INSERT INTO meta VALUES ('built', ?)", (datetime.datetime.now().isoformat(timespec="seconds"),))
    db.execute("INSERT INTO meta VALUES ('untranslated', ?)", (json.dumps(sorted(english.MISSING), ensure_ascii=False),))
    db.commit()
    db.close()
    for attempt in range(10):                                       # Windows: target may be open for a moment
        try:
            os.replace(tmp, path)
            break
        except PermissionError:
            import time
            time.sleep(0.5)
    else:
        raise PermissionError(f"could not replace {path} (open in another program?)")
    return {"jobs": len(jobs), "untranslated": sorted(english.MISSING)}


def connect_ro(path=DB_PATH):
    if not os.path.exists(path):
        build(path)
    return sqlite3.connect(f"file:{path}?mode=ro", uri=True)


def stale(path=DB_PATH):
    """True when a source changed after the database was built."""
    if not os.path.exists(path):
        return True
    t = os.path.getmtime(path)
    srcs = [COST69F, config.PO_FILE,] if os.path.exists(COST69F) else []
    srcs += [ os.path.join(config.SETTINGS, "english.json"), os.path.join(config.SETTINGS, "confirmations.json")]
    srcs += config.transcript_files()
    return any(os.path.exists(s) and os.path.getmtime(s) > t for s in srcs)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if "--strings" in sys.argv:
        out = sys.argv[sys.argv.index("--strings") + 1]
        s = sorted(thai_strings())
        json.dump(s, io.open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=0)
        print(len(s), "Thai strings →", out)
    else:
        r = build()
        print(f"history.db: {r['jobs']} jobs | untranslated strings: {len(r['untranslated'])}")
