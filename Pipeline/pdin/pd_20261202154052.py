"""Transcription of one scanned PD package — anonymised (names replaced by pseudonyms). Schema: CONVENTIONS.md."""
PD = {'pd': 'PD69-8/4',
 'source_pdf': '20261202154052.pdf',
 'job': {'customer': 'Customer 011',
         'sales': 'Sales C / Sales D',
         'job_name': 'Customer 011',
         'work_order': '309/15418',
         'order_qty': 300,
         'fabric_text': 'DryTech',
         'fabric_po': None,
         'selling_price': 180,
         'print_supplier': None,
         'print_price': None,
         'emb_supplier': 'Supplier 13',
         'emb_price': 15,
         'due_date': (14, 8, 2569),
         'sizes_ordered': [('L', '42x28', 50), ('XL', '44x29', 150), ('XXL', '46x30', 100)],
         'notes': 'Job detail form: collar+sleeve = SP (ticked), PO.NO. 19397/69 (collar/sleeve PO, not found in '
                  "PO.xlsx); fabric-row PO.NO. holds a handwritten Thai word (illegible, looks like a 'use stock'-type "
                  'remark) - no numeric fabric PO. Job order: book no. 309 number 15418, date 30-7-69, shirt style '
                  "'polo, plain (uncuffed) sleeves', design (print crossed out) embroidery 'left chest+back, same as "
                  "before', buttons '2, black', collar 'black', sleeves 'plain', pocket '-'. Printed size-chart label: "
                  "'Yellow polo shirt, short plain sleeves / Dry-tex fabric, yellow, Mill 181, embroidery left "
                  "chest+back Supplier 13'. '8/4' written above job order (PD number)."},
 'top_notes': {'labour': 18,
               'sell': 180,
               'supplier_name': 'Supplier 13',
               'supplier_price': 15,
               'totals': {'ต้นทุนปก': 2260.5, 'ต้นทุนกระดุม': 97.22},
               'raw': "p1: 'Supplier 13 15' above the Thai Machio logo; '18' above cutting order; 'sell 180' on the "
                      "date row; 'collar 2260.50 buttons 97.22' under book no./number (order totals)."},
 'packing': [],
 'pages': [{'p': 1,
            'date': (5, 8, 2569),
            'name': 'Customer 011',
            'amount': '300 pcs',
            'work_order': '309/15418',
            'type': 'Polo shirt, short plain sleeves, yellow',
            'detail': 'Front embroidery x2, back embroidery; *incl. neck tape (highlighted)',
            'book': '951',
            'no': '47507',
            'code': 'DRY/Y-WAT-72',
            'mark': 6,
            'nt': 79.22,
            'left': 9.78,
            'pcs': 306,
            'cumulative': 306,
            'w': [22.0, 22.3, 22.3, 22.4],
            'plies': [15, 14, 14, 8],
            'extra': {},
            'plies_total': None,
            'sizes': [('42x28', 51, 'L'), ('44x29', 153, 'XL'), ('46x30', 102, 'XXL')],
            'stack_conf': {3: (0.93, '22.3 written over darker earlier digits; 22.3 reconciles exactly')},
            'nt_conf': 0.98,
            'notes': 'Weights written to 1 decimal (22, 22.3, 22.3, 22.4). The stack 7 row label is overwritten with '
                     "'Leftover fabric' and holds 9.78 with an arrow to the NT row; the bottom leftover fabric line is "
                     "blank - 9.78 taken as left. NT written in the stack 9 row ('NT 79.22', highlighted). Mark ratio "
                     "'L1, XL3, 2XL2' beside stack 1. Fabric type: 'Dry-tech fabric, yellow / Mill 07, fabric width "
                     '72"\'. Table: \'Customer 011 polo, yellow\'. Code DRY/Y-WAT-72 confirmed in inventory map '
                     '(Master col D).',
            'reconciles': True,
            'recon_diff': 0.0,
            'unit': 'kg'}],
 'issues': ["Fabric PO.NO. on job detail form is a handwritten Thai word, not a number (looks like a 'from stock' "
            'remark) -> fabric_po = None.',
            'PO 19397/69 (collar+sleeve row, supplier SP) is not in PO.xlsx tab 69 (or any tab); it is the '
            'collar/sleeve PO, not the fabric PO.',
            "Mark field on the cutting order is blank; mark = 6 inferred from 'L1, XL3, 2XL2' note and pcs 306 / plies "
            '51.',
            'Leftover 9.78 is written in the stack 7 row (label overwritten as leftover fabric), not on the leftover '
            'fabric line; sum 89.00 - 9.78 = 79.22 = NT.',
            'Cut 306 pcs vs order 300 (sizes cut 51/153/102 vs ordered 50/150/100).',
            "PD mark: '8/4' (slash drawn almost vertical on page 2, could be misread as 8/14); page 1 blue marker "
            'reads PD69-8/4.',
            'no. 47507 partly covered by the blue PD mark; consistent with book 951 (47501-47550).']}
