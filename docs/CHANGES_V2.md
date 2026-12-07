# V2.1 changes (7 December 2026)

This revision tightens the evidence and makes the demo clearer about which data is real. Nothing in the live app's interface changed.

## Demo (Project2_Demo_V2.html)

- Each screen now carries a label: **Simulated** (Review), **Illustrative cost-plus** (Pricing), **Historical data** (Impact chart) and **Scenario** (calculator). The footer notes are still there, but the labels sit next to the titles where viewers will see them.
- Impact shows the 36% relative reduction and the ±20% hit rate for both methods (57.4% vs 37.9%), not only the medians.
- Months with fewer than 20 test orders (August n=13, September n=3) are faded and labelled with their n. September's 50.6% baseline error no longer reads like a trend.
- The finding says the model beat the baseline in every month with at least 20 orders (February–July).
- The calculator shows a break-even figure: how many minutes per order the assisted process must save before AI and overhead costs are covered. The example gives 3.7 minutes. This is the figure to check against the factory pilot.
- The "How we tested" panel lists what has not been reported yet.
- `Engineering/test_demo.cjs` covers all of the above. Run `node Engineering/test_demo.cjs Project2_Demo_V2.html`.

## Evaluation (Engineering/Source/evaluation.py, Engineering/Project2_V2_evaluation.patch)

The headline numbers in `Evidence/benchmark.json` are unchanged. They come from the V1 script. V2 adds the following to the same forward test:

| Addition | Question it answers |
| --- | --- |
| P75 and P90 absolute error | How bad are the worst quotes? A median of 17% can hide a long tail. |
| `under` and `bias` | Does the model tend to quote low? Under-quoting costs margin. Over-quoting loses the order. |
| Comparable-jobs baseline | Does the bottom-up cost model beat simply using the weighted median price of the 12 most similar earlier jobs? The garment-type median is a weak baseline. |
| Paired gap with a bootstrap 95% interval and win rate | Is the 36% reduction robust? How often does the model beat the baseline on the same order? |
| Garment segments (n ≥ 20, anonymised) | Is the gain driven by one product type? |
| `skipped` count | How many eligible orders got no model price, so coverage is disclosed? |

V1 keys (`n`, `median`, `within10`, `within20`) are unchanged, so the demo and older readers keep working. Order-level errors still never leave the module.

**Action for Arm or whoever holds the authorized database:** apply `Project2.patch`, then `Project2_V2_evaluation.patch`, and run

~~~sh
python Pipeline/test_evaluation_v2.py
python Pipeline/evaluation.py > benchmark_v2.json
~~~

Share `benchmark_v2.json`. It contains aggregates only. Before the 8 December submission, replace the "Not yet reported" list in the demo with the real P90, under-quote share and confidence interval. If the comparable-jobs baseline comes close to the model, say so: the honest claim then becomes that the model adds transparency about cost, not only accuracy.

## Suggested team message

> Hey team, I've uploaded V2.1 of the demo and handover. It builds on Arm's app with a forward pricing test, stricter review and export checks, a fabric-cost scenario and an impact calculator.
>
> On 319 historical orders priced only from earlier months, the model's median price error was 17.3% against 27.1% for the same-garment median price, a 36% relative reduction. It won in every month with at least 20 orders. 57% of quotes landed within ±20% of the recorded price, compared with 38% for the baseline. That still leaves 43% outside, so the owner keeps approving every quote.
>
> The demo opens in Chrome with no installation. Review and Pricing are labelled as simulated or illustrative. Impact shows the real historical results. Time savings are a scenario: the example only breaks even if the assisted process saves at least about 4 minutes per order.
>
> Two things are open. (1) @Arm, could you run the V2 evaluation patch on the database? It adds tail error, under-quoting share, a confidence interval and a stronger comparable-jobs baseline. (2) We still need a timed side-by-side run with the factory before we claim any time savings.
