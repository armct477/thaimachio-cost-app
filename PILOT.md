# Pilot plan for the factory owner

**Decision.** Keep the owner responsible for pricing and release. Run the assisted process alongside the existing workbook for one order cycle. The cutting team keeps its paper process. A reviewer checks discrepancies. The owner signs off on the comparison and holds rollout if material errors escape review.

## Matched test

1. Reserve previously unseen orders with permission. Exclude examples used for prompt tuning, labels or demonstrations. Have a second person check each order and unit cost against the source. Freeze the reference before the test. Use anonymous IDs.
2. Use the same orders for manual Excel entry, a single vision-model pass without tools, and the full agent. Keep model and inputs fixed across AI runs. Rotate the order of the three methods and keep earlier answers hidden. Freeze corrections between trials so one run cannot teach the next. Record failures and missing fields.
3. Copy Pilot-template.csv to Demo/pilot.csv. Repeat the three rows per order. Use the same field list for every method. Count all expected fields including omissions. Treat PO, fabric code and pieces as exact matches. Agree on weight rounding before scoring. Count correct fields before and after review and any remaining incorrect critical fields. Time human work separately from elapsed time. Record actual API charges in THB, and true and final COGS on the same basis. Do not substitute estimates for missing measurements.
4. Run `python Pipeline/score_pilot.py Demo/pilot.csv`. Report denominators, failed orders, first and final accuracy, missed critical fields, median absolute percentage COGS error and mean time and charges. Do not omit failures silently. If no COGS is produced, report that failure separately and score only complete matched triples, disclosing coverage.
5. In Impact enter measured monthly volume, minutes, labor cost and AI charges. Net capacity value = hours released × hourly labor cost − AI usage − recurring overhead. Account separately for setup and training.

## Two-minute walkthrough

- 0–20 seconds. Show a synthetic cutting sheet and explain the owner's current retyping burden.
- 20–60 seconds. Show a correct reading and two offsetting errors. Synthetic example: 15.5 + 14.5 and 16.5 + 13.5 both total 30. A low-confidence reading still goes to review. High-confidence offsetting errors can still escape.
- 60–85 seconds. Show the operator resolving an exception and the workbook output. Keep screenshots free of actual customer identifiers and amounts.
- 85–110 seconds. Show Impact and compare the two pricing methods. Explain why the owner should check supplier costs.
- 110–120 seconds. Ask for a supervised pilot. Give measured time savings only when available.

## Reproduction notes

The earlier-month benchmark computes pooled absolute percentage errors on valid positive-price, positive-cost jobs with garment type and quantity. January is warm-up. The baseline uses earlier same-garment median price or the earlier overall median. The model uses the latest previous month's median for the fabric code where available, otherwise comparable fabric costs. It never looks up a current PO for this benchmark. September has only three test orders. Month is a proxy for the actual quote date. This retrospective test does not measure profit lift or scan-to-Excel accuracy.

The Pricing tab retains a separate leave-one-out diagnostic that can use a held-out order's recorded fabric price. Use the Impact tab for the forward comparison. The original operations notes describe the earlier release. Current review thresholds and export controls are documented in README.md.
