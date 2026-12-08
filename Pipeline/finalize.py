"""Finalize: rebuild the workbook from the current data + Settings, check it, export the cost-sheet PDFs, archive the
previous workbook, put the new one in place (or keep it beside the old one if Excel has it open), move fully reviewed
scans from Inbox/ to Processed/, and refresh the review queue. Prints a log; exit code 0 = success."""
import sys, io, os, shutil, subprocess, datetime, glob, json, re
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import config

PY = sys.executable
PS = ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File"]


def log(msg):
    print(f"[{datetime.datetime.now():%H:%M:%S}] {msg}", flush=True)


def run(cmd, timeout=900):
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)
    return r.returncode, (r.stdout or "") + (r.stderr or "")


def main():
    import export_check
    check = export_check.preflight()
    problem = export_check.problem(check, sys.argv[1] if len(sys.argv) > 1 else "")
    if problem:
        log("EXPORT HELD: " + problem)
        return 1
    if check["notes"]:
        log(f"Operator acknowledged {len(check['notes'])} source differences for this export.")
    ts = datetime.datetime.now().strftime("%Y-%m-%d %H%M")
    new = os.path.join(config.WORK, f"build {ts}.xlsx")
    side = os.path.join(config.WORK, "sidecar.json")
    log("Building the workbook from all transcriptions and your confirmations…")
    code, out = run([PY, "-I", os.path.join(config.PIPELINE, "build_multi.py"), new, side])
    if code:
        log("BUILD FAILED:\n" + out); return 1
    log(out.strip().splitlines()[0] if out.strip() else "built")
    try:
        left = json.load(io.open(side, encoding="utf-8")).get("untranslated") or []
    except Exception:
        left = []
    if left:
        log(f"⚠ {len(left)} Thai text(s) have no English yet (add them to Settings\\english.json): " + " | ".join(left[:8]))
    log("Adding PO.xlsx fabric prices in Excel…")
    code, out = run(PS + [os.path.join(config.PIPELINE, "add_lookup_multi.ps1"), "-Target", new, "-Folder", config.REFERENCE,
                          "-Sidecar", side])
    errs = re.findall(r"Formula errors: (\d+)", out)
    if code or not errs or int(errs[-1]):
        log("LOOKUP STEP FAILED or formula errors:\n" + out[-2000:]); return 1
    log("Lookups added, 0 formula errors.")
    log("Auditing (independent recomputation)…")
    code, out = run([PY, "-I", os.path.join(config.PIPELINE, "audit_multi.py"), new])
    m = re.search(r"PASSED (\d+) checks.*?WORKBOOK ISSUES (\d+)", out, re.S)
    if code or not m or int(m.group(2)):
        log("AUDIT FAILED:\n" + out[-3000:]); return 1
    log(f"Audit: {m.group(1)} checks passed, 0 workbook issues.")
    flags = re.findall(r"^\s+\* (.+)$", out, re.M)
    if flags:
        log(f"{len(flags)} data notes (shown on the sheets): " + "; ".join(flags[:6]) + (" …" if len(flags) > 6 else ""))
    log("Exporting cost-sheet PDFs…")
    code, out = run(PS + [os.path.join(config.PIPELINE, "export_cost.ps1"), "-Target", new, "-OutDir", config.OUTPUT,
                          "-Scratch", config.WORK])
    for line in out.splitlines():
        if line.startswith("Cost "):
            log("  " + line.split(" -> ")[0] + f" → Output\\Cost Sheets {line.split(':')[0][5:]}.pdf")
    cur = config.CURRENT_WORKBOOK
    if os.path.exists(cur):
        arch = os.path.join(config.ARCHIVE, f"Thaimachio Cost Workbook {ts}.xlsx")
        shutil.copy2(cur, arch)
        log(f"Previous workbook archived → Output\\Archive\\{os.path.basename(arch)}")
    try:
        shutil.copy2(new, cur + ".tmp")
        os.replace(cur + ".tmp", cur)
        log("✓ Output\\Thaimachio Cost Workbook.xlsx updated.")
    except PermissionError:
        alt = os.path.join(config.OUTPUT, f"Thaimachio Cost Workbook (updated {ts}).xlsx")
        shutil.copy2(new, alt)
        try:
            os.remove(cur + ".tmp")
        except OSError:
            pass
        log(f"⚠ The workbook is open in Excel, so the update was saved as Output\\{os.path.basename(alt)}. "
            "Close Excel and press Finalize again to make it the current workbook.")
    # move fully reviewed scans out of the Inbox
    q = json.load(io.open(config.QUEUE_FILE, encoding="utf-8-sig")) if os.path.exists(config.QUEUE_FILE) else {"items": []}
    pending_src = {i["src"] for i in q["items"] if i.get("status") != "done"}
    done_src = set()
    for f in config.transcript_files():
        done_src.add(os.path.basename(f)[3:-3] + ".pdf")
    for f in glob.glob(os.path.join(config.INBOX, "*.pdf")):
        name = os.path.basename(f)
        if name in done_src and name not in pending_src:
            shutil.move(f, os.path.join(config.PROCESSED, name))
            log(f"Scan filed: Inbox → Processed\\{name}")
    left = [os.path.basename(f) for f in glob.glob(os.path.join(config.INBOX, "*.pdf"))]
    if left:
        log(f"{len(left)} scan(s) still in the Inbox (not processed yet or still under review): {', '.join(left)}")
    import review_queue
    qn = review_queue.build()
    log(f"Review queue refreshed: {sum(1 for i in qn['items'] if i['status'] != 'done')} item(s) waiting.")
    try:
        import history, pricing
        h = history.build()
        pricing.reset()
        pricing.backtest(force=True)
        log(f"History database refreshed for Pricing / Ask ({h['jobs']} past jobs).")
    except Exception as e:
        log(f"⚠ History database not refreshed: {e}")
    log("Finalize complete.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
