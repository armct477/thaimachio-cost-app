"""Transcription of one scanned PD package — anonymised (names replaced by pseudonyms). Schema: CONVENTIONS.md."""
PD = {'pd': 'PD69-8/3',
 'source_pdf': '20261202154001.pdf',
 'job': {'customer': 'Customer 011',
         'sales': 'Sales C / Sales D',
         'job_name': 'Customer 011',
         'work_order': '309/15419',
         'order_qty': 500,
         'fabric_text': 'TC',
         'fabric_po': 19352,
         'selling_price': 200,
         'print_supplier': None,
         'print_price': None,
         'emb_supplier': 'Supplier 13',
         'emb_price': 12,
         'due_date': (20, 8, 2569),
         'sizes_ordered': [('L', '44x30', 200), ('XL', '46x31', 200), ('XXL', '48x32', 100)],
         'notes': "Job detail form: job name handwritten with a Kh-like first letter (reads 'Customer 011'), but the "
                  'cutting order, PO.xlsx tab 69 (PO 19352, sales Sales C) and Cost69F all say Customer 011 -> '
                  "recorded Customer 011. Embroidery is circled; supplier written 'Supplier 13'-like (6 cursive glyphs "
                  "ending [name]) = list name Supplier 13 (Cost69F 'print/heat-transfer/embroidery supplier' = "
                  "Supplier 13, embroidery cost 12). Price 12. Fabric 'TC'. 'Sadi' field (probably Stock): only a "
                  'stray mark. PO.NO. 19352/69. Selling price 200. Job sheet no. 309/15419. Buttons checkbox has a '
                  "diagonal tick; no accessory PO numbers written. Job order: blue '8/3' written above (= PD 8/3); "
                  "book no. 309 number 15419; date 30-7-69; sales 'Sales C / Sales D' above logo; customer name "
                  "written 'Customer 011'-like (= Customer 011); shirt style 'long-sleeve shirt'; print design line: "
                  "'embroidery pocket + back e??i??' (last word unclear); due date 20-8-69; pocket: 1; buttons 5-6; "
                  "collar: shirt collar; sleeves: long; note in size area 'TC fabric, denim blue'; adult sizes L 200 "
                  '(44x30), XL 200 (46x31), XXL 100 (48x32), total 500 — size numbers are partly cut off at the page '
                  'edge. PO.xlsx says the fabric is Sambe (SAMBE/DB3-SNT-44, navy, SNT, 945 yd @ 40), not TC.'},
 'top_notes': {'labour': 45,
               'sell': 200,
               'supplier_name': 'Supplier 13',
               'supplier_price': 12,
               'totals': {'ต้นทุนกระดุม': 208.33},
               'raw': "Cutting order p.2 (950/47470): above 'cutting order' = 'Ab' (this hand writes 4 as 'A' and 5 "
                      "like 'b' with a top bar) -> 45 = labour/pc (Cost69F labour 45 agrees); above the Thai Machio "
                      "logo = 'Supplier 13 12' (cursive 'Supplier 13', read as [name] = Supplier 13) -> embroidery "
                      "supplier, 12/pc; right of the cutting order header below book no. = 'buttons 208.33' (order "
                      "total); date row = 'sell 200' (selling price/pc)."},
 'packing': [],
 'pages': [{'p': 2,
            'date': (4, 8, 2569),
            'name': 'Customer 011',
            'amount': '500 pcs',
            'work_order': '309/15419',
            'type': 'Shirt, long sleeve, denim blue',
            'detail': 'Back embroidery + pocket embroidery',
            'book': '950',
            'no': '47470',
            'code': 'SAMBE/DB3-SNT-44',
            'mark': None,
            'mark_detail': {'L+XL marker (stacks 1-7, 100 plies)': 4, 'XXL marker (stack 7 cont. + 11, 50 plies)': 2},
            'nt': 945.0,
            'left': 0,
            'pcs': 500,
            'cumulative': 500,
            'w': {1: 95.0, 2: 102.0, 3: 89.0, 4: 88.0, 5: 138.0, 6: 137.0, 7: 137.0, 11: 158.0},
            'extra': {},
            'plies_total': 150,
            'sizes': [('46x30', 200, 'L; reads 46x30 (job order says 44x30 — possible slip)'),
                      ('46x31', 200, 'XL'),
                      ('48x32', 100, 'XXL')],
            'stack_conf': {2: (0.85,
                               "last digit looks like 2 (writer's 3s have two bumps); 103 would reconcile exactly"),
                           4: (0.8,
                               'first digit overwritten (looks like 9 corrected to 8); second digit clearly 8; 89 '
                               'would also reconcile')},
            'nt_conf': 0.97,
            'notes': "Units are YARDS (yd), not kg: printed 'kg' column but fabric SAMBE is bought by the yard; NT 945 "
                     "equals PO 19352 qty 945 yd (PO.xlsx tab 69) and Cost69F 'Fabric qty used 945 @ 40'. Plies: "
                     "13,14,12,12,19,18,12 on stacks 1-7 with subtotal '100' written below stack 7; superscripts 'L², "
                     "XL²' on row 1 (mark 4). An arrow runs from row 8 down to row 10: stack 7's roll (137) continues, "
                     "row 10 = 13 plies; row 11 = 158 / 37 plies, annotated 'XXL²' (written 'xL²'); subtotal '50' "
                     "below. 100x4 + 50x2 = 500 = pcs. 'NT 945' highlighted in row 13. Row 17 (highlighted label 'Cut "
                     "old accumulated interlining' / '1 pack(?)' on row 18) = 43 / 20 plies, sizes 'L¹⁰, XL¹⁰, 2XL⁵' — "
                     'this is interlining cut from old accumulated stock, NOT part of the 945 yd (Cost69F lists 43 @ '
                     '27, code YS/W-SST-60 = Mill 183 white, in the inventory map); excluded from w. Row 21 note: '
                     '\'Fusible interlining, white / fabric width 44"\'. A navy fabric swatch is stapled over rows 5-8 '
                     'of the 5th column. Leftover fabric blank (0); Total / Total plies blank (150 = written subtotals '
                     '100 + 50). No. 47470: first digit partly covered by the blue PD mark; book 950 range 47451-47500 '
                     "is consistent. Table: 'Customer 011 shirt, denim blue'. Product code written 'SAMBE/DB3-SNT-44' "
                     "(trailing stroke looks like '440'); confirmed in PO.xlsx and inventory map.",
            'reconciles': False,
            'recon_diff': -1.0,
            'unit': 'yd'}],
 'issues': ['Cutting order does not reconcile: stacks 95+102+89+88+138+137+137+158 = 944 yd vs NT 945 (diff -1.0). '
            'Suspicious: stack 2 (102 vs 103) and stack 4 (overwritten 88, 89 would reconcile). NT 945 is the PO '
            'quantity, so a 1-yd real gap is also possible.',
            "Job name / customer: job form and job order write a Kh-like first letter ('Customer 011'); cutting order, "
            'PO.xlsx and Cost69F say Customer 011. Recorded Customer 011.',
            "Embroidery supplier: the user's hint 'Supplier 24-like' does not match; handwriting reads 'Supplier 13' "
            "(job form) / 'Supplier 13' (top note), = Supplier 13 from the supplier list, confirmed by Cost69F "
            '(print/heat-transfer/embroidery supplier = Supplier 13, embroidery cost 12).',
            "Labour above cutting order is written 'Ab' -> read as 45 (matches Cost69F labour 45); without that "
            'cross-check it could be read 46.',
            "Fabric: job form and job order say 'TC' / 'TC fabric, denim blue', but PO 19352 and the code are SAMBE "
            '(Sambe) navy from SNT.',
            'Size L: cutting order reads 46x30 while the job order says 44x30 (XL is 46x31 on both); likely a slip on '
            'the cutting order.',
            'Units on the cutting order are yards, not kg (column printed kg).',
            'Row 17 (43 yd / 20 plies, L10 XL10 2XL5) is interlining from old stock (YS/W-SST-60 per Cost69F); '
            'excluded from w and NT check.',
            'Job-order sizes are partly cut off at the right page edge (44x3?, 46x3?, 48x3?) — completed from the '
            'cutting order.',
            "Print design line on the job order: last word after 'back' unreadable.",
            'mark is None because two markers were used (4/ply for L+XL, 2/ply for XXL); see mark_detail.']}
