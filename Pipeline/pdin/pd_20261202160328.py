"""Transcription of one scanned PD package — anonymised (names replaced by pseudonyms). Schema: CONVENTIONS.md."""
PD = {'pd': 'PD69-8/9',
 'source_pdf': '20261202160328.pdf',
 'job': {'customer': 'Customer 079',
         'sales': 'Sales D',
         'job_name': 'Customer 079',
         'work_order': '309/15425',
         'order_qty': 500,
         'fabric_text': 'Comb twill black + red (job order: comb twill 210-thread fabric, black panelled with red)',
         'fabric_po': 19402,
         'selling_price': 190,
         'print_supplier': 'Supplier 08',
         'print_price': 3,
         'emb_supplier': 'Supplier 03',
         'emb_price': 17,
         'due_date': (31, 8, 2569),
         'sizes_ordered': [('L', '42x27', 200), ('XL', '44x28', 100), ('XXL', '46x29', 100), ('3XL', '48x30', 100)],
         'notes': "Job detail form: embroidery/print (embroidery circled) 'Supplier 03 17 THB Supplier 08'; price '3 "
                  "THB' followed by a second PO '19401/69' (written like '14901/65'; PO.xlsx tab 69: 19401 = "
                  "TCCT/R64-KIM-58 red, Mill 34, 420 yd @ 55); PO.NO. 19402/69; selling price 190 THB; stock '-'; "
                  "buttons 'black, 9' (box ticked, no PO). Job order 309/15425 dated 5/8/69: shirt style work shirt; "
                  "print design 'back upper+lower (2 pieces)'; over drawing 'embroidery left chest, right chest + left "
                  "sleeve, 3 positions (Supplier 03)'; pocket 'welt(?) pockets 2 / patch pockets 2' (unclear); buttons "
                  "black; collar black; remarks '* pen holder on right sleeve'. Typed box: comb twill 210-thread "
                  'fabric, black panelled with red, L 42X27 200 / XL 44X28 100 / XXL 46X29 100 / 3XL 48X30 100 / total '
                  '500, deliver 31 Aug. Design image: QUARTZ (Total) shop shirt.'},
 'top_notes': {'labour': 50,
               'sell': 190,
               'supplier_name': 'Supplier 03',
               'supplier_price': 17,
               'print_supplier_name': 'Supplier 08',
               'print_supplier_price': 3,
               'totals': {'ต้นทุนกระดุม': 648.15},
               'raw': "Page 2 (cutting order 950/47472): above logo 'Supplier 03 17 Supplier 08 3'; above cutting "
                      "order '50'; on date row 'sell 190'; right of header 'buttons 648.15'. Page 3 (955/47721): no "
                      'top notes.'},
 'packing': [{'po': 19402,
              'code': 'TCCT/B-SNT-58',
              'swatch_weight': None,
              'page': 4,
              'doc': 'Temporary delivery note No. HS69-0805-04, date 05/08/69 (supplier letterhead cut off; PO.xlsx: '
                     'Mill 10)',
              'po_printed': 'A190402/69',
              'item': '4534 59/60" Black',
              'rolls_yd': [96, 98, 100, 104, 104, 105, 113, 125, 125, 125, 125, 125, 125, 125, 125, 125],
              'qty_yd': 1845.0,
              'unit_price': 54.0,
              'amount': 99630.0,
              'received': "Goods received 'Tha'(?) 5/8/69",
              'notes': "Two black fabric swatches taped above, no 'wt' (weight) written. Rolls sum 1845 = qty; 1845 x "
                       '54 = 99,630.'}],
 'pages': [{'p': 2,
            'section': 'black (black)',
            'unit': 'yd',
            'date': (6, 8, 2569),
            'name': 'Customer 079',
            'amount': '500 pcs',
            'work_order': '309/15425',
            'type': 'Work shirt, black, panelled red',
            'detail': 'Left front embroidery + right front embroidery + left sleeve embroidery, upper back print, '
                      'lower back print',
            'book': '950',
            'no': '47472',
            'code': 'TCCT/B-SNT-58',
            'mark': 5,
            'nt': 496,
            'left': 93,
            'pcs': 505,
            'cumulative': None,
            'w': [110, 116, 125, 125, 113],
            'plies': [23, 23, 26, 25, 4],
            'extra': {},
            'plies_total': 101,
            'sizes': [('42x27', 202, ''), ('44x28', 101, ''), ('46x29', 101, ''), ('48x30', 101, '')],
            'stack_conf': {},
            'nt_conf': 0.97,
            'notes': "Units are yards (kg crossed out). Code written in stack-8 row 'TCCT/B-SNT-58' and at bottom "
                     "'TCCT/B-SNT/58'; fabric type 'Comb twill 210-thread'. Leftover 'Left 93' written in stack-8 row, "
                     "'NT 496' in stack-10 row. Pieces cut / cumulative pieces cut fields blank; pcs 505 from size "
                     "table total (= 101 plies x 5). Table: 'Total work shirt, black with red panels'.",
            'reconciles': True,
            'recon_diff': 0.0},
           {'p': 2,
            'section': 'red (red)',
            'unit': 'yd',
            'date': (6, 8, 2569),
            'name': 'Customer 079',
            'amount': '500 pcs',
            'work_order': '309/15425',
            'type': 'Work shirt, black, panelled red',
            'detail': 'Left front embroidery + right front embroidery + left sleeve embroidery, upper back print, '
                      'lower back print',
            'book': '950',
            'no': '47472',
            'code': 'TCCT/R64-KIM-58',
            'mark': 10,
            'nt': 228,
            'left': 91,
            'pcs': 500,
            'cumulative': None,
            'w': {13: 14, 14: 23, 15: 10, 16: 28, 17: 116, 18: 128},
            'plies': {13: 3, 14: 5, 15: 2, 16: 6, 17: 26, 18: 8},
            'extra': {},
            'plies_total': 50,
            'sizes': [('42x27', 200, 'derived: mark L4 x 50 plies'),
                      ('44x28', 100, 'derived: XL2 x 50'),
                      ('46x29', 100, 'derived: XXL2 x 50'),
                      ('48x30', 100, 'derived: 3XL2 x 50')],
            'stack_conf': {},
            'nt_conf': 0.97,
            'notes': "Code written in stack-21 row; looks like 'TCCT/R64-KTM-58' with '4' partly under printed 'ply' - "
                     "read as TCCT/R64-KIM-58 (exists in inventory map and PO 19401/69). 'Left 91' in stack-21 row, "
                     "'NT 228' in stack-23 row. pcs not written; 500 = 50 plies x mark 10 = order qty.",
            'extra_components': [{'rows': '24-25',
                                  'label': 'Khlee(?) piping fabric(?) - text overwritten, unclear',
                                  'yd': 22,
                                  'plies': 20,
                                  'mark': 25,
                                  'pcs': 500,
                                  'note': '20 x 25 = 500 OK; fabric/code not stated; not included in NT'},
                                 {'rows': '27-28',
                                  'label': 'Fabric... white Toray(?) 180 threads (white trim fabric, text unclear)',
                                  'yd': 12,
                                  'plies': None,
                                  'mark': None,
                                  'pcs': 500,
                                  'note': "'12 yd... 500 pcs '; no code; not included in NT"}],
            'reconciles': True,
            'recon_diff': 0.0},
           {'p': 3,
            'section': 'repair (repair re-cut, red + black)',
            'unit': 'yd',
            'date': (26, 8, 2569),
            'name': 'Customer 079',
            'amount': 'Repair (re-cut)',
            'work_order': '309/15425',
            'type': 'Work shirt, black, panelled red',
            'detail': 'Left front embroidery 2, right front embroidery 2, left sleeve embroidery 2, back print',
            'book': '955',
            'no': '47721',
            'code': None,
            'mark': None,
            'nt': None,
            'left': 0,
            'pcs': 7,
            'cumulative': 7,
            'w': {1: 1, 21: 1},
            'extra': {},
            'plies_total': None,
            'sizes': [(None, 3, 'L (no numeric size written)'), (None, 1, 'XXL'), (None, 3, 'LLL/3XL')],
            'stack_conf': {},
            'nt_conf': 0.0,
            'notes': 'Repair cut of individual panels. Red 1 yd: L upper back=3, left front=3, right front=3, left '
                     'sleeve=3 pieces; XXL front (upper?)=1, left sleeve=1; 3XL upper right front=1, left sleeve=3. '
                     'Black 1 yd: L lower left front=3, lower right front=3, pocket(?)=6, (?) shirt=6. Product code '
                     'blank; fabric type \'TC 210-thread, red / (fabric width) 58"\', stack-27 row \'TC 210-thread, '
                     'black / (fabric width) 58"\'. Counted by \'cut red fabric scraps\'(?). Size table L3 XXL1 LLL3 = '
                     "7; pieces cut 7, cumulative 7. No NT / leftover written - nothing to reconcile. Table: 'Repair, "
                     "work shirt, Customer 079'.",
            'reconciles': None,
            'recon_diff': None}],
 'issues': ['Units: on both cutting orders the kg column is crossed out and replaced by yd - stack values, leftovers '
            'and NT are yards, not kg.',
            'Page 2 is ONE cutting order (950/47472) holding two fabrics: black TCCT/B-SNT-58 (NT 496) and red '
            'TCCT/R64-KIM-58 (NT 228); split into two entries.',
            "Red code reads like 'R64-KTM-58' / 'R6?' (digit under printed text); taken as TCCT/R64-KIM-58, confirmed "
            'by inventory map and PO 19401/69.',
            "Page 2 extra rows 24-28: two further components (22 yd x 20 plies x mark 25 = 500 pcs; and white '180 "
            "threads' fabric 12 yd for 500 pcs) - labels overwritten/unclear, no codes, not part of NT.",
            "Job name/customer second word unclear: read 'Khrot' (could be 'Khrop' or 'Crop'); PO.xlsx just says "
            "'Total'.",
            "Job form PO.NO. written '19902/69' but PO.xlsx tab 69 has 19402 (TCCT/B-SNT-58, Total, 4/8/69, 1820 yd @ "
            "54) and no 19902 - writer's 4 looks like 9; recorded 19402. A second PO '19401/69' (written like "
            '14901/65) is on the price line = red fabric TCCT/R64-KIM-58 @ 55.',
            "Job form work order written '309/15925'; job order and cutting orders say 309/15425 (same 4/9 handwriting "
            'issue).',
            "Delivery note prints P/O 'A190402/69' (extra 0) - interpreted as PO 19402. Delivered 1,845 yd vs PO.xlsx "
            'ordered 1,820 yd.',
            'Embroidery circled on job form; print supplier Supplier 08 price 3 is written but Print not circled '
            "(detail confirms back upper/lower printing). Price 3 THB read from price field ('3' + baht sign, could be "
            'misread as 37).',
            'Page 3 (repair) has no code, NT or leftover; sizes only as L/XXL/LLL labels.',
            'Page 2 pieces cut/cumulative pieces cut blank; pcs taken from size table (black 505) and plies x mark '
            '(red 500).',
            'Cutting-order numbers: 47472 and 47721 partly covered by the blue PD mark; consistent with book ranges '
            '(950 = 47451-47500, 955 = 47701-47750).']}
