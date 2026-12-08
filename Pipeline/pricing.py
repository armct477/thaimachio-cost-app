"""Price recommendation for a new job from the history database (Data/history.db).

Inputs: inventory code (body fabric), order quantity, garment type, sleeve, decoration (none/print/embroidery/both),
optional customer (repeat jobs weigh more), optional print/embroidery quote per piece, optional rib code.

Method
 1. Comparable jobs: every past job scored on garment type, sleeve, decoration, fabric code / family, customer,
    order size (log distance) and recency; the best 12 are the comparables.
 2. Cost, bottom-up per piece:
      fabric = (body fabric kg per piece of comparables using this code / family / garment) × current price per kg
               (latest PO.xlsx price for the code → Inventory Map stock value → last price paid in a past job)
      rib, collar, buttons, zip, loops, reflective tape, cord, other, labour = weighted median of the comparables
      print / embroidery = your quote if given, else the weighted median of comparable jobs with that decoration
 3. Price = cost ÷ (1 − margin %), margin % = weighted median of the comparables' achieved margin (repeat customer ×3);
    the range uses their 25th–75th percentile. Rounded up to 0.50 THB.
 4. backtest(): the same recommendation for every past job with that job left out, against what was actually charged."""
import sys, os, re, math, json, io, statistics
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import config, history

DECOS = ["none", "print", "embroidery", "both"]
ACCESSORIES = [("cost_rib", "Rib"), ("cost_collar", "Collar"), ("cost_buttons", "Buttons"), ("cost_zip", "Zip"),
               ("cost_loops", "Loops"), ("cost_reflective_tape", "Reflective tape"), ("cost_cord", "Cord"),
               ("cost_other", "Other")]
BACKTEST_FILE = os.path.join(config.DATA, "backtest.json")
_JOBS = None


def _rows(sql, args=()):
    db = history.connect_ro()
    db.row_factory = lambda c, r: {d[0]: v for d, v in zip(c.description, r)}
    try:
        return db.execute(sql, args).fetchall()
    finally:
        db.close()


_STAMP = None


def jobs():
    """Past jobs, cached until history.db changes (it is rebuilt by Finalize in another process)."""
    global _JOBS, _STAMP
    stamp = os.path.getmtime(history.DB_PATH) if os.path.exists(history.DB_PATH) else None
    if _JOBS is None or stamp != _STAMP:
        _JOBS = [j for j in _rows("SELECT * FROM jobs") if (j["price"] or 0) > 0 and (j["total_cost"] or 0) > 0]
        _STAMP = stamp
    return _JOBS


def reset():
    global _JOBS
    _JOBS = None


def norm_code(c):
    return re.sub(r"\s+", "", str(c or "")).upper()


def family(code):
    return norm_code(code).split("/")[0] if code else None


def wmedian(pairs):
    """Weighted median of (value, weight)."""
    pairs = sorted((v, w) for v, w in pairs if v is not None and w > 0)
    if not pairs:
        return None
    half, acc = sum(w for _, w in pairs) / 2, 0
    for v, w in pairs:
        acc += w
        if acc >= half:
            return v
    return pairs[-1][0]


def wpct(pairs, q):
    pairs = sorted((v, w) for v, w in pairs if v is not None and w > 0)
    if not pairs:
        return None
    tot, acc = sum(w for _, w in pairs), 0
    for v, w in pairs:
        acc += w
        if acc >= q * tot:
            return v
    return pairs[-1][0]


def options():
    J = jobs()
    if not J:
        return {"error": "No past jobs in Data/history.db yet — run Finalize (or history.py) to build it."}
    count = lambda key: sorted({j[key] for j in J if j[key]}, key=lambda v: -sum(1 for j in J if j[key] == v))
    codes = sorted({r["code"] for r in _rows("SELECT DISTINCT code FROM po_lines WHERE price > 0")} |
                   {j["main_code"] for j in J if j["main_code"]})
    return {"garments": count("garment_type"), "sleeves": ["Short", "Long", "Short, cuffed", "Sleeveless", "3/4", "n/a"],
            "decorations": DECOS, "customers": sorted({j["customer"] for j in J if j["customer"]}), "codes": codes,
            "jobs": len(J), "months": f"{min(j['month'] for j in J)} to {max(j['month'] for j in J)}"}


def fabric_price(code):
    """(price per unit, source text) — latest PO price, else Inventory Map stock value, else last price in a past job."""
    c = norm_code(code)
    po = _rows("SELECT price, date, po, supplier FROM po_lines WHERE code = ? AND price > 0 ORDER BY date DESC, po DESC LIMIT 1", (c,))
    if po:
        p = po[0]
        return p["price"], f"latest PO price: PO {p['po']} ({p['date'] or 'date n/a'}, {p['supplier'] or 'supplier n/a'})"
    try:
        from pdmodel import map_prices
        mp = map_prices()
        hit = next((v for k, v in mp.items() if norm_code(k) == c and v), None)
        if hit:
            return float(hit), "Inventory Map stock value (no PO for this code)"
    except Exception:
        pass
    past = [j for j in jobs() if norm_code(j["main_code"]) == c and j["body_fabric_price"]]
    if past:
        last = max(past, key=lambda j: j["month"])
        return last["body_fabric_price"], f"last price paid in a past job ({last['month_label']}, {last['pd'] or 'no PD'})"
    return None, "no price found for this code"


def similarity(j, q, months=None):
    s = 0.0
    s += 3.0 if j["garment_type"] == q["garment"] else 0
    s += 1.5 if j["sleeve"] == q["sleeve"] else 0
    jd, qd = j["decoration"], q["decoration"]
    s += 1.5 if jd == qd else (0.6 if "none" not in (jd, qd) else 0)
    if q.get("code"):
        s += 2.0 if norm_code(j["main_code"]) == norm_code(q["code"]) else (1.0 if j["fabric_family"] == family(q["code"]) else 0)
    if q.get("customer"):
        s += 2.5 if (j["customer"] or "").lower() == q["customer"].lower() else 0
    if j["order_qty"] and q.get("qty"):
        s -= 0.8 * abs(math.log(j["order_qty"] / q["qty"]))
    if months is None:
        months = sorted({x["month"] for x in jobs()})
    s += 0.5 * (months.index(j["month"]) / max(1, len(months) - 1)) if j["month"] in months else 0
    return s


def recommend(code=None, qty=1000, garment=None, sleeve="Short", decoration="none", customer=None, deco_quote=None,
              print_quote=None, emb_quote=None, exclude_job=None, fabric_price_override=None, k=12, prior_jobs=None):
    qty = float(qty or 1000)
    q = {"code": code, "qty": qty, "garment": garment, "sleeve": sleeve, "decoration": decoration or "none",
         "customer": (customer or "").strip() or None}
    pool = [j for j in (jobs() if prior_jobs is None else prior_jobs) if j["job_id"] != exclude_job]
    if not pool:
        return {"error": "No history yet — Data/history.db has no jobs."}
    months = sorted({x["month"] for x in pool})
    scored = sorted(((similarity(j, q, months), j) for j in pool), key=lambda x: -x[0])
    comps = scored[:k]
    w = lambda s: max(0.05, math.exp((s - comps[0][0]) / 2))          # best match weight 1, decays with score gap
    same_g = [(s, j) for s, j in scored if j["garment_type"] == garment] or scored
    notes, warn = [], []

    # fabric: kg per piece × current price
    def kgpp(pred):
        xs = [(j["kg_per_piece"], w(s)) for s, j in same_g[:40] if j["kg_per_piece"] and pred(j)]
        return (wmedian(xs), len(xs)) if xs else (None, 0)
    c = norm_code(code)
    kg, n, basis = None, 0, ""
    for pred, label in ((lambda j: norm_code(j["main_code"]) == c, "this fabric code"),
                        (lambda j: j["fabric_family"] == family(code), f"fabric family {family(code)}"),
                        (lambda j: True, "this garment type")):
        if code or label == "this garment type":
            kg, n = kgpp(pred)
            if kg and n >= 2:
                basis = f"{kg:.4f} kg/pc (median of {n} past {garment or ''} jobs using {label})"
                break
    if fabric_price_override is not None:
        price_kg, psrc = fabric_price_override, "price given"
    elif prior_jobs is not None:
        # No current inventory, future purchase orders or held-out job prices.
        prior = [j for j in pool if code and norm_code(j["main_code"]) == c
                 and (j["body_fabric_price"] or 0) > 0 and j["body_fabric_unit"] != "yd"]
        latest = max((j["month"] for j in prior), default=None)
        price_kg = statistics.median([j["body_fabric_price"] for j in prior if j["month"] == latest]) if prior else None
        psrc = "last earlier month with this fabric"
    elif code:
        price_kg, psrc = fabric_price(code)
    else:
        price_kg, psrc = None, "no fabric code given"
    lines = []
    yard = bool(code) and any(norm_code(j["main_code"]) == c and j["body_fabric_unit"] == "yd" for j in pool)
    if yard:                                   # priced per yard: kg per piece × price per yard would be meaningless
        warn.append(f"{code} is bought by the yard — fabric cost uses comparable jobs instead of kg × price.")
    if kg and price_kg and not yard:
        fab = kg * price_kg
        lines.append({"item": "Fabric", "per_pc": fab, "basis": f"{basis} × {price_kg:,.2f} THB/kg ({psrc})"})
    else:
        fab = wmedian([(j["cost_fabric"], w(s)) for s, j in comps])
        lines.append({"item": "Fabric", "per_pc": fab or 0, "basis": "median fabric cost of the comparable jobs" +
                      (" (no price found for the code)" if code and not price_kg and not yard else "")})
        if code and not price_kg and not yard:
            warn.append(f"No price found for {code} in PO.xlsx, the Inventory Map or past jobs — fabric cost uses similar jobs.")

    def med(col, subset=None):
        src = subset if subset is not None else comps
        return wmedian([(j[col] or 0, w(s)) for s, j in src]) or 0

    for col, label in ACCESSORIES:
        v = med(col)
        if v:
            lines.append({"item": label, "per_pc": v, "basis": "typical for comparable jobs (weighted median)"})
    # decoration
    deco = q["decoration"]
    pq, eq = print_quote, emb_quote
    if deco_quote not in (None, "") and pq in (None, "") and eq in (None, ""):
        if deco == "embroidery":
            eq = deco_quote
        else:
            pq = deco_quote
    for kind, col, quote in (("print", "cost_print", pq), ("embroidery", "cost_embroidery", eq)):
        if deco in (kind, "both"):
            if quote not in (None, ""):
                lines.append({"item": kind.title(), "per_pc": float(quote), "basis": "your supplier quote"})
            else:
                sub = [(s, j) for s, j in scored[:60] if (j[col] or 0) > 0]
                sub_g = [(s, j) for s, j in sub if j["garment_type"] == garment] or sub
                v = wmedian([(j[col], w(s)) for s, j in sub_g[:15]]) or 0
                lines.append({"item": kind.title(), "per_pc": v, "basis": f"typical {kind} cost of {min(15, len(sub_g))} similar "
                              "decorated jobs — replace with the supplier's quote when you have it"})
    lab_src = [(s, j) for s, j in same_g[:20] if j["sleeve"] == sleeve] or same_g[:20]
    labour = wmedian([(j["labour"], w(s)) for s, j in lab_src]) or 0
    lines.append({"item": "Labour", "per_pc": labour, "basis": f"median labour of {len(lab_src)} similar {garment or ''} jobs"})
    cost = sum(l["per_pc"] for l in lines)

    # margin
    def mw(s, j):
        return w(s) * (3 if q["customer"] and (j["customer"] or "").lower() == q["customer"].lower() else 1)
    mp = [(j["margin_pct"], mw(s, j)) for s, j in comps if j["margin_pct"] is not None and -0.5 < j["margin_pct"] < 0.9]
    m, lo, hi = wmedian(mp), wpct(mp, 0.25), wpct(mp, 0.75)
    m = 0.2 if m is None else m
    up = lambda x: math.ceil(x * 2) / 2
    price = up(cost / (1 - m)) if m < 0.95 else None
    rng = [up(cost / (1 - lo)) if lo is not None else None, up(cost / (1 - hi)) if hi is not None else None]
    cust_jobs = []
    if q["customer"]:
        cust_jobs = sorted([j for j in pool if (j["customer"] or "").lower() == q["customer"].lower()], key=lambda j: j["month"])
        if not cust_jobs:
            notes.append(f"No past jobs found for customer '{q['customer']}' — treated as a new customer.")
    comp_price = wmedian([(j["price"], w(s)) for s, j in comps])
    strong = sum(1 for s, j in comps if j["garment_type"] == garment and s >= comps[0][0] - 2)
    conf = "high" if strong >= 8 else "medium" if strong >= 4 else "low"
    if garment and not any(j["garment_type"] == garment for j in pool):
        warn.append(f"No past jobs of type '{garment}' — comparables are other garment types; treat as a rough guide.")
    fmt = lambda j, s: {"month": j["month_label"], "pd": j["pd"], "customer": j["customer"], "job": j["job_name"],
                        "garment": j["garment_type"], "sleeve": j["sleeve"], "decoration": j["decoration"],
                        "code": j["main_code"], "qty": j["order_qty"], "cost": j["total_cost"], "price": j["price"],
                        "margin_pct": j["margin_pct"], "similarity": round(s, 2)}
    return {"inputs": q, "lines": lines, "cost": cost, "margin_pct": m, "margin_range": [lo, hi], "price": price,
            "price_range": rng, "comparable_price": comp_price, "confidence": conf, "comparables": [fmt(j, s) for s, j in comps[:8]],
            "customer_history": [fmt(j, similarity(j, q, months)) for j in cust_jobs[-8:]], "notes": notes, "warnings": warn,
            "fabric_price": price_kg, "fabric_price_source": psrc}


def backtest(force=False):
    """Leave-one-out over all past jobs. Cached in Data/backtest.json until the database changes."""
    built = _rows("SELECT value FROM meta WHERE key='built'")[0]["value"]
    if not force and os.path.exists(BACKTEST_FILE):
        b = json.load(io.open(BACKTEST_FILE, encoding="utf-8"))
        if b.get("built") == built and b.get("version") == 2:
            return b
    cost_err, price_err, rows = [], [], []
    for j in jobs():
        if not j["garment_type"] or not j["order_qty"]:
            continue
        r = recommend(code=j["main_code"], qty=j["order_qty"], garment=j["garment_type"], sleeve=j["sleeve"],
                      decoration=j["decoration"], customer=j["customer"], exclude_job=j["job_id"],
                      fabric_price_override=j["body_fabric_price"])
        if not r.get("price"):
            continue
        ce = (r["cost"] - j["total_cost"]) / j["total_cost"]
        pe = (r["price"] - j["price"]) / j["price"]
        cost_err.append(abs(ce)); price_err.append(abs(pe))
        rows.append({"job_id": j["job_id"], "pd": j["pd"], "garment": j["garment_type"], "actual_price": j["price"],
                     "predicted_price": r["price"], "actual_cost": j["total_cost"], "predicted_cost": round(r["cost"], 2)})
    share = lambda errs, t: round(sum(1 for e in errs if e <= t) / len(errs), 3) if errs else None
    b = {"version": 2, "built": built, "jobs": len(price_err),
         "cost_median_abs_err": round(statistics.median(cost_err), 4) if cost_err else None,
         "price_median_abs_err": round(statistics.median(price_err), 4) if price_err else None,
         "price_within_10pct": share(price_err, 0.10), "price_within_20pct": share(price_err, 0.20),
         "cost_within_10pct": share(cost_err, 0.10), "rows": rows}
    with io.open(BACKTEST_FILE, "w", encoding="utf-8") as fh:
        json.dump(b, fh, ensure_ascii=False, indent=0)
    return b


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if "--backtest" in sys.argv:
        b = backtest(force=True)
        print({k: v for k, v in b.items() if k != "rows"})
    else:
        r = recommend(code="TK45/O7-JST-36", qty=20000, garment="Round-neck T-shirt", sleeve="Long", decoration="print",
                      customer="Customer 012")
        print(json.dumps({k: v for k, v in r.items() if k not in ("comparables", "customer_history")}, ensure_ascii=False, indent=1))
