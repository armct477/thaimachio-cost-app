"""Text lookups from the reference files, returned in English (the Excel links only carry numbers now, so no Thai flows in):
  description(code)      Inventory Map (Master!D → Description [THA], translated)
  po_supplier(po, tab)   PO.xlsx column C (fabric supplier) for a PO number, translated"""
import os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import config
from english import tr

_MAP, _PO = None, {}


def _map():
    global _MAP
    if _MAP is None:
        import openpyxl
        _MAP = {}
        ws = openpyxl.load_workbook(config.MAP_FILE, read_only=True, data_only=True)["Master"]
        for r in ws.iter_rows(min_row=5, values_only=True):
            if r[3]:
                _MAP[str(r[3]).replace(" ", "").upper()] = r
    return _MAP


def description(code):
    r = _map().get(str(code or "").replace(" ", "").upper())
    if not r:
        return "Not in Inventory Map"
    return tr(re.sub(r"\s+", " ", str(r[10] or "").replace("\xa0", " ")).strip()) or "—"


def po_supplier(po, tab="69"):
    if po in (None, ""):
        return "—"
    tab = str(tab or "69")
    if tab not in _PO:
        import openpyxl
        wb = openpyxl.load_workbook(config.PO_FILE, read_only=True, data_only=True)
        if tab not in wb.sheetnames:
            tab = "69"
        _PO[tab] = {}
        for r in wb[tab].iter_rows(min_row=2, values_only=True):
            if len(r) > 4 and r[4] not in (None, "") and r[2]:
                _PO[tab].setdefault(str(r[4]).strip(), r[2])
    m = re.search(r"\d+", str(po))
    v = _PO[tab].get(m.group(0) if m else str(po))
    return tr(str(v).strip()) if v else "—"
