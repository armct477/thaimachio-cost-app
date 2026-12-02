"""Thai → English for everything the app shows or writes (the user asked for English-only outputs).

Settings/english.json holds:
  "exact":    {thai string: english}  — whole-string translations (labels, names, descriptions, notes)
  "glossary": {thai word/phrase: english} — fallback for new strings: replaced longest-first; accepted only if no Thai is left
Strings that still contain Thai after both steps are collected in MISSING (and reported by build/audit) so the dictionary
can be extended — run `python -I english.py --missing` to list them."""
import os, re, json, io, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import config

THAI = re.compile(r"[฀-๿]")
_D = None
MISSING = set()


def has_thai(s):
    return isinstance(s, str) and bool(THAI.search(s))


def _norm(s):
    return re.sub(r"\s+", " ", s.replace("\xa0", " ")).strip()


def _load():
    global _D
    if _D is None:
        d = config.load_settings("english", {"exact": {}, "glossary": {}})
        ok = lambda v: isinstance(v, str) and v.strip()        # an empty translation must not erase text
        exact = {_norm(k): v for k, v in (d.get("exact") or {}).items() if ok(v)}
        gl = sorted(((k, v) for k, v in (d.get("glossary") or {}).items() if k and ok(v)), key=lambda kv: -len(kv[0]))
        _D = (exact, gl)
    return _D


def reload():
    global _D
    _D = None


def tr(s, record=True):
    """English for one value. Non-strings and Thai-free strings come back unchanged."""
    if not has_thai(s):
        return s
    exact, gl = _load()
    key = _norm(s)
    lead = " " if s[:1].isspace() else ""          # keep edge spaces (formula fragments like " ตัว" → " pcs")
    trail = " " if s[-1:].isspace() else ""
    if key in exact:
        return lead + exact[key] + trail
    out = key
    for th, en in gl:
        if th in out:
            out = out.replace(th, f" {en} ")
    out = re.sub(r"\s+", " ", out).strip()
    out = re.sub(r"\s+([,.;:)/])", r"\1", out)
    out = re.sub(r"([(/])\s+", r"\1", out)
    if has_thai(out):
        if record:
            MISSING.add(key)
        return s
    return lead + out + trail


def tr_formula(f):
    """Translate the "string literals" inside an Excel formula."""
    if not has_thai(f):
        return f
    return re.sub(r'"((?:[^"]|"")*)"', lambda m: '"' + str(tr(m.group(1).replace('""', '"'))).replace('"', '""') + '"', f)


def tr_deep(obj):
    """Translate every string inside nested dicts / lists / tuples (keys kept)."""
    if isinstance(obj, str):
        return tr(obj)
    if isinstance(obj, dict):
        return {k: tr_deep(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [tr_deep(v) for v in obj]
    if isinstance(obj, tuple):
        return tuple(tr_deep(v) for v in obj)
    return obj


def workbook_strings(wb):
    """Every Thai-bearing string in an openpyxl workbook: (kind, text)."""
    out = set()
    for ws in wb.worksheets:
        for row in ws.iter_rows():
            for c in row:
                v = c.value
                if isinstance(v, str) and has_thai(v):
                    if v.startswith("="):
                        for lit in re.findall(r'"((?:[^"]|"")*)"', v):
                            if has_thai(lit):
                                out.add(lit.replace('""', '"'))
                    else:
                        out.add(v)
                if c.comment is not None and has_thai(c.comment.text):
                    out.add(c.comment.text)
                if has_thai(c.number_format):
                    out.update(x for x in re.findall(r'"([^"]*)"', c.number_format) if has_thai(x))
        for rng in ws.conditional_formatting:
            for rule in rng.rules:
                for f in rule.formula or []:
                    out.update(lit for lit in re.findall(r'"((?:[^"]|"")*)"', f) if has_thai(lit))
        for hf in (ws.oddHeader, ws.oddFooter, ws.evenHeader, ws.evenFooter):
            for part in (hf.left, hf.center, hf.right):
                if part.text and has_thai(part.text):
                    out.add(part.text)
    return out


def translate_workbook(wb):
    """In-place: cell text, formula literals, comments, number formats, conditional-format formulas, headers/footers.
    Returns the set of strings that could not be translated."""
    MISSING.clear()
    for ws in wb.worksheets:
        for row in ws.iter_rows():
            for c in row:
                v = c.value
                if isinstance(v, str) and has_thai(v):
                    c.value = tr_formula(v) if v.startswith("=") else tr(v)
                if c.comment is not None and has_thai(c.comment.text):
                    c.comment.text = tr(c.comment.text)
                if has_thai(c.number_format):
                    c.number_format = re.sub(r'"([^"]*)"', lambda m: '"' + str(tr(m.group(1))) + '"', c.number_format)
        for rng in ws.conditional_formatting:
            for rule in rng.rules:
                if rule.formula:
                    rule.formula = [tr_formula(f) for f in rule.formula]
        for hf in (ws.oddHeader, ws.oddFooter, ws.evenHeader, ws.evenFooter):
            for part in (hf.left, hf.center, hf.right):
                if part.text and has_thai(part.text):
                    part.text = tr(part.text)
    return set(MISSING)


def count_thai(wb):
    """(number of Thai strings left, examples) — used by the audit."""
    left = sorted(workbook_strings(wb))
    return len(left), left[:10]


def pending():
    """Thai strings in the transcriptions / history that have no English yet (run after reading new scans)."""
    from pdmodel import load_all
    import history
    MISSING.clear()
    tr_deep([{k: v for k, v in pd.items() if k != "source"} for pd in load_all()])
    for s in history.thai_strings():
        tr(s)
    return sorted(MISSING)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if "--pending" in sys.argv:
        p = pending()
        print(f"{len(p)} Thai string(s) without English — add them to Settings/english.json under 'exact':")
        print(json.dumps({s: "" for s in p}, ensure_ascii=False, indent=1))
    if "--missing" in sys.argv:
        import openpyxl
        wb = openpyxl.load_workbook(sys.argv[-1]) if sys.argv[-1].endswith(".xlsx") else None
        if wb:
            n, ex = count_thai(wb)
            print(f"Thai strings left in workbook: {n}")
            for e in ex:
                print("  ", e)
