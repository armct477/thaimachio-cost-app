"""Build the review queue (Review/queue.json + Review/snips/*.png) from the current data and Settings/.

Very uncertain readings always require review, even when totals reconcile.
Queued: stack readings and NT on sheets that do not reconcile, typed values from the forms, fabric POs,
extra-material quantities, and inferred items (covered cutting-order numbers, missing sizes, inferred cumulatives)."""
import sys, io, os, re, json, datetime
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import config, english
import snippets as S
from pdmodel import load_all, stacks, cut_no, recon

SNIPS = os.path.join(config.REVIEW, "snips")
LABEL = {"customer": "Customer", "sales": "Sales employee", "print_supplier": "Print supplier", "emb_supplier": "Embroidery supplier",
         "price": "Selling price / pc", "print_price": "Print price / pc", "emb_price": "Embroidery price / pc",
         "labour": "Labour / pc", "ค่าแรง": "Labour / pc"}


def _alts(value, note, extra=()):
    out = []
    try:
        base = abs(float(value))
    except (TypeError, ValueError):
        base = None
    from_note = re.findall(r"\d+\.\d+", note or "")
    for v in [value, *extra, *from_note]:
        if v is None:
            continue
        try:
            f = round(float(v), 2)
        except (TypeError, ValueError):
            continue
        # numbers quoted in the note are only offered when they look like an alternative reading of the same cell
        # (e.g. "23.71 vs 23.75"), not a difference such as "0.04 kg short"
        if v in from_note and base and abs(f - base) > 0.5 * base:
            continue
        if f not in out:
            out.append(f)
    return out[:4]


def build():
    policy = config.load_settings("policy")
    tol = policy.get("reconcile_tolerance_kg", 0.005)
    auto = (policy.get("auto_accept") or {}).get("enabled", True)
    floor = float((policy.get("auto_accept") or {}).get("minimum_confidence", 0.85))
    if not 0 <= floor <= 0.97:
        raise ValueError("minimum_confidence must be between 0 and 0.97")
    old = {}
    if os.path.exists(config.QUEUE_FILE):
        old = {i["id"]: i for i in json.load(io.open(config.QUEUE_FILE, encoding="utf-8-sig")).get("items", [])}
    os.makedirs(SNIPS, exist_ok=True)
    items, trusted, sheets_ok, sheets = [], 0, 0, 0
    for pd in load_all():
        P, src = pd["pd"], pd["source"]
        hints = S.page_hints(P, (pd.get("job") or {}).get("page_index") if pd.get("job") else None)
        for pg in pd["pages"]:
            page, cno, code = pg.get("pdf_page") or pg.get("p"), cut_no(pg), pg["code"]
            st_map = {st: w for st, w in stacks(pg) if w is not None}
            diff = recon(pg)
            ok = abs(diff) < tol
            sheets += 1
            sheets_ok += ok
            ctx = {"stacks": {str(k): v for k, v in st_map.items()}, "left": pg.get("left") or 0, "nt": pg["nt"],
                   "unit": pg.get("unit", "kg")}
            base = {"pd": P, "src": src, "page": page, "cutting_order": cno, "code": code, "where": f"{cno} · {code}"}
            pending = []
            for st, w in st_map.items():
                if st not in pg["stack_conf"]:          # clear reading: never queued on its own (NT item covers the sheet)
                    continue
                conf, note = pg["stack_conf"][st]
                if conf >= 0.97:
                    continue
                if ok and auto and conf >= floor:
                    trusted += 1
                    continue
                pending.append(st)
                fix = round(w + (pg["nt"] + (pg.get("left") or 0) - sum(st_map.values())), 2)
                items.append(dict(base, id=f"{P}|{cno}|{code}|stack|{st}", kind="stack", stack=st, field=f"Stack {st} weight",
                                  value=w, conf=conf, comment=note or ("Low confidence despite matching totals" if ok else f"Sheet does not reconcile ({diff:+.2f})"),
                                  alternatives=_alts(w, note, [fix]), reconcile_value=fix, sheet=dict(ctx, target=str(st))))
            nt_conf = pg["nt_conf"] if pg.get("nt_conf") is not None else 0.95
            nt_resolved = nt_conf >= 1.0 and not pending
            if (not ok and not nt_resolved) or nt_conf < 0.97 and not (ok and auto and nt_conf >= floor):
                items.append(dict(base, id=f"{P}|{cno}|{code}|nt", kind="nt", field="NT (net weight total)", value=pg["nt"],
                                  conf=pg.get("nt_conf"), comment=(pg.get("notes") or "")[:240],
                                  alternatives=_alts(pg["nt"], "", [round(sum(st_map.values()) - (pg.get("left") or 0), 2)]),
                                  sheet=dict(ctx, target="nt")))
            if pg.get("cut_no_inferred"):
                items.append(dict(base, id=f"{P}|{cno}|{code}|cut_no", kind="cut_no", field="Cutting order no.",
                                  value=cno, conf=None, comment="Partly covered by the blue PD mark; inferred from the book's number range",
                                  alternatives=[]))
            if pg.get("cum_comment") and not pg.get("cum_confirmed"):
                items.append(dict(base, id=f"{P}|{cno}|{code}|cumulative", kind="cumulative", field="Cumulative pieces cut",
                                  value=pg.get("cumulative"), conf=None, comment=pg["cum_comment"], alternatives=[]))
            for sz, n_, note in pg["sizes"]:
                if sz is None and not pg.get("sizes_confirmed"):
                    items.append(dict(base, id=f"{P}|{cno}|{code}|size", kind="size", field="Size", value="Not specified",
                                      conf=None, comment=note or "No size written", alternatives=[]))
        for field, (v, comment, confirmed) in pd["inputs"].items():
            if confirmed:
                continue
            items.append(dict(pd=P, src=src, page=None, cutting_order="", code="", where="Overview", id=f"{P}|input|{field}",
                              kind="input", field=field, field_label=LABEL.get(field, field), value=v, conf=None,
                              comment=comment, alternatives=[]))
        for rm in pd["rm"]:
            if not rm.get("po_confirmed") and rm.get("po"):
                items.append(dict(pd=P, src=src, page=None, cutting_order="", code=rm["code"], where="Raw Material Cost",
                                  id=f"{P}|po|{rm['code']}|{'x' if rm.get('qty') is not None else 'main'}", kind="po",
                                  field=f"Fabric PO # ({rm['code']})", value=rm["po"], conf=None, comment=rm["po_comment"], alternatives=[]))
            if rm.get("qty") is not None and not rm.get("qty_confirmed"):
                items.append(dict(pd=P, src=src, page=None, cutting_order="", code=rm["code"], where="Raw Material Cost",
                                  id=f"{P}|extra_qty|{rm['code']}", kind="extra_qty", field=f"Extra material qty ({rm['code']})",
                                  value=rm["qty"], conf=None, comment=rm.get("extra_note", ""), alternatives=[]))
    # snippets + keep earlier answers/skips
    for it in items:
        hints = S.page_hints(it["pd"])
        safe = re.sub(r"[^A-Za-z0-9]+", "_", it["id"])
        it["snip"] = f"snips/{safe}.png"
        try:
            im = S.snip_for(it, hints)
            if im is not None:
                if im.width < 600:          # upscale small crops for the review screen
                    im = im.resize((min(900, im.width * 2), int(im.height * min(900, im.width * 2) / im.width)))
                im.save(os.path.join(config.REVIEW, it["snip"]))
            else:
                it["snip"] = None
        except Exception as e:
            it["snip"], it["snip_error"] = None, str(e)
        prev = old.get(it["id"])
        if prev and (prev.get("value") != it["value"] or prev.get("src") != it["src"] or prev.get("sheet") != it.get("sheet")):
            prev = None
        it["status"] = prev["status"] if prev and prev.get("status") in ("skipped", "done") else "pending"
        if prev and prev.get("status") == "done" and "answer" in prev:
            it["answer"] = prev["answer"]
        if it.get("page") is None:
            for key in ("job_form", "top_notes"):
                if hints.get(key) and (key == "job_form") == ("ใบ" in (it.get("comment") or "")):
                    it["page"] = hints[key]
    for it in items:          # English for display (after snippets/pages, which read the Thai comments)
        it["field_label"] = english.tr(LABEL.get(it["field"]) or it.get("field_label") or it["field"])
        it["comment"] = english.tr(it.get("comment"))
        it["where"] = english.tr(it.get("where"))
        if isinstance(it.get("value"), str):
            it["display_value"] = english.tr(it["value"])
        if isinstance(it.get("answer"), str):
            it["answer"] = english.tr(it["answer"])
    q = {"built": datetime.datetime.now().isoformat(timespec="seconds"), "items": items,
         "trusted_not_reviewed": trusted, "sheets": sheets, "sheets_reconciled": sheets_ok}
    with io.open(config.QUEUE_FILE + ".tmp", "w", encoding="utf-8") as fh:
        json.dump(q, fh, ensure_ascii=False, indent=1, default=str)
    os.replace(config.QUEUE_FILE + ".tmp", config.QUEUE_FILE)
    return q


if __name__ == "__main__":
    q = build()
    print(f"queue: {len(q['items'])} items | trusted, not reviewed: {q['trusted_not_reviewed']} | "
          f"sheets reconciled: {q['sheets_reconciled']}/{q['sheets']}")
