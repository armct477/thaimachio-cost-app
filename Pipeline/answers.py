"""Save one review answer: update Settings/confirmations.json, add the image/label pair to Labels/, mark the queue item."""
import io, json, os, re
from PIL import Image
import config, labels


def _block(confs, pd):
    return confs.setdefault(pd, {"inputs": {}, "inputs_confirmed": [], "stacks": {}, "nt": {}, "po_confirmed": False,
                                 "weight_confirmed": False, "sizes_none": [], "cut_no_confirmed": [], "cumulative_confirmed": [],
                                 "extra_qty_confirmed": []})


class AnswerError(ValueError):
    """A review answer that cannot be saved (shown to the user; nothing is written)."""


def _num(v):
    s = str(v).strip()
    if re.fullmatch(r"-?\d+,\d{1,2}", s):            # "23,71" = decimal comma, not 2371
        s = s.replace(",", ".")
    try:
        f = float(s.replace(",", ""))
        return int(f) if f.is_integer() and "." not in s else f
    except (TypeError, ValueError):
        return s


NUMERIC = {"stack": "a weight like 23.71", "nt": "a weight like 761.85", "cumulative": "a whole number of pieces",
           "extra_qty": "a quantity like 12", "po": "a PO number like 19412"}


def _check(kind, field, v):
    if kind in NUMERIC:
        if kind == "po":
            m = re.search(r"\d{4,6}", str(v))
            if not m:
                raise AnswerError(f"Please enter {NUMERIC[kind]}.")
            return int(m.group(0))
        if not isinstance(v, (int, float)) or v < 0:
            raise AnswerError(f"'{v}' is not a number — please enter {NUMERIC[kind]}.")
        return v
    if kind == "cut_no" and not re.fullmatch(r"\d{2,4}/\d{3,6}", str(v).strip()):
        raise AnswerError("Please enter the cutting order number as book/number, e.g. 946/47289.")
    if kind == "input" and field not in ("customer", "sales", "print_supplier", "emb_supplier") and not isinstance(v, (int, float)):
        raise AnswerError(f"'{v}' is not a number — please enter an amount like 7.25.")
    return v


def apply(item, value, action="accept"):
    """action: 'accept' (value = confirmed value) or 'skip'. Returns the updated item. Raises AnswerError on bad input."""
    q = json.load(io.open(config.QUEUE_FILE, encoding="utf-8-sig"))
    it = next((i for i in q["items"] if i["id"] == item.get("id")), None)
    if it is None:
        raise AnswerError("This item is no longer in the review queue (it was refreshed) — reload the page.")
    if action == "skip":
        it["status"] = "skipped"
    else:
        confs = config.load_settings("confirmations")
        b = _block(confs, it["pd"])
        k, cno = it["kind"], it.get("cutting_order")
        if "display_value" in it and str(value).strip() == str(it["display_value"]).strip():
            value = it["value"]            # confirmed the English rendering of the original reading → keep the original
        if value in (None, "") and k != "size":
            raise AnswerError("Please enter a value (or press Skip).")
        if k == "input" and it["field"] in ("customer", "sales", "print_supplier", "emb_supplier"):
            v = str(value).strip()
        else:
            v = value if k in ("size", "cut_no") and not isinstance(value, (int, float)) else _num(value)
        v = _check(k, it.get("field"), v)
        if k == "stack":
            b["stacks"].setdefault(cno, {})[str(it["stack"])] = v
        elif k == "nt":
            b["nt"][cno] = v
        elif k == "input":
            if str(v) != str(it["value"]):
                b["inputs"][it["field"]] = _num(v) if it["field"] not in ("customer", "sales", "print_supplier", "emb_supplier") else v
            if it["field"] not in b["inputs_confirmed"]:
                b["inputs_confirmed"].append(it["field"])
        elif k == "po":
            b.setdefault("po", {})[it["code"]] = int(_num(v))
        elif k == "extra_qty":
            b.setdefault("extra_qty", {})[it["code"]] = v
            if it["code"] not in b["extra_qty_confirmed"]:
                b["extra_qty_confirmed"].append(it["code"])
        elif k == "cut_no":
            v = str(v).strip()
            if v != cno:
                b.setdefault("cut_no_fix", {})[cno] = v
            if v not in b["cut_no_confirmed"]:
                b["cut_no_confirmed"].append(v)
        elif k == "cumulative":
            b.setdefault("cumulative", {})[cno] = v
            if cno not in b["cumulative_confirmed"]:
                b["cumulative_confirmed"].append(cno)
        elif k == "size":
            if str(v).strip().lower() in ("", "not specified", "none", "-", "—"):
                if cno not in b["sizes_none"]:
                    b["sizes_none"].append(cno)
            else:
                b.setdefault("sizes_fix", {})[cno] = str(v).strip()
        config.save_settings("confirmations", confs)
        img = None
        if it.get("snip"):
            p = os.path.join(config.REVIEW, it["snip"])
            if os.path.exists(p):
                img = Image.open(p).copy()
        labels.add(it["pd"], it["src"], it.get("page"), cno, it.get("code"),
                   f"Input: {it.get('field_label') or it['field']}" if k == "input" else it["field"], it.get("stack"),
                   it["value"], v, confidence=it.get("conf"), image=img, origin="review page")
        labels.export_csv()
        import english
        it["status"], it["answer"] = "done", english.tr(v)
    with io.open(config.QUEUE_FILE, "w", encoding="utf-8") as fh:
        json.dump(q, fh, ensure_ascii=False, indent=1, default=str)
    return it
