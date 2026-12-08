"""Monthly forward test. Only anonymous aggregate metrics leave this module.

Each test month is priced from earlier months only (January is warm-up). Three methods are compared on the
same orders:
  model       the bottom-up cost model in pricing.recommend (cost ÷ (1 − comparable margin))
  baseline    median selling price of earlier jobs of the same garment type (else all earlier jobs)
  comparable  weighted median price of the 12 most similar earlier jobs, as ranked by pricing.recommend.
              This is the stronger baseline: it asks whether the cost model adds anything beyond
              "charge what similar jobs were charged".

V2 adds tail error (P75 and P90), direction (share of quotes under the recorded price and median signed error),
the paired win rate, and order-level bootstrap 95% intervals for the gap between the model and each baseline.
"""
import json
import random
from statistics import median
import pricing

BOOT = 2000
SEED = 15071


def _q(xs, q):
    """Linear-interpolated quantile of a non-empty list."""
    xs = sorted(xs)
    pos = (len(xs) - 1) * q
    lo, hi = int(pos), min(int(pos) + 1, len(xs) - 1)
    return xs[lo] + (xs[hi] - xs[lo]) * (pos - lo)


def summarize(signed):
    """signed: list of (quote − recorded) ÷ recorded. Keys from V1 are kept unchanged."""
    n = len(signed)
    if not n:
        return dict(n=0, median=None, within10=None, within20=None, p75=None, p90=None, under=None, bias=None)
    errors = [abs(e) for e in signed]
    return dict(n=n, median=median(errors),
                within10=sum(e <= .10 for e in errors) / n,
                within20=sum(e <= .20 for e in errors) / n,
                p75=_q(errors, .75), p90=_q(errors, .90),
                under=sum(e < 0 for e in signed) / n,          # quotes below the recorded price
                bias=median(signed))                            # negative = tends to quote low


def paired(a, b, boot=BOOT, seed=SEED):
    """Compare method a with method b on the same orders (signed errors). Positive gap = a is more accurate."""
    n = len(a)
    if not n or n != len(b):
        return None
    ea, eb = [abs(x) for x in a], [abs(x) for x in b]
    gap = median(eb) - median(ea)
    rel = gap / median(eb) if median(eb) else None
    rng, gaps, rels = random.Random(seed), [], []
    for _ in range(boot):
        idx = [rng.randrange(n) for _ in range(n)]
        mb = median(eb[i] for i in idx)
        g = mb - median(ea[i] for i in idx)
        gaps.append(g)
        if mb:
            rels.append(g / mb)
    return dict(n=n, gap_pp=gap, gap_ci=[_q(gaps, .025), _q(gaps, .975)],
                relative=rel, relative_ci=[_q(rels, .025), _q(rels, .975)] if rels else None,
                win_rate=sum(x < y for x, y in zip(ea, eb)) / n,
                tie_rate=sum(x == y for x, y in zip(ea, eb)) / n)


def evaluate(rows=None, boot=BOOT):
    rows = pricing.jobs() if rows is None else rows
    months = sorted({j["month"] for j in rows if j.get("month")})
    res = {k: [] for k in ("model", "baseline", "comparable", "cost")}
    groups, periods = {}, []
    eligible, skipped = 0, 0
    for month in months[1:]:
        pool = [j for j in rows if j.get("month") and j["month"] < month]
        before = len(res["model"])
        for j in rows:
            if j.get("month") != month or not j["garment_type"] or not j["order_qty"]:
                continue
            eligible += 1
            r = pricing.recommend(code=j["main_code"], qty=j["order_qty"], garment=j["garment_type"],
                                  sleeve=j["sleeve"], decoration=j["decoration"], customer=j["customer"],
                                  prior_jobs=pool)
            if not r.get("price"):
                skipped += 1
                continue
            peers = [k for k in pool if k["garment_type"] == j["garment_type"]] or pool
            naive = median(k["price"] for k in peers)
            comp = r.get("comparable_price") or naive
            p, c = j["price"], j["total_cost"]
            res["model"].append((r["price"] - p) / p)
            res["baseline"].append((naive - p) / p)
            res["comparable"].append((comp - p) / p)
            res["cost"].append((r["cost"] - c) / c)
            groups.setdefault(j["garment_type"], []).append(len(res["model"]) - 1)
        periods.append(dict(month=month, train=len(pool),
                            model=summarize(res["model"][before:]),
                            baseline=summarize(res["baseline"][before:]),
                            comparable=summarize(res["comparable"][before:])))
    pick = lambda key, idx: [res[key][i] for i in idx]
    # Garment groups with at least 20 test orders, labelled by rank so no product names leave this module.
    big = sorted(((len(v), v) for v in groups.values() if len(v) >= 20), key=lambda x: -x[0])
    segments = [dict(segment=f"Garment group {i + 1}", model=summarize(pick("model", v)),
                     baseline=summarize(pick("baseline", v))) for i, (_, v) in enumerate(big)]
    return dict(version=2, total=len(rows), warmup=months[0] if months else None, eligible=eligible, skipped=skipped,
                model=summarize(res["model"]), baseline=summarize(res["baseline"]),
                comparable=summarize(res["comparable"]), cost=summarize(res["cost"]),
                vs_baseline=paired(res["model"], res["baseline"], boot),
                vs_comparable=paired(res["model"], res["comparable"], boot),
                periods=periods, segments=segments)


if __name__ == "__main__":
    print(json.dumps(evaluate(), indent=2))
