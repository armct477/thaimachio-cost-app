"""In-app reading agent: turns one scanned PD package (PDF) into Pipeline/pdin/pd_<scan>.py with the Claude API.

Claude sees every page, zooms into regions with `view_region`, checks each cutting order with `check_sheet`
(stacks − leftover = NT, pcs = plies × mark), confirms inventory codes / POs against the reference files with
`lookup_code` / `lookup_po`, and finishes with `submit_transcription`, which validates the result and writes the file
(or returns the problems so Claude can fix them). Past corrections from the labels database are shown as examples.

Usage:  python -I reader.py                      read every Inbox scan that has no transcription yet
        python -I reader.py SCAN.pdf --out DIR   read one scan into DIR (used by the evaluation)"""
import sys, os, io, re, json, base64, datetime, difflib, pprint, glob, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import config

MODEL = "claude-opus-5-5"
EFFORT = "high"                     # reading handwriting is the accuracy-critical step
MAX_TURNS = 90
OVERVIEW_PX = 1400                  # long edge of the page overviews
MAX_PX = 1568                       # long edge of zoomed crops
PRICE = {"in": 4.0, "out": 20.0, "cache_read": 0.20, "cache_write": 5.0}       # USD / 1M tokens, Opus 5.5

TOOLS = [
    {"name": "view_region", "eager_input_streaming": True,
     "description": "Zoom into part of a page at high resolution. Coordinates are fractions of the page width/height "
                    "(0 = left/top, 1 = right/bottom). Use narrow regions (e.g. one column of the stack table, 8-10 rows) "
                    "to read handwritten digits; the crop is rendered at up to 400 dpi.",
     "input_schema": {"type": "object", "properties": {
         "page": {"type": "integer", "description": "1-based PDF page number"},
         "x0": {"type": "number"}, "y0": {"type": "number"}, "x1": {"type": "number"}, "y1": {"type": "number"},
         "purpose": {"type": "string", "description": "What you are reading, e.g. 'stacks 1-10 weights, page 2'"}},
         "required": ["page", "x0", "y0", "x1", "y1"], "additionalProperties": False}},
    {"name": "check_sheet", "eager_input_streaming": True,
     "description": "Check one cutting order: sum of stack weights − leftover vs NT, and pieces = total plies × mark. "
                    "Use it on every sheet before submitting and to choose between ambiguous digit readings.",
     "input_schema": {"type": "object", "properties": {
         "stacks": {"type": "array", "items": {"type": ["number", "null"]}, "description": "Stack weights 1..n in order (null = dash/blank)"},
         "extra": {"type": "object", "description": "5th-column stacks, e.g. {\"31\": 24.31}"},
         "leftover": {"type": "number"}, "nt": {"type": "number"}, "pcs": {"type": "number"}, "mark": {"type": "number"},
         "plies": {"type": "array", "items": {"type": ["number", "null"]}, "description": "Plies per stack, if read"}},
         "required": ["stacks", "nt"], "additionalProperties": False}},
    {"name": "lookup_code", "eager_input_streaming": True,
     "description": "Is this inventory code in the Inventory Map / PO.xlsx? Returns the match (description, latest PO, supplier) "
                    "or the closest known codes — use it to confirm or correct a handwritten code.",
     "input_schema": {"type": "object", "properties": {"code": {"type": "string"}}, "required": ["code"], "additionalProperties": False}},
    {"name": "lookup_po", "eager_input_streaming": True,
     "description": "Rows of PO.xlsx for a fabric PO number (code, supplier, date, qty, price, job name) — to confirm a PO read "
                    "from the job detail form or a packing list.",
     "input_schema": {"type": "object", "properties": {"po": {"type": "string"}}, "required": ["po"], "additionalProperties": False}},
    {"name": "submit_transcription", "eager_input_streaming": True,
     "description": "Submit the finished transcription (the PD dict described in the conventions, as JSON). It is validated; "
                    "if there are problems you get them back and should fix and resubmit. Also include an 'english' object "
                    "mapping every Thai string you wrote to its English translation.",
     "input_schema": {"type": "object", "properties": {"transcription": {"type": "object"}, "english": {"type": "object"}},
                      "required": ["transcription"], "additionalProperties": False}},
]

SYSTEM_TMPL = """You transcribe scanned production paperwork for Thai Machio Co., Ltd. (a Thai garment factory) into
structured data for its costing workbook. Accuracy matters more than speed: every number feeds a cost sheet.

{conventions}

## Name lists (pick the closest real name when handwriting is unclear)
{names}

## How to work with the tools
1. Look at the page overviews you are given; decide which pages are the job detail form / job order, which are cutting
   orders, and which are packing lists.
2. Zoom with view_region to read: the header of each cutting order (PD mark, date, book/no., code, mark, pcs, cumulative,
   NT, leftover), the stack table in narrow strips, the size table, and the top-of-sheet notes. Re-zoom tighter on any
   digit you are unsure of.
3. Run check_sheet on every cutting order. If it does not reconcile, re-read the suspicious stacks; pick the reading that
   reconciles only when the handwriting supports it, otherwise keep the most likely reading and lower its confidence.
4. Confirm inventory codes with lookup_code and fabric POs with lookup_po.
5. Call submit_transcription with the full PD dict (JSON; dates as [day, month, Thai year], sizes as [size, count, note],
   stack_conf as {{"stack": [confidence, "note"]}}) and include page_index. Put anything you are unsure of in issues.
   Keep Thai text as written on the form, and add an "english" object translating each Thai string you wrote.
Do not guess silently: a clear note about an uncertain digit is worth more than a confident wrong number."""


def add_usage(usage, resp):
    """Add a response's token usage (including fallback attempts listed in usage.iterations) to the running totals."""
    u = resp.usage
    its = getattr(u, "iterations", None) or [u]
    for x in its:
        g = (lambda k: (x.get(k) if isinstance(x, dict) else getattr(x, k, 0)) or 0)
        usage["in"] += g("input_tokens")
        usage["out"] += g("output_tokens")
        usage["cache_read"] += g("cache_read_input_tokens")
        usage["cache_write"] += g("cache_creation_input_tokens")


DEMO_RULES = """

## PRIVACY MODE (shared demo copy) — overrides the rules above
This copy of the app is shared outside the company. Do NOT write any real person or company name anywhere.
- job.customer → "Demo Customer"; job.sales → "Demo Sales"; print/embroidery supplier and top_notes.supplier_name →
  "Demo Supplier" (a second one "Demo Supplier 2"); fabric mills / companies → "Demo Mill".
- name / job_name / notes / issues / detail / type: describe the garment only; write [customer], [sales], [supplier] or
  [mill] where a name would go; never quote handwritten names, brands or logos.
- Write ALL text in English — no Thai characters at all (the submission is rejected if any remain). Leave 'english' empty.
Numbers, codes, PO numbers, dates and sizes are written exactly as usual."""
PLACEHOLDER = {"customer": "Demo Customer", "sales": "Demo Sales", "print_supplier": "Demo Supplier",
               "emb_supplier": "Demo Supplier", "job_name": None}


def privacy_problems(pd):
    """Demo mode: Thai text anywhere = possible name leak → send back to Claude."""
    import english
    bad = []
    def walk(o, path):
        if isinstance(o, str) and english.has_thai(o):
            bad.append(path)
        elif isinstance(o, dict):
            for k, v in o.items():
                if isinstance(k, str) and english.has_thai(k) and k not in english_keys_allowed:
                    bad.append(f"{path}.{k}")
                walk(v, f"{path}.{k}")
        elif isinstance(o, (list, tuple)):
            for i, v in enumerate(o):
                walk(v, f"{path}[{i}]")
    walk(pd, "PD")
    return [f"Privacy mode: Thai text is not allowed (found at {', '.join(bad[:6])}{' …' if len(bad) > 6 else ''}). "
            "Rewrite in English with placeholders."] if bad else []


english_keys_allowed = {"ต้นทุนปก", "ต้นทุนกระดุม", "ต้นทุนซิป", "ต้นทุนห่วง", "ต้นทุนเทปสะท้อนแสง", "ต้นทุนเชือก", "ต้นทุนอื่นๆ"}


def apply_placeholders(pd):
    job = pd.get("job") or {}
    for k, v in PLACEHOLDER.items():
        if v and job.get(k):
            job[k] = v
    if (pd.get("top_notes") or {}).get("supplier_name"):
        pd["top_notes"]["supplier_name"] = "Demo Supplier"
    return pd


def _client():
    import anthropic
    import chat
    k = chat._api_key()
    return anthropic.Anthropic(api_key=k) if k else anthropic.Anthropic()


# ---------------------------------------------------------------- page images
def _png_b64(pix_bytes):
    return base64.standard_b64encode(pix_bytes).decode("ascii")


def page_overview(doc, i):
    import pymupdf
    pg = doc[i]
    zoom = OVERVIEW_PX / max(pg.rect.width, pg.rect.height)
    pix = pg.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom))
    return _png_b64(pix.tobytes("jpeg", jpg_quality=82))


def crop(doc, page, x0, y0, x1, y1):
    import pymupdf
    pg = doc[page - 1]
    x0, x1 = sorted((max(0.0, min(1.0, x0)), max(0.0, min(1.0, x1))))
    y0, y1 = sorted((max(0.0, min(1.0, y0)), max(0.0, min(1.0, y1))))
    if x1 - x0 < 0.01 or y1 - y0 < 0.005:
        raise ValueError("Region too small — give fractions between 0 and 1 with x1 > x0 and y1 > y0.")
    W, H = pg.rect.width, pg.rect.height
    clip = pymupdf.Rect(x0 * W, y0 * H, x1 * W, y1 * H)
    zoom = min(400 / 72, MAX_PX / max(clip.width, clip.height))
    pix = pg.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), clip=clip)
    return _png_b64(pix.tobytes("jpeg", jpg_quality=88)), pix.width, pix.height


# ---------------------------------------------------------------- reference lookups
_REF = {}


def _ref():
    if not _REF:
        import openpyxl, lookups
        _REF["map"] = lookups._map()
        po = {}
        wb = openpyxl.load_workbook(config.PO_FILE, read_only=True, data_only=True)
        for ws in wb.worksheets:
            if not re.fullmatch(r"6\d", ws.title):
                continue
            for r in ws.iter_rows(min_row=2, values_only=True):
                r = list(r) + [None] * 14
                if r[6] and r[4] not in (None, ""):
                    po.setdefault(str(r[4]).strip(), []).append(
                        {"tab": ws.title, "code": str(r[6]).replace(" ", "").upper(), "supplier": r[2], "job": r[1], "sales": r[0],
                         "date": str(r[3]), "qty_ordered": r[8], "price": r[12]})
        _REF["po"] = po
        _REF["po_codes"] = {row["code"] for rows in po.values() for row in rows}
    return _REF


def lookup_code(code):
    import lookups
    from english import tr
    c = re.sub(r"\s+", "", code or "").upper()
    ref = _ref()
    in_map, in_po = c in ref["map"], c in ref["po_codes"]
    out = {"code": c, "in_inventory_map": in_map, "in_po_xlsx": in_po}
    if in_map:
        out["description"] = lookups.description(c)
    if in_po:
        rows = sorted((row | {"po": po} for po, rows in ref["po"].items() for row in rows if row["code"] == c),
                      key=lambda r: (r["tab"], r["po"]), reverse=True)[:3]
        out["recent_pos"] = [{"po": r["po"], "tab": r["tab"], "supplier": tr(r["supplier"]), "job": tr(r["job"]),
                              "price": r["price"]} for r in rows]
    if not (in_map or in_po):
        known = sorted(set(ref["map"].keys()) | ref["po_codes"])
        out["closest_known_codes"] = difflib.get_close_matches(c, known, n=6, cutoff=0.6)
    return out


def lookup_po(po):
    from english import tr
    m = re.search(r"\d{4,6}", str(po or ""))
    rows = _ref()["po"].get(m.group(0) if m else str(po).strip(), [])
    return {"po": m.group(0) if m else po, "found": bool(rows),
            "rows": [{**r, "supplier": tr(r["supplier"]), "job": tr(r["job"]), "sales": tr(r["sales"])} for r in rows[:12]]}


def check_sheet(stacks, nt, leftover=0, extra=None, pcs=None, mark=None, plies=None):
    ws = [float(w) for w in (stacks or []) if w is not None] + [float(v) for v in (extra or {}).values() if v is not None]
    total = round(sum(ws), 2)
    diff = round(total - float(leftover or 0) - float(nt), 2)
    out = {"stack_total": total, "stack_total_minus_leftover": round(total - float(leftover or 0), 2), "nt": nt,
           "difference": diff, "reconciles": abs(diff) < 0.005, "stacks_counted": len(ws)}
    if not out["reconciles"]:
        out["hint"] = (f"Stacks − leftover is {diff:+.2f} vs NT. A single misread stack would be off by {abs(diff):.2f}; "
                       "re-read stacks where a digit could be another (e.g. 1/7, 2/7, 3/8, 4/9, 5/6, 0/6).")
    if pcs and mark:
        p = [x for x in (plies or []) if x]
        if p:
            out["plies_total"] = sum(p)
            out["pcs_equals_plies_x_mark"] = abs(sum(p) * float(mark) - float(pcs)) < 0.5
        out["pcs_multiple_of_mark"] = abs(float(pcs) / float(mark) - round(float(pcs) / float(mark))) < 1e-9
    return out


# ---------------------------------------------------------------- validation + writing
REQ_PAGE = ["p", "date", "book", "no", "code", "mark", "nt", "pcs", "w"]


def _intkeys(d):
    return {int(k) if str(k).isdigit() else k: v for k, v in (d or {}).items()}


def normalise(pd):
    for pg in pd.get("pages") or []:
        if isinstance(pg.get("w"), dict):
            pg["w"] = _intkeys(pg["w"])
        pg["extra"] = _intkeys(pg.get("extra"))
        pg["stack_conf"] = {k: tuple(v) if isinstance(v, list) else v for k, v in _intkeys(pg.get("stack_conf")).items()}
        if isinstance(pg.get("date"), list):
            pg["date"] = tuple(pg["date"])
        pg["sizes"] = [tuple(s) if isinstance(s, list) else s for s in (pg.get("sizes") or [])] or [(None, None, "No size written on sheet")]
        for k in ("book", "no"):
            if pg.get(k) is not None:
                pg[k] = str(pg[k])
        pg.setdefault("left", 0)
    job = pd.get("job") or {}
    if job.get("sizes_ordered"):
        job["sizes_ordered"] = [tuple(s) if isinstance(s, list) else s for s in job["sizes_ordered"]]
    return pd


def validate(pd, existing_pds=()):
    errs, warns = [], []
    if not re.fullmatch(r"PD\d{2}-\d{1,2}/\d{1,3}", str(pd.get("pd") or "")):
        errs.append(f"'pd' must look like PD69-8/4 (got {pd.get('pd')!r}).")
    if pd.get("pd") in existing_pds:
        errs.append(f"{pd.get('pd')} already has a transcription — this scan may be more sheets of the same PD. Put that in "
                    "issues and submit anyway with 'pd' unchanged; the app will hold it for the user instead of overwriting.")
    pages = pd.get("pages") or []
    if not pages:
        errs.append("No cutting orders in 'pages'.")
    for i, pg in enumerate(pages, 1):
        miss = [k for k in REQ_PAGE if pg.get(k) in (None, "", [])]
        if miss and not (pg.get("section") or "").lower().startswith("repair"):
            errs.append(f"pages[{i}] (PDF page {pg.get('p')}): missing {', '.join(miss)}.")
        d = pg.get("date")
        if d and not (isinstance(d, (list, tuple)) and len(d) == 3 and int(d[2]) > 2500):
            errs.append(f"pages[{i}]: date must be [day, month, Thai year], e.g. [5, 8, 2569].")
        try:
            w = pg.get("w") or []
            vals = list(w.values()) if isinstance(w, dict) else w
            c = check_sheet(vals, pg.get("nt") or 0, pg.get("left") or 0, pg.get("extra"))
            if not c["reconciles"]:
                warns.append(f"pages[{i}] {pg.get('book')}/{pg.get('no')}: stacks − leftover − NT = {c['difference']:+.2f} "
                             "(fine if the paper itself is off — say so in notes and lower stack_conf on the suspect stack).")
        except (TypeError, ValueError) as e:
            errs.append(f"pages[{i}]: stack weights / NT must be numbers ({e}).")
        if pg.get("pcs") and pg.get("mark") and float(pg["pcs"]) % float(pg["mark"]):
            warns.append(f"pages[{i}]: pcs {pg['pcs']} is not a multiple of mark {pg['mark']}.")
    if not pd.get("page_index"):
        errs.append("Add 'page_index' (job_form, top_notes, packing, extra_rows) so the review page can show close-ups.")
    return errs, warns


def existing_pds():
    from pdmodel import load_all
    try:
        return {p["pd"] for p in load_all()}
    except Exception:
        return set()


def write_py(pd, path, meta):
    body = pprint.pformat(pd, width=120, sort_dicts=False)
    txt = (f'"""Transcribed by the in-app reading agent ({meta}). Schema: pdin/CONVENTIONS.md."""\n'
           f"PD = {body}\n")
    compile(txt, path, "exec")
    with io.open(path, "w", encoding="utf-8") as fh:
        fh.write(txt)


def merge_english(pairs):
    import english
    if not pairs:
        return 0
    d = config.load_settings("english", {"exact": {}, "glossary": {}})
    ex = d.setdefault("exact", {})
    keys = {english._norm(k) for k in ex}
    n = 0
    for th, en in pairs.items():
        if english.has_thai(th) and isinstance(en, str) and en.strip() and not english.has_thai(en) and english._norm(th) not in keys:
            ex[th] = en.strip()
            n += 1
    if n:
        d["exact"] = dict(sorted(ex.items()))
        config.save_settings("english", d)
        english.reload()
    return n


# ---------------------------------------------------------------- the agent loop
def _examples():
    """Few-shot: crops of handwriting the user corrected before (wrong first readings first)."""
    try:
        import labels
        ex = [e for e in labels.examples(n=80) if not e["correct"]][:5] + [e for e in labels.examples(n=80) if e["correct"]][:3]
    except Exception:
        return []
    blocks = []
    for e in ex:
        p = os.path.normpath(e["image"])
        if os.path.exists(p):
            with open(p, "rb") as fh:
                blocks.append({"type": "image", "source": {"type": "base64", "media_type": "image/png",
                                                           "data": base64.standard_b64encode(fh.read()).decode("ascii")}})
            blocks.append({"type": "text", "text": f"↑ correct value: {e['true']}" +
                           (f" (an earlier reading said {e['read']} — avoid this mix-up)" if not e["correct"] else "")})
    return blocks


class ReadSession:
    """Tool execution for reading one scan — shared by the API loop (read_scan) and the Claude Code route (mcp_tools.py)."""

    def __init__(self, pdf_path, out_dir=None, emit=print, model_note=MODEL):
        import pymupdf
        self.pdf_path, self.out_dir, self.emit, self.model_note = pdf_path, out_dir or config.NEW_TRANSCRIPTS, emit, model_note
        self.stem = os.path.splitext(os.path.basename(pdf_path))[0]
        self.doc = pymupdf.open(pdf_path)
        self.have = existing_pds()
        self.saved, self.submits, self.warnings = None, 0, []

    def call(self, name, inp):
        """Run one tool. Returns (content blocks in Messages-API format, is_error)."""
        emit = self.emit
        try:
            if not isinstance(inp, dict):
                raise ValueError("tool input was not valid JSON — send it again")
            if name == "view_region":
                img, w, h = crop(self.doc, int(inp["page"]), float(inp["x0"]), float(inp["y0"]), float(inp["x1"]), float(inp["y1"]))
                emit(f"  zoom p.{inp['page']} {inp.get('purpose') or ''}".rstrip())
                return [{"type": "image", "source": {"type": "base64", "media_type": "image/jpeg", "data": img}},
                        {"type": "text", "text": f"page {inp['page']} region x {inp['x0']:.2f}–{inp['x1']:.2f}, "
                                                 f"y {inp['y0']:.2f}–{inp['y1']:.2f} ({w}×{h}px)"}], False
            if name == "view_page":
                p = int(inp["page"])
                if not 1 <= p <= self.doc.page_count:
                    raise ValueError(f"page must be 1–{self.doc.page_count}")
                emit(f"  page {p} overview")
                return [{"type": "image", "source": {"type": "base64", "media_type": "image/jpeg", "data": page_overview(self.doc, p - 1)}},
                        {"type": "text", "text": f"Page {p} of {self.doc.page_count} (overview)"}], False
            if name == "handwriting_examples":
                ex = _examples()
                return (ex or [{"type": "text", "text": "No corrected examples yet."}]), False
            if name == "check_sheet":
                r = check_sheet(inp.get("stacks"), inp["nt"], inp.get("leftover", 0), inp.get("extra"), inp.get("pcs"),
                                inp.get("mark"), inp.get("plies"))
                emit(f"  check: stacks − leftover − NT = {r['difference']:+.2f}" + (" ✓" if r["reconciles"] else ""))
                return [{"type": "text", "text": json.dumps(r)}], False
            if name == "lookup_code":
                r = lookup_code(inp["code"])
                emit(f"  code {r['code']}: " + ("known" if r["in_inventory_map"] or r["in_po_xlsx"] else "not found"))
                return [{"type": "text", "text": json.dumps(r, ensure_ascii=False, default=str)}], False
            if name == "lookup_po":
                r = lookup_po(inp["po"])
                emit(f"  PO {r['po']}: {'found' if r['found'] else 'not found'}")
                return [{"type": "text", "text": json.dumps(r, ensure_ascii=False, default=str)}], False
            if name == "submit_transcription":
                return self._submit(inp)
            raise ValueError(f"unknown tool {name}")
        except Exception as e:
            return [{"type": "text", "text": f"Error: {e}"}], True

    def _submit(self, inp):
        self.submits += 1
        pd = normalise(dict(inp["transcription"]))
        pd["source_pdf"] = os.path.basename(self.pdf_path)
        errs, warns = validate(pd, self.have)
        if config.DEMO:
            pd = apply_placeholders(pd)
            errs += privacy_problems(pd)
        dup = any("already has a transcription" in e for e in errs)
        errs = [e for e in errs if "already has a transcription" not in e]
        if errs and self.submits < 4:
            self.emit(f"  submit #{self.submits}: {len(errs)} problem(s) sent back")
            return [{"type": "text", "text": "Not saved. Fix and resubmit:\n- " + "\n- ".join(errs)}], True
        target_dir = self.out_dir
        if (dup or errs) and self.out_dir == config.NEW_TRANSCRIPTS:      # never let a doubtful file into the pipeline
            target_dir = os.path.join(config.REVIEW, "held")
            os.makedirs(target_dir, exist_ok=True)
            warns.insert(0, (f"{pd['pd']} already exists" if dup else "the transcription still has problems")
                         + " — held in Review\\held\\ for you to decide.")
        path = os.path.join(target_dir, f"pd_{self.stem}.py")
        write_py(pd, path, f"{self.model_note}, {datetime.date.today().isoformat()}")
        n_en = merge_english(inp.get("english") or {}) if target_dir == config.NEW_TRANSCRIPTS and not config.DEMO else 0
        self.saved, self.warnings = path, warns + errs
        self.emit(f"  saved {os.path.relpath(path, config.ROOT)} ({len(pd['pages'])} cutting orders"
                  + (f", {n_en} new English translations" if n_en else "") + ")")
        return [{"type": "text", "text": "Saved." + (" Notes: " + " | ".join(warns[:8]) if warns else "")
                 + f" You are done; reply with a one-line summary. SAVED_PATH={path}"}], False


def system_prompt():
    conv = io.open(os.path.join(config.TRANSCRIPTS, "CONVENTIONS.md"), encoding="utf-8").read()
    conv = conv.split("## Learn from earlier corrections")[0]
    names = config.load_settings("names")
    name_txt = json.dumps({k: v for k, v in names.items() if not k.startswith("_")}, ensure_ascii=False)[:3000]
    return SYSTEM_TMPL.format(conventions=conv, names=name_txt) + (DEMO_RULES if config.DEMO else "")


def confusion_guide():
    try:
        import labels
        conf = labels.confusions()
        return "Digit mix-ups the reviewer corrected before (read → true): " + (", ".join(f"{c} ×{n}" for c, n in conf[:20]) or "none yet")
    except Exception:
        return ""


def read_scan(pdf_path, out_dir=None, emit=print, max_turns=MAX_TURNS):
    """Run the agent on one scan with the Claude API. Returns {"ok", "path", "cost_usd", "turns", "warnings", "usage"}."""
    sess = ReadSession(pdf_path, out_dir, emit)
    doc = sess.doc
    system = system_prompt()
    content = [{"type": "text", "text": f"Scan: {os.path.basename(pdf_path)} — {doc.page_count} pages. Page overviews follow."}]
    for i in range(doc.page_count):
        content.append({"type": "text", "text": f"Page {i + 1}:"})
        content.append({"type": "image", "source": {"type": "base64", "media_type": "image/jpeg", "data": page_overview(doc, i)}})
    ex = _examples()
    if ex:
        content.append({"type": "text", "text": "Examples of this factory's handwriting, with the values the reviewer confirmed:"})
        content += ex
    content.append({"type": "text", "text": confusion_guide() + f"\nWrite source_pdf as \"{os.path.basename(pdf_path)}\". "
                    "Transcribe the whole package, then submit."})
    messages = [{"role": "user", "content": content}]
    client = _client()
    usage = {"in": 0, "out": 0, "cache_read": 0, "cache_write": 0}
    emit(f"Reading {os.path.basename(pdf_path)} ({doc.page_count} pages) with {MODEL} (API key)…")
    turn = 0
    for turn in range(1, max_turns + 1):
        with client.beta.messages.stream(
                model=MODEL, max_tokens=64000, system=system, tools=TOOLS, messages=messages,
                output_config={"effort": EFFORT}, cache_control={"type": "ephemeral"},
                betas=["server-side-fallback-2026-07-01"], fallbacks="default") as stream:
            resp = stream.get_final_message()
        add_usage(usage, resp)
        messages.append({"role": "assistant", "content": resp.content})
        if resp.stop_reason == "refusal":
            emit("Claude declined this request."); break
        # with a server-side fallback, only the blocks after the last 'fallback' block are the answer that counts
        blocks = list(resp.content)
        fb = [i for i, b in enumerate(blocks) if b.type == "fallback"]
        live = blocks[fb[-1] + 1:] if fb else blocks
        if resp.stop_reason == "max_tokens":
            cut = [b for b in live if b.type == "tool_use"]
            msg = [{"type": "tool_result", "tool_use_id": b.id, "is_error": True,
                    "content": "This call was cut off before it finished — send it again, more compactly."} for b in cut]
            messages.append({"role": "user", "content": msg + [{"type": "text", "text": "Your last reply was cut off. "
                             "Continue, keeping each tool call compact (submit the transcription without extra commentary)."}]})
            continue
        if resp.stop_reason == "pause_turn":
            continue
        calls = [b for b in live if b.type == "tool_use"]
        if not calls:
            if sess.saved:
                break
            messages.append({"role": "user", "content": "Please finish by calling submit_transcription with the full PD dict."})
            continue
        results = []
        for b in calls:
            blocks_out, err = sess.call(b.name, b.input if isinstance(b.input, dict) else None)
            r = {"type": "tool_result", "tool_use_id": b.id, "content": blocks_out}
            if err:
                r["is_error"] = True
            results.append(r)
        messages.append({"role": "user", "content": results})
    cost = (usage["in"] * PRICE["in"] + usage["out"] * PRICE["out"] + usage["cache_read"] * PRICE["cache_read"]
            + usage["cache_write"] * PRICE["cache_write"]) / 1e6
    emit(f"  done in {turn} turns · ≈ ${cost:.2f}" + ("" if sess.saved else " · NOT saved"))
    return {"ok": bool(sess.saved), "path": sess.saved, "cost_usd": round(cost, 3), "turns": turn, "warnings": sess.warnings,
            "usage": usage}


def read_scan_cc(pdf_path, out_dir=None, emit=print, max_turns=MAX_TURNS):
    """Same agent, run through the user's Claude Code (subscription) with the app's tools served by mcp_tools.py."""
    import pymupdf, claude_code as cc
    n = pymupdf.open(pdf_path).page_count
    out_dir = out_dir or config.NEW_TRANSCRIPTS
    system = system_prompt() + ("\n\nYour tools are named mcp__tm__<tool>. Begin with handwriting_examples, then view_page "
                                "for every page, then zoom with view_region; finish with submit_transcription.")
    prompt = (f"Scan: {os.path.basename(pdf_path)} — {n} pages. {confusion_guide()}\nWrite source_pdf as "
              f"\"{os.path.basename(pdf_path)}\". Look at the handwriting examples, view pages 1–{n}, transcribe the whole "
              "package, check every sheet, then submit.")
    state = {"saved": None}

    def on_event(ev):
        for b in cc.blocks(ev, "tool_use"):
            name, inp = b["name"].replace("mcp__tm__", ""), b.get("input") or {}
            if name == "view_region":
                emit(f"  zoom p.{inp.get('page')} {inp.get('purpose') or ''}".rstrip())
            elif name == "view_page":
                emit(f"  page {inp.get('page')} overview")
            elif name == "check_sheet":
                emit("  check sheet")
            elif name in ("lookup_code", "lookup_po"):
                emit(f"  {name.replace('lookup_', '')} {inp.get('code') or inp.get('po')}")
            elif name == "submit_transcription":
                emit("  submitting…")
        for b in cc.blocks(ev, "tool_result"):
            t = cc.result_text(b)
            if "SAVED_PATH=" in t:
                state["saved"] = t.split("SAVED_PATH=")[1].strip()
                emit(f"  saved {os.path.relpath(state['saved'], config.ROOT)}")
            elif t.startswith("Not saved"):
                emit(f"  submission sent back: {t[:160]}")

    emit(f"Reading {os.path.basename(pdf_path)} ({n} pages) with Claude Code on your Claude subscription…")
    r = cc.run(prompt, system, ["read", pdf_path, out_dir], on_event=on_event, max_turns=max_turns)
    txt = str(r.get("result") or "")
    if r.get("is_error") and not state["saved"]:
        if "authenticate" in txt.lower() or "login" in txt.lower():
            raise RuntimeError("Claude Code is not signed in — run `claude auth login` once, then try again. (" + txt[:160] + ")")
        raise RuntimeError(txt[:300] or "Claude Code reported an error")
    emit(f"  done in {r.get('num_turns')} turns · on your Claude plan (API-equivalent ≈ ${r.get('total_cost_usd') or 0:.2f})"
         + ("" if state["saved"] else " · NOT saved"))
    return {"ok": bool(state["saved"]), "path": state["saved"], "cost_usd": 0.0, "turns": r.get("num_turns"),
            "warnings": [], "usage": {}}


def read_any(pdf_path, out_dir=None, emit=print):
    """Read with whichever backend is selected (subscription via Claude Code, or API key)."""
    import claude_code
    return (read_scan_cc if claude_code.get_backend() == "subscription" else read_scan)(pdf_path, out_dir, emit)


def pending_scans():
    done = {os.path.basename(f)[3:-3] for f in config.transcript_files()}
    held = {os.path.basename(f)[3:-3] for f in glob.glob(os.path.join(config.REVIEW, "held", "pd_*.py"))}
    return [f for f in sorted(glob.glob(os.path.join(config.INBOX, "*.pdf")))
            if os.path.splitext(os.path.basename(f))[0] not in done | held]


def process_inbox(emit=print, lock=None):
    """Read every new Inbox scan, then refresh the review queue (under `lock` if given). Returns a summary dict."""
    todo = pending_scans()
    if not todo:
        emit("No new scans in the Inbox.")
        return {"read": 0, "failed": 0, "cost_usd": 0}
    emit(f"{len(todo)} new scan(s) to read.")
    ok = failed = 0
    cost = 0.0
    for f in todo:
        try:
            r = read_any(f, emit=emit)
            cost += r["cost_usd"]
            ok += r["ok"]
            failed += not r["ok"]
            for w in r["warnings"][:6]:
                emit(f"  note: {w}")
        except Exception as e:
            failed += 1
            emit(f"  ✗ {os.path.basename(f)}: {type(e).__name__}: {e}")
            if "auth" in str(e).lower() or "api_key" in str(e).lower() or "signed in" in str(e).lower():
                emit("Check the AI connection (Ask tab → 'AI settings'): sign in to Claude Code, or add an API key.")
                break
    import english
    left = english.pending()
    if left:
        emit(f"⚠ {len(left)} Thai text(s) still without English (they will show in Thai until added to Settings\\english.json).")
    import review_queue, contextlib
    with (lock or contextlib.nullcontext()):
        q = review_queue.build()
    waiting = sum(1 for i in q["items"] if i["status"] != "done")
    emit(f"Review queue refreshed: {waiting} item(s) to review · {q['trusted_not_reviewed']} readings trusted (their sheets add up).")
    emit(f"Finished: {ok} read, {failed} failed · total ≈ ${cost:.2f}.")
    return {"read": ok, "failed": failed, "cost_usd": round(cost, 3)}


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    out = sys.argv[sys.argv.index("--out") + 1] if "--out" in sys.argv else None
    if out and out in args:
        args.remove(out)
    if args:
        r = read_any(args[0], out_dir=out)
        print(json.dumps({k: v for k, v in r.items() if k != "usage"}, ensure_ascii=False, indent=1))
    else:
        process_inbox()
