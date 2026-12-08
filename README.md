# Thai Machio | From paper to profit

A local costing assistant for a garment factory. The operator checks uncertain handwriting before producing cost sheets. The owner can compare quotes with past orders and ask questions about costs. All quotes require a human decision.

## Run

Use Python 3.11+ in a fresh environment. From the project folder run:

```sh
python -m pip install -r requirements.txt
python Pipeline/app.py
```

Open http://127.0.0.1:8765. Review and Impact can be explored without sending documents. For AI features configure **Ask → AI settings** with your own authorized account. Finalize requires Windows and desktop Excel. Use a fresh folder with DEMO_MODE present. The included business records are shared with the company's permission; customer, staff and supplier names are pseudonyms. Never commit real names or scans (the privacy check blocks them). Scans and questions can go to an external model. Use only authorized or synthetic inputs. See [original setup and privacy notes](OPERATIONS.md).

## Architecture

```
Inbox/*.pdf ──► reader.py (Claude agent: view_region · check_sheet · lookup_code · lookup_po · submit_transcription)
                        │
                        ▼
               Pipeline/pdin/pd_<scan>.py ──► pdmodel.py ──► review_queue.py ──► Review tab (operator resolves exceptions)
                                                  │                                   │ answers.py → confirmations = few-shot examples
                                                  ▼
             finalize.py: build_multi.py → Excel lookup → audit_multi.py → PDF export ──► Output/ workbook + cost sheets
                                                  │
                                          history.py → Data/history.db ──► pricing.py (Pricing) · chat.py (Ask agent) · evaluation.py (Impact)
```

## Workflow

- **Review** · Place approved PDFs in Inbox. Claude inspects crops, looks up material and PO codes, checks totals and proposes a transcription. The operator resolves exceptions. Confirmations feed later examples. Weight readings below 0.85 require review even when sums match. This heuristic is adjustable via auto_accept.minimum_confidence in policy.json.
- **Finalize** · Rebuild the queue, resolve pending and skipped fields, then inspect any remaining weight and piece discrepancies against the originals. Acknowledgment applies to one snapshot. Python and Excel compute the workbook. A separate audit compares it to the transcription before PDF export.
- **Pricing and Ask** · SQLite supports comparable-job estimates and read-only analysis. Inspect match strength, supplier quotes and the 10% fabric-cost stress scenario before approving a price.
- **Impact** · Compare monthly price errors. Enter measured times and operating costs to estimate the value of freed staff time.

## Evidence and limits

Run `python Pipeline/evaluation.py` and `python Pipeline/test_project2.py`. With the bundled snapshot, January seeded 63 orders. Across 319 later orders, median absolute price error was **17.3%** versus **27.1%** for the garment median. **42.6%** missed by over 20%. Unit cost error was **14.3%** at the median. Only prior months supplied comparables and material prices. The live tool can use current purchase orders. Recorded prices do not establish optimal pricing. The V2 metrics (`Evidence/benchmark_v2.json`) add a stronger baseline: the weighted median price of the 12 most similar earlier jobs scored **15.6%**, statistically tied with the model (paired gap −1.7 pp, 95% CI −4.8 to +2.2). The model quoted below the recorded price on **64%** of orders and its P90 error was **54%**, so the owner approves every quote.

Start in parallel with Excel. Offline demo: open `docs/Project2_Demo_V2.html` in Chrome. Use [the pilot protocol](PILOT.md) to measure transcription quality, exceptions and operator time before expanding use. Workbook checks alone cannot establish handwriting accuracy.
