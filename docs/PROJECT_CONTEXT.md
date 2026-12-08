# Project context

## The decision

At a family-run garment manufacturer in Thailand, the cutting team records fabric weights, leftovers and piece counts on paper. The owner manually transfers these into Excel, calculates cost of goods sold (COGS) per production order, and draws on previous jobs when quoting new work. The operational question is which readings need his attention. The commercial question is whether the proposed unit price protects the intended gross margin.

The owner is the decision-maker. A production reviewer checks the source documents. Staff can keep their current paper workflow and Excel outputs during a pilot.

## What the team built

Arm’s application combines three tasks. Review transcribes and checks handwritten records. Pricing uses historical jobs to estimate costs and selling prices. Ask uses model-selected tools to query SQLite, produce charts or CSV, and request a pricing recommendation. The owner approves quotes.

Jason’s extension adds an earlier-months-only pricing benchmark, protected export, low-confidence review rules, a fabric-cost stress scenario, an operating-value calculator and a matched pilot protocol. The standalone V2 demo presents the review, pricing and impact story without exposing a real order. It does not run Ask, Claude, Excel COM or the production pipeline.

## How the live application works

1. Put an authorized PDF in Inbox. The vision agent examines each page and can zoom into ambiguous regions using view_region. It checks arithmetic with check_sheet and consults material and purchase-order records via lookup_code and lookup_po.
2. submit_transcription validates the proposed record. The agent can retry ambiguous entries. The review queue shows uncertain fields and a crop where a scan is available. Confirmed answers can become examples for later readings, so held-out test orders must be isolated from these examples.
3. Check that summed stack weights less leftovers equal net weight. Compare plies × marker count with pieces where available. Low-confidence weights below the default 0.85 threshold remain reviewable even when totals match. This threshold is a heuristic. Confidence scores have not been calibrated.
4. Finalize rebuilds the queue and holds pending or skipped fields. Remaining weight and piece discrepancies require confirmation against that snapshot. Python and Excel build the workbook. An audit recomputes from the transcription before PDF export. A wrong transcription can still produce a consistent workbook.
5. The live pricing method ranks similar past orders by garment, sleeve, decoration, material, customer, quantity and recency. It combines material use and price with weighted estimates for other costs and margin. A supplier price can replace an estimate. The owner verifies inputs and approves the final quote.

## Evidence and interpretation

| Measure | Observed result | What it means |
| --- | --- | --- |
| Source reconciliation | 31 of 35 cutting sheets across 5 transcribed orders | Four sheets had weight differences. Arithmetic agreement cannot certify the handwriting. |
| Initial reading | 91% of 77 reviewed values, reported in the original README | A selected reviewed subset. This is not overall accuracy on unseen scans. |
| Workbook verification | 518 of 518 checks, reported in the original README | Spreadsheet consistency with transcribed records. |
| Forward price evaluation | 319 of 319 eligible later jobs scored | January’s 63 jobs supplied starting history. Each month from February through September used earlier months only. |
| Median absolute price error | 17.3% for the model and 27.1% for the baseline | The gap is 9.75 percentage points before rounding, about 36% relative to the baseline. This compares two methods, not versions of the app. |
| Within 10% of the recorded price | 34.8% vs 21.3% | Model first, baseline second. |
| Within 20% of the recorded price | 57.4% vs 37.9% | 42.6% of model estimates were outside this band. Retain owner approval. |
| Median absolute unit cost error | 14.3% | Historical cost estimation, separate from transcription quality. |

The baseline is the median selling price of earlier jobs of the same garment type, falling back to all earlier jobs. The forward model uses the latest earlier month's median observed price for the same fabric code when available, otherwise comparable material costs. The reported median pools individual order errors, not monthly medians. The denominator is the recorded positive price or unit cost. Order month approximates quote date. September contains just three test orders.

The original leave-one-out result of around 12% used an order’s own recorded fabric price when available and allowed later comparables. It answers a different question. The newer test gives a more realistic comparison under limited information. A historical selling price reflects negotiation and does not establish an optimal price or a realized profit increase.

## What the demo illustrates

**Review.** The simulated initial weights are 16.5 and 13.5 kg. The slip says 15.5 and 14.5 kg. Both pairs total 30 kg. The offline demo has a fixed answer key. A live operator must inspect the source and can still miss offsetting errors. The supplied 18-page PDF is a candidate input for an authorized pilot. It was not used to generate this sample or independently scored.

**Pricing.** The sample uses 30 kg for 150 pieces at THB 250/kg and THB 50/pc of other costs. Cost is THB 100/pc. A 20% gross margin requires 100 ÷ (1 − 0.20) = THB 125/pc. When fabric rises 10%, cost reaches THB 105/pc and margin at the old quote falls to 16%. Rounding the new quote up to the next THB 0.50 gives THB 131.50. This is an illustrative cost-plus calculation. It does not call the comparable-jobs model.

**Impact.** The chart is based on aggregate historical data. The calculator starts blank. The optional example assumes 150 orders per month, 20 manual minutes versus 3 assisted minutes, THB 120/hour, THB 4/order of AI costs and THB 500/month overhead. This gives 42.5 hours of capacity and THB 4,000 of potential monthly value. Neither is a measured factory result. Separate setup and training costs from monthly overhead.

## What remains

Run the three-method pilot in Evidence/PILOT.md with unseen, independently checked orders. Log missed critical fields, human time including corrections, elapsed time, model costs, final COGS error and failures. Include a real success and a real failure with permission. Run in parallel with Excel for one order cycle. The operator reviews exceptions, the owner signs off, and the team retains the existing workbook as fallback. No live scan-to-Excel run or factory time study was completed for this handover.

## Course requirements and source map

The supplied Project(1).pdf, pages 2–3, asks for a functioning end-to-end agent, justified design choices, successful and failed examples, evaluation against the existing process, managerial impact, risk and adoption. Deliverables for December 8 are a self-contained two-minute stakeholder video, a five-to-ten-slide stakeholder presentation, and a technical repository with code or workflow plus a one-page README covering architecture, setup and usage. The offline walkthrough supports the pitch. Use the authorized application to demonstrate actual tool calls and show the pilot evidence separately.

- Team application · https://github.com/armct477/thaimachio-cost-app · base fbff45c1229ffe8813ca2a9de677e157401978da
- Jason’s private contribution · https://github.com/jasonpipi/from-paper-to-profit · commit 19d8d87
- V2 demo and handover are included here. The GitHub snapshot predates this visual redesign.
- Source files supplied separately · Project(1).pdf and 20261130094225.pdf. Keep original production scans with the authorized owner. Never send real scans to a model provider without factory approval.
