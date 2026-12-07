"""Rebuild the queue before release. Acknowledgements bind to one exact snapshot."""
import hashlib
import json
import config
import pdmodel
import review_queue


def inspect(queue, orders):
    pending = sum(i.get("status") != "done" for i in queue["items"])
    notes = []
    tol = config.load_settings("policy").get("reconcile_tolerance_kg", .005)
    for order in orders:
        for page in order["pages"]:
            label = f"{order['pd']} / {pdmodel.cut_no(page)}"
            gap = pdmodel.recon(page)
            if abs(gap) >= tol:
                notes.append(f"{label} • net weight differs by {gap:+.2f} {page.get('unit') or 'kg'}")
            plies, mark, pcs = page.get("plies_total"), page.get("mark"), page.get("pcs")
            if plies and mark and plies * mark != pcs:
                notes.append(f"{label} • {plies} plies × {mark} marks differs from {pcs} pieces")
            elif mark and pcs and pcs % mark:
                notes.append(f"{label} • {pcs} pieces is not divisible by {mark} marks")
    snapshot = json.dumps([notes, orders], default=str, ensure_ascii=False)
    return dict(pending=pending, notes=notes, token=hashlib.sha256(snapshot.encode()).hexdigest() if notes else "")


def preflight():
    q = review_queue.build()
    orders = pdmodel.load_all()
    if len(orders) != 1 + len(config.transcript_files()) or not q["sheets"]:
        raise ValueError("A transcription failed to load or has no usable sheets. Check input files.")
    return inspect(q, orders)


def problem(check, token):
    if check["pending"]:
        return f"Review {check['pending']} remaining fields, including skipped items, before export."
    if check["notes"] and check["token"] != token:
        return "Review the source differences and confirm this specific export in the Review tab."
    return ""
