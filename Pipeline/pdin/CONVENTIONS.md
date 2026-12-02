# Transcribing a Thai Machio PD package (scanned PDF) — rules agreed with the user

Each PDF is one PD (production order) package. Typical pages:
1. **ใบรายละเอียดงาน** (job detail form) and/or **ใบสั่งงาน** (job order) — often together on page 1.
2. One or more **ใบสั่งตัด** (cutting orders) — the main data.
3. Supplier **packing lists** (e.g. JONG STIT ใบรายการสินค้า / PACKING LIST), sometimes with a fabric swatch taped on.

Work at high resolution: render with PyMuPDF (`import pymupdf`), e.g. `page.get_pixmap(dpi=220, clip=pymupdf.Rect(...))`, and read crops
(left half of the cutting order = stack table, top band = header). Python: `python -I script.py` (pymupdf, PIL, openpyxl installed).
Keep all temp files inside your own work folder.

## Cutting order (ใบสั่งตัด) fields
- **pd** (primary key): blue ink at the top right, e.g. `PD69-9/18` → format `PD<Thai year 2 digits>-<month>/<number>`. Same on every sheet of a PD.
- **date** (วันที่): Thai Buddhist year, e.g. `5-9-69` → record as `(5, 9, 2569)`.
- **name** (ชื่องาน): the order name as written. Read Thai letters carefully — e.g. a customer name once read as digits because เ looks like 1 and อ like 0. Keep extras like "(3 สาย)".
- **amount** (จำนวนที่ต้องการ): as written, e.g. "40,000 ตัว" or "สีแดง 20,000 ตัว".
- **work_order**: numbers written over the shirt drawing, format 3 digits / 5–6 digits, e.g. "310/15481".
- **type** (แบบเสื้อ), **detail** (รายละเอียด): as written.
- **book**/**no**: เล่มที่ and เลขที่ (printed). If the blue PD mark covers digits, infer from the book's range (50 numbers per book: book 956 = 47751–47800) and say so.
- **code** (รหัสสินค้า): inventory code. Prefixes are **PLI** / **RPL** (not PCI/RPC). "(LAB)" is LAB in brackets — the "C" you may see is a bracket, i.e. `RPL/R(LAB)-JST-32`. The letter **O** (orange, e.g. `RPL/O7-JST-32`) is not zero. Codes usually exist in the inventory map `20250702_Thaimachio_Inventory_Map_Master_vF.xlsx` (sheet Master, column D) and in `PO.xlsx` (tab per Thai year "69", column G) — use them to confirm a reading.
- **mark** (มาร์ค): pieces per ply. **pcs** (จำนวนตัด) must equal total plies × mark — a strong check.
- **pcs** (จำนวนตัด), **cumulative** (จำนวนตัดสะสม; None if blank), **left** (ผ้าเหลือ kg; 0 if blank/dash/“ใช้วางผ้า”-type remark).
- **nt**: the highlighted number after "รวม NT" (net weight, kg). Sometimes written in a stack row (e.g. "พับที่ NT 161.52").
- **Stacks** (พับที่ 1–30): weight in kg (XX.XX) next to each stack, plies in the next column. Extra stacks 31, 32 … are written in the
  5th column as "(31) 24.31-13" (weight-plies). A dash "—" or an arrow = no weight → `None` (counts as 0).
- **THE KEY CHECK:** on these sheets **NT = sum of all stack weights − leftover (ผ้าเหลือ)**, normally to the cent. Use it to resolve
  ambiguous digits (choose the reading that reconciles) and to set confidence. If a sheet does not reconcile, keep the most likely
  reading, and name the most suspicious stack.
- **Sizes**: in the size tables (ขนาดเสื้อ) take ONLY the numeric size like `46x29` / `48x30` (ignore S/M/L/XXL labels and other text).
  If a count is written next to it (right-hand column, or sometimes in the left margin), record it; otherwise count = None
  (= all pcs are that size). Several sizes per sheet are possible. No size written → `[(None, None, "No size written on sheet")]`.
- Top-of-sheet notes (above "ใบสั่งตัด" and above the logo) — record exactly:
  - number above ใบสั่งตัด (sometimes with "เย็บ") = **labour per piece** (ค่าแรง/ตัว);
  - "ขาย <n>" on the วันที่ row = **selling price per piece**;
  - name + number above the Thai Machio logo = the **ปัก (embroidery) or พิมพ์ (print) supplier and its price per piece**;
  - other labelled amounts (e.g. "ปก 2260.50", "กระดุม 97.22", "ค่ารถ 12,000") are **order TOTALS** for: ปก, กระดุม, ซิป, ห่วง,
    เทปสะท้อนแสง, เชือก, อื่นๆ (ค่ารถ/logistics and anything unlabelled-other go to อื่นๆ).

## ใบรายละเอียดงาน (job detail)
ชื่องาน, จำนวน (order qty), ปัก/พิมพ์ — which word is **circled** (ปัก or พิมพ์, could be both) + supplier name, ราคา (that supplier's price per
piece), ผ้า (fabric text), PO.NO. (fabric PO = digits before "/68" or "/69"), ราคาขาย (selling price), เลขที่ใบงาน (= work order).

## ใบสั่งงาน (job order)
ชื่อลูกค้า (customer), sales employee written above the logo (may be English initials), แบบเสื้อ, sizes with counts
(e.g. L 200 44x30), กำหนดเสร็จ (due date), เลขที่ (work order).

## Packing list / swatch
P/O NO. (e.g. A19359/69 → PO 19359), inventory code handwritten on it, and the swatch tape weight: digits after "นน" (e.g. "7นน141" → 141).

## Name lists (pick the closest real name when handwriting is unclear)
- Sales and print/embroidery supplier names come from `Settings/names.json` (pseudonyms in this shared copy).
  Several people on one job are written with " / ". "Free" = cost 0; "no embroidery / no print" = none.

## Output — write `pd_<FILESTEM>.py` (UTF-8) in the folder you are given, containing exactly one dict `PD`:
```python
PD = {
  "pd": "PD69-8/4", "source_pdf": "20261202154052.pdf",
  "job": {   # from ใบรายละเอียดงาน / ใบสั่งงาน; None for anything absent
    "customer": None, "sales": None, "job_name": None, "work_order": None, "order_qty": None,
    "fabric_text": None, "fabric_po": None,            # int, e.g. 19352
    "selling_price": None,
    "print_supplier": None, "print_price": None,      # พิมพ์ circled
    "emb_supplier": None, "emb_price": None,          # ปัก circled
    "due_date": None, "sizes_ordered": [],            # [("L", "44x30", 200), ...] from ใบสั่งงาน
    "notes": "",
  },
  "top_notes": {   # handwritten on the cutting orders (state which sheet)
    "labour": None, "sell": None, "supplier_name": None, "supplier_price": None,
    "totals": {},       # {"ต้นทุนปก": 2260.50, "ต้นทุนกระดุม": 97.22, "ต้นทุนอื่นๆ": 12000}
    "raw": "",          # exact text you saw and where
  },
  "packing": [ {"po": 19359, "code": "PLI4110/45-JST-72", "swatch_weight": 141, "page": 3} ],
  "pages": [ {   # one per cutting order, in PDF order
      "p": 2, "date": (5, 8, 2569), "name": "...", "amount": "...", "work_order": "309/15419", "type": "...", "detail": "...",
      "book": "951", "no": "47507", "code": "PLI380/W-JST-72", "mark": 9,
      "nt": 761.85, "left": 0, "pcs": 3600, "cumulative": 3600,
      "w": [24.73, 24.17, None, ...],      # stacks 1..n in order (list) — or a dict {1: 21.02, 2: 20.44, 6: ...} if rows are skipped
      "extra": {31: 24.31, 32: 23.77},      # 5th-column stacks
      "plies_total": 400,                   # รวมชั้น/ total plies if written, else None
      "sizes": [("46x29", None, "")],
      "stack_conf": {5: (0.80, "middle digit overwritten; 23.72 reconciles")},   # only stacks < 97% confident
      "nt_conf": 0.98, "notes": "anything odd",
      "reconciles": True, "recon_diff": 0.00   # sum(stacks) − left − nt
  } ],
  "issues": ["plain-language list of anything unclear / missing / inconsistent"],
  "page_index": {   # PDF page numbers (1-based) — used to cut the close-up snippets on the review page
    "job_form": 1,                  # page with ใบรายละเอียดงาน / ใบสั่งงาน (None if absent)
    "top_notes": 2,                 # cutting-order page that carries the labour / ขาย / supplier / totals notes
    "packing": {"PLI4110/45-JST-72": 3},          # packing-list page per inventory code
    "extra_rows": {"YS/W-SST-60": [2, 16, 18]},   # extra material written on a sheet: [page, first row, last row] or [page]
  },
}
```
Values in "comment"-type text should say which form they came from (ใบรายละเอียดงาน, ใบสั่งงาน, "above ใบสั่งตัด", "ขาย",
"above the logo", packing list) — the review page uses those words to pick the snippet.

## Learn from earlier corrections
Before reading, run `python -I ..\reading_guide.py` (from this folder) — it prints the digit/letter confusions the user has
corrected before and example crops. Watch for exactly those confusions, and lower the confidence of any reading that matches one.
Confidence: 0.97 = clear and the sheet reconciles; 0.90 = clear but the sheet does not reconcile; ≤0.80 = ambiguous digit.
Finally run a small self-check (sum of stacks − left vs nt per sheet; pcs vs plies × mark; cumulative chain) and report it.
