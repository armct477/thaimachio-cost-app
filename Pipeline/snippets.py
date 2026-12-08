"""Crop the image snippet for a review item straight from the scanned PDF.

Stack rows are located by detecting the ruled lines of the stack table on each page (robust to scan offsets);
other items use fixed regions of the standard Thai Machio forms."""
import os, functools
import numpy as np
from PIL import Image

import config
DPI = 130


@functools.lru_cache(maxsize=64)
def page_image(pdf, page):            # page is 1-based
    import pymupdf
    doc = pymupdf.open(config.find_scan(pdf))
    pix = doc[page - 1].get_pixmap(dpi=DPI)
    return Image.frombytes("RGB", (pix.width, pix.height), pix.samples)


def _border_extent(a):
    """Top/bottom of the stack table from its left vertical border (longest dark vertical run near the left edge)."""
    H, W = a.shape[:2]
    best = (0, 0, 0)
    for x in range(int(W * 0.02), int(W * 0.14)):
        col = a[:, x, :].mean(axis=1) < 190
        run_start, gap, start = None, 0, None
        y = int(H * 0.10)
        while y < H:
            if col[y]:
                if start is None:
                    start = y
                gap = 0
                end = y
            elif start is not None:
                gap += 1
                if gap > 6:
                    if end - start > best[0]:
                        best = (end - start, start, end)
                    start, gap = None, 0
            y += 1
        if start is not None and end - start > best[0]:
            best = (end - start, start, end)
    return best


@functools.lru_cache(maxsize=64)
def table_lines(pdf, page):
    """y positions (px) of the 32 horizontal rules of the left stack table (top of row 1 … bottom of รวม).
    Tries several darkness thresholds (scans differ); takes the first that finds all 32 evenly spaced rules,
    bottom-anchored; otherwise snaps the longest partial run onto the form's 32-row grid."""
    img = page_image(pdf, page)
    a = np.asarray(img).astype(int)
    H = a.shape[0]
    partial = []
    for thr_dark, thr_frac in ((185, 0.55), (200, 0.45), (210, 0.35), (175, 0.6), (220, 0.3)):
        run = _run(a, thr_dark, thr_frac)
        if len(run) >= 32:
            return tuple(run[-32:])
        partial.append(run)
    best = max(partial, key=len)
    if len(best) >= 12:
        sp = (best[-1] - best[0]) / (len(best) - 1)
        k = int(round((best[0] - H * 0.186) / sp))
        k = max(0, min(k, 32 - len(best)))
        top = best[0] - k * sp
        return tuple(int(top + j * sp) for j in range(32))
    top, sp = H * 0.188, H * 0.0245
    return tuple(int(top + k * sp) for k in range(32))


def _run(a, thr_dark, thr_frac):
    H, W = a.shape[:2]
    band = a[:, int(W * 0.07):int(W * 0.30), :]
    dark = band.mean(axis=2) < thr_dark
    frac = dark.mean(axis=1)
    ys = np.where(frac > thr_frac)[0]
    groups, cur = [], []
    for y in ys:
        if cur and y - cur[-1] > 2:
            groups.append(int(np.mean(cur))); cur = []
        cur.append(y)
    if cur:
        groups.append(int(np.mean(cur)))
    groups = [g for g in groups if g > H * 0.12]
    best = []
    for i in range(len(groups)):            # longest run of evenly spaced lines
        run = [groups[i]]
        for g in groups[i + 1:]:
            gap = g - run[-1]
            if len(run) == 1:
                if H * 0.018 <= gap <= H * 0.035:
                    run.append(g)
            else:
                sp = (run[-1] - run[0]) / (len(run) - 1)
                if abs(gap - sp) <= sp * 0.2:
                    run.append(g)
                elif gap > sp * 1.2:
                    break
        if len(run) > len(best):
            best = run
    # header underlines (ชื่องาน, จำนวนที่ต้องการ) are spaced like table rows, so callers anchor at the bottom: the
    # last evenly spaced rule is the bottom of the รวม row (the ผ้าเหลือ line below it is further away)
    return best


def _crop(img, box, max_w=420, max_h=90):
    x0, y0, x1, y1 = [int(v) for v in box]
    im = img.crop((max(0, x0), max(0, y0), min(img.width, x1), min(img.height, y1)))
    im.thumbnail((max_w, max_h))
    return im


def stack_snip(pdf, page, stack):
    img = page_image(pdf, page)
    L = table_lines(pdf, page)
    W = img.width
    row = stack if stack <= 30 else stack - 30
    sp = (L[-1] - L[0]) / 31
    y0, y1 = L[row - 1] - sp * 0.35, L[row] + sp * 0.35
    x1 = 0.33 if stack <= 30 else 0.50
    return _crop(img, (W * 0.035, y0, W * x1, y1))


def nt_snip(pdf, page):
    img = page_image(pdf, page)
    L = table_lines(pdf, page)
    sp = (L[-1] - L[0]) / 31
    return _crop(img, (img.width * 0.035, L[30] - sp * 0.35, img.width * 0.50, L[31] + sp * 1.2))


def rows_snip(pdf, page, first, last, x1=0.50):
    img = page_image(pdf, page)
    L = table_lines(pdf, page)
    sp = (L[-1] - L[0]) / 31
    return _crop(img, (img.width * 0.035, L[first - 1] - sp * 0.3, img.width * x1, L[last] + sp * 0.3), max_h=110)


def region(pdf, page, fx0, fy0, fx1, fy1, max_w=420, max_h=110):
    img = page_image(pdf, page)
    W, H = img.size
    return _crop(img, (W * fx0, H * fy0, W * fx1, H * fy1), max_w, max_h)


# fixed regions of the standard forms (fractions of the page)
TOP_NOTES = (0.0, 0.0, 1.0, 0.13)          # labour above ใบสั่งตัด, supplier above logo, ขาย on the วันที่ row, totals
CUT_NO = (0.55, 0.0, 1.0, 0.08)            # เล่มที่ / เลขที่
SIZES = (0.47, 0.35, 1.0, 0.72)            # size tables
CUMULATIVE = (0.48, 0.86, 1.0, 0.95)       # จำนวนตัด / จำนวนตัดสะสม
JOB_DETAIL = (0.10, 0.0, 1.0, 0.42)        # ใบรายละเอียดงาน on the job-form page
PACKING_PO = (0.0, 0.05, 1.0, 0.25)        # packing-list header incl. P/O NO.


# ---------------------------------------------------------------- regions of the other handwritten values
TOP = {"labour": (0.33, 0.0, 0.68, 0.075), "sell": (0.18, 0.065, 0.56, 0.135), "logo": (0.08, 0.0, 0.48, 0.075),
       "totals": (0.40, 0.03, 1.0, 0.135)}
JOB_FORM = (0.22, 0.02, 0.95, 0.27)          # ใบรายละเอียดงาน: ชื่องาน … เลขที่ใบงาน
JOB_ORDER_HEAD = (0.0, 0.44, 0.62, 0.70)     # ใบสั่งงาน header: customer, sales above the logo


_PAGE_INDEX = None


def _transcribed_page_index():
    """{pd: page_index} from the 'page_index' entry of each pd_*.py transcription (written by the reading agents)."""
    global _PAGE_INDEX
    if _PAGE_INDEX is None:
        import glob, importlib.util
        _PAGE_INDEX = {}
        for f in config.transcript_files():
            try:
                spec = importlib.util.spec_from_file_location("_pi", f)
                m = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(m)
                if getattr(m, "PD", None) and m.PD.get("page_index"):
                    _PAGE_INDEX[m.PD["pd"]] = m.PD["page_index"]
            except Exception:
                pass
    return _PAGE_INDEX


def page_hints(pd, transcription_hints=None):
    """Where things are in a PD's scan: job_form page, top_notes page, packing pages per code, extra_rows per code.
    Order of precedence: page_hints.json (hand-made) > transcription_hints > page_index in the pd_*.py file."""
    import json, io as _io
    path = os.path.join(config.TRANSCRIPTS, "page_hints.json")
    hints = {}
    if os.path.exists(path):
        with _io.open(path, encoding="utf-8-sig") as fh:
            hints = json.load(fh)
    h = dict(_transcribed_page_index().get(pd) or {})
    h.update(transcription_hints or {})
    h.update(hints.get(pd) or {})
    return h


def snip_for(item, hints):
    """Image crop for a review/label item (dict with kind, src, page, stack, field, code, comment)."""
    k, src = item["kind"], item["src"]
    if k == "stack":
        return stack_snip(src, item["page"], item["stack"])
    if k == "nt":
        return nt_snip(src, item["page"])
    if k == "cut_no":
        return region(src, item["page"], *CUT_NO)
    if k == "cumulative":
        return region(src, item["page"], *CUMULATIVE)
    if k == "size":
        return region(src, item["page"], 0.47, 0.35, 0.95, 0.72, max_h=240)
    if k == "extra_qty":
        ex = (hints.get("extra_rows") or {}).get(item["code"])
        if not ex:
            return None
        if len(ex) == 3:
            return rows_snip(src, ex[0], ex[1], ex[2], x1=0.55)
        return region(src, ex[0], 0.03, 0.15, 0.62, 0.40, max_h=200)
    if k == "po":
        pk = (hints.get("packing") or {}).get(item["code"])
        if pk and "packing" in (item.get("comment") or ""):
            return region(src, pk, *PACKING_PO, max_h=120)
        return region(src, hints["job_form"], *JOB_FORM, max_h=200) if hints.get("job_form") else None
    if k == "input":
        cm = item.get("comment") or ""
        if "ใบรายละเอียดงาน" in cm and hints.get("job_form"):
            return region(src, hints["job_form"], *JOB_FORM, max_h=200)
        if "ใบสั่งงาน" in cm and hints.get("job_form"):
            return region(src, hints["job_form"], *JOB_ORDER_HEAD, max_h=240)
        tn = hints.get("top_notes")
        if not tn:
            return None
        if "above ใบสั่งตัด" in cm or item.get("field") == "ค่าแรง":
            return region(src, tn, *TOP["labour"], max_h=80)
        if "ขาย" in cm or item.get("field") == "price":
            return region(src, tn, *TOP["sell"], max_h=80)
        if "logo" in cm:
            return region(src, tn, *TOP["logo"], max_h=80)
        return region(src, tn, *TOP["totals"], max_h=90)
    return None
