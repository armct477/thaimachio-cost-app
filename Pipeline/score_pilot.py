"""Score matched, independently checked orders from a local CSV. Never prints individual orders."""
import csv, json, math, sys
from statistics import median

METHODS = ("manual","vision","agent")
FIELDS = ("order_id","method","fields","correct_first","correct_final","missed_critical",
          "human_minutes","elapsed_minutes","api_thb","true_cogs","final_cogs")


def score(records):
    groups = {}
    for r in records:
        key, method = r["order_id"].strip(), r["method"].strip()
        if not key or method not in METHODS or method in groups.setdefault(key, {}):
            raise ValueError("Use one row per order and method.")
        v = {f:float(r[f]) for f in FIELDS[2:]}
        if any(not math.isfinite(x) or x < 0 for x in v.values()) or any(not v[f].is_integer() for f in FIELDS[2:6]):
            raise ValueError("Counts must be whole. All measures must be finite and nonnegative.")
        if not v["true_cogs"] or not v["fields"] or max(v["correct_first"], v["correct_final"]) > v["fields"] or v["missed_critical"] > v["fields"]-v["correct_final"]:
            raise ValueError("Invalid field counts or reference cost.")
        groups[key][method] = v
    if not groups or any(len(g)!=3 or len({(v["fields"],v["true_cogs"]) for v in g.values()})!=1 for g in groups.values()):
        raise ValueError("Each order needs all three methods with the same field count and reference cost.")
    result = {}
    for m in METHODS:
        rows = [g[m] for g in groups.values()]
        def total(f):
            return sum(r[f] for r in rows)
        result[m] = dict(orders=len(rows),fields=int(total("fields")),first_accuracy=total("correct_first")/total("fields"),
                         final_accuracy=total("correct_final")/total("fields"),missed_critical=int(total("missed_critical")),
                         median_abs_cogs_error=median(abs(r["final_cogs"]/r["true_cogs"]-1) for r in rows),
                         **{"mean_"+f: total(f)/len(rows) for f in ("human_minutes","elapsed_minutes","api_thb")})
    return result


if __name__=="__main__":
    with open(sys.argv[1], encoding="utf-8-sig", newline="") as file:
        print(json.dumps(score(csv.DictReader(file)),indent=2))
