"""Thaimachio Cost App — local web app (http://127.0.0.1:8765): Review, Pricing and Ask. Start with 'Start Review.bat'.
Standard library only (+ pymupdf/openpyxl/PIL already used by the pipeline).

Security (localhost only, single user): requests must come to Host 127.0.0.1/localhost:PORT (blocks DNS rebinding);
POSTs must be JSON from the app's own origin (blocks other websites from triggering actions); files are only served from
inside Review/ and scans only by plain file name."""
import sys, io, os, json, glob, re, threading, subprocess, webbrowser, datetime, mimetypes, urllib.parse, traceback
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import config, answers, labels

PORT = int(os.environ.get("TM_PORT", "8765"))
UI = os.path.join(config.PIPELINE, "ui")
PAGES = os.path.join(config.WORK, "pages")
os.makedirs(PAGES, exist_ok=True)
FIN = {"running": False, "log": [], "ok": None, "started": None}
READ = {"running": False, "log": [], "ok": None, "started": None}
LOCK = threading.Lock()          # queue / confirmations writes
JOBS = threading.Lock()          # starting Finalize / reading (only one at a time)
HOSTS = {f"127.0.0.1:{PORT}", f"localhost:{PORT}"}


def _start(state, target):
    """Start a background job unless one is running (checked and set under one lock — no double runs)."""
    with JOBS:
        if FIN["running"] or READ["running"]:
            return False
        state.update(running=True, log=[], ok=None, started=datetime.datetime.now().strftime("%H:%M:%S"))
    threading.Thread(target=target, daemon=True).start()
    return True


def read_thread():
    """In-app reading agent over the Inbox (reader.py), logging into READ for the page to poll."""
    try:
        import reader
        r = reader.process_inbox(emit=lambda m: READ["log"].append(str(m)), lock=LOCK)
        READ["ok"] = r["failed"] == 0
    except Exception as e:
        READ["log"].append(f"ERROR: {type(e).__name__}: {e}")
        READ["ok"] = False
    READ["running"] = False


def finalize_thread(token=""):
    try:
        proc = subprocess.Popen([sys.executable, "-I", os.path.join(config.PIPELINE, "finalize.py"), token], stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace", env=os.environ.copy())
        for line in proc.stdout:
            FIN["log"].append(line.rstrip())
        FIN["ok"] = proc.wait() == 0
    except Exception as e:
        FIN["log"].append(f"ERROR: {e}")
        FIN["ok"] = False
    FIN["running"] = False


def queue():
    if not os.path.exists(config.QUEUE_FILE):
        return {"items": [], "trusted_not_reviewed": 0, "sheets": 0, "sheets_reconciled": 0}
    return json.load(io.open(config.QUEUE_FILE, encoding="utf-8-sig"))


def state():
    q = queue()
    transcribed = {os.path.basename(f)[3:-3] for f in config.transcript_files()}
    held = {os.path.basename(f)[3:-3] for f in glob.glob(os.path.join(config.REVIEW, "held", "pd_*.py"))}
    inbox = [{"name": os.path.basename(f), "transcribed": os.path.basename(f)[:-4] in transcribed,
              "held": os.path.basename(f)[:-4] in held}
             for f in sorted(glob.glob(os.path.join(config.INBOX, "*.pdf")))]
    wb = config.CURRENT_WORKBOOK
    try:
        st = labels.stats()
    except Exception:
        st = {}
    return {"queue": q, "inbox": inbox, "labels": st, "finalize": FIN, "reading": READ,
            "workbook": {"exists": os.path.exists(wb),
                         "updated": datetime.datetime.fromtimestamp(os.path.getmtime(wb)).strftime("%d %b %Y %H:%M")
                         if os.path.exists(wb) else None},
            "test_mode": bool(os.environ.get("TM_SETTINGS"))}


def page_png(src, p):
    """Full-page image of a scan — src must be a plain .pdf file name in Inbox/Processed, p a page number."""
    import pymupdf
    if os.path.basename(src) != src or not src.lower().endswith(".pdf") or not re.fullmatch(r"\d{1,4}", str(p)):
        raise ValueError("bad page request")
    out = os.path.join(PAGES, f"{os.path.splitext(src)[0]}_p{int(p)}.png")
    if not os.path.exists(out):
        doc = pymupdf.open(config.find_scan(src))
        doc[int(p) - 1].get_pixmap(dpi=120).save(out)
    return out


def _inside(base, rel):
    """Absolute path of rel under base, or None if it escapes base (absolute, UNC, '..')."""
    if not rel or rel.startswith(("/", "\\")) or ":" in rel:
        return None
    base = os.path.realpath(base)
    p = os.path.realpath(os.path.join(base, rel))
    return p if os.path.commonpath([base, p]) == base else None


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, code, body, ctype="application/json; charset=utf-8"):
        data = body if isinstance(body, bytes) else json.dumps(body, ensure_ascii=False, default=str).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _file(self, path):
        if not path or not os.path.isfile(path):
            return self._send(404, {"error": "not found"})
        with open(path, "rb") as fh:
            self._send(200, fh.read(), mimetypes.guess_type(path)[0] or "application/octet-stream")

    def _host_ok(self):
        return (self.headers.get("Host") or "") in HOSTS

    def do_GET(self):
        if not self._host_ok():
            return self._send(403, {"error": "forbidden host"})
        try:
            self._get()
        except Exception as e:
            traceback.print_exc()
            self._send(500, {"error": f"{type(e).__name__}: {e}"})

    def do_POST(self):
        if not self._host_ok():
            return self._send(403, {"error": "forbidden host"})
        origin = self.headers.get("Origin")
        if origin and urllib.parse.urlparse(origin).netloc not in HOSTS:
            return self._send(403, {"error": "forbidden origin"})
        if not (self.headers.get("Content-Type") or "").startswith("application/json"):
            return self._send(415, {"error": "JSON only"})
        try:
            n = int(self.headers.get("Content-Length") or 0)
            body = json.loads(self.rfile.read(n) or b"{}")
            self._post(urllib.parse.urlparse(self.path).path, body if isinstance(body, dict) else {})
        except Exception as e:
            traceback.print_exc()
            self._send(500, {"error": f"{type(e).__name__}: {e}"})

    def _get(self):
        u = urllib.parse.urlparse(self.path)
        qs = urllib.parse.parse_qs(u.query)
        if u.path in ("/", "/index.html"):
            return self._file(os.path.join(UI, "index.html"))
        if u.path == "/impact":
            return self._file(os.path.join(UI, "impact.html"))
        if u.path == "/api/evaluation":
            import evaluation
            return self._send(200, evaluation.evaluate())
        if u.path == "/api/state":
            return self._send(200, state())
        if u.path.startswith("/review/"):
            return self._file(_inside(config.REVIEW, urllib.parse.unquote(u.path[len("/review/"):])))
        if u.path == "/page":
            try:
                return self._file(page_png(qs["src"][0], qs["p"][0]))
            except Exception as e:
                return self._send(404, {"error": str(e)})
        if u.path == "/api/pricing/options":
            import pricing
            o = pricing.options()
            if "error" not in o:
                o["backtest"] = {k: v for k, v in pricing.backtest().items() if k != "rows"}
            return self._send(200, o)
        if u.path == "/api/chat/poll":
            import chat
            return self._send(200, chat.poll(qs.get("sid", [""])[0], int(qs.get("since", ["0"])[0] or 0)))
        if u.path == "/api/chat/key":
            import chat
            return self._send(200, chat.key_status())
        return self._send(404, {"error": "not found"})

    def _post(self, path, body):
        if path == "/api/answer":
            with LOCK:
                if FIN["running"]:
                    return self._send(409, {"error": "Export in progress. Try again when it finishes."})
                try:
                    it = answers.apply({"id": body.get("id")}, body.get("value"), body.get("action", "accept"))
                except answers.AnswerError as e:
                    return self._send(400, {"error": str(e)})
            return self._send(200, {"ok": True, "item": it})
        if path == "/api/unskip":
            with LOCK:
                if FIN["running"]:
                    return self._send(409, {"error": "Export in progress."})
                q = queue()
                for i in q["items"]:
                    if i["status"] == "skipped":
                        i["status"] = "pending"
                with io.open(config.QUEUE_FILE, "w", encoding="utf-8") as fh:
                    json.dump(q, fh, ensure_ascii=False, indent=1, default=str)
            return self._send(200, {"ok": True})
        if path == "/api/process-inbox":
            return self._send(200, {"ok": True, "started": _start(READ, read_thread)})
        if path == "/api/finalize":
            import export_check
            with LOCK:
                if READ["running"] or FIN["running"]:
                    return self._send(409, {"error": "A job is already running."})
                check = export_check.preflight()
                token = body.get("ack", "")
                error = export_check.problem(check, token)
                if error:
                    return self._send(409, dict(check, error=error))
                started = _start(FIN, lambda: finalize_thread(token if check["notes"] else ""))
                return self._send(200 if started else 409, {"ok": started, "started": started})
        if path == "/api/rebuild-queue":
            import review_queue
            with LOCK:
                if FIN["running"]:
                    return self._send(409, {"error": "Export in progress."})
                q = review_queue.build()
            return self._send(200, {"ok": True, "items": len(q["items"])})
        if path == "/api/pricing/recommend":
            import pricing
            def num(k):
                try:
                    return float(body.get(k)) if body.get(k) not in (None, "") else None
                except (TypeError, ValueError):
                    return None
            import math
            qty = num("qty")
            if qty is None or not math.isfinite(qty) or qty <= 0 or not qty.is_integer():
                return self._send(400, {"error": "Enter a positive whole number of pieces."})
            for field in ("print_quote", "emb_quote"):
                if body.get(field) not in (None, ""):
                    amount = num(field)
                    if amount is None or not math.isfinite(amount) or amount < 0:
                        return self._send(400, {"error": "Enter a nonnegative supplier quote."})
            r = pricing.recommend(code=(body.get("code") or "").strip() or None, qty=qty,
                                  garment=body.get("garment"), sleeve=body.get("sleeve") or "Short",
                                  decoration=body.get("decoration") or "none", customer=body.get("customer") or None,
                                  print_quote=num("print_quote"), emb_quote=num("emb_quote"))
            return self._send(200, r)
        if path == "/api/chat/new":
            import chat
            return self._send(200, {"sid": chat.new_session()})
        if path == "/api/chat/ask":
            import chat
            text = (body.get("text") or "").strip()
            if not text:
                return self._send(400, {"error": "empty question"})
            sid, started = chat.ask(body.get("sid"), text[:4000])
            return self._send(200, {"sid": sid, "started": started})
        if path == "/api/chat/key":
            import chat
            return self._send(200, chat.save_key(body.get("key")))
        if path == "/api/chat/backend":
            import chat, claude_code
            claude_code.set_backend(body.get("backend") or "auto")
            claude_code.status(force=True)
            return self._send(200, chat.key_status())
        if path == "/api/open":
            target = {"workbook": config.CURRENT_WORKBOOK, "output": config.OUTPUT, "inbox": config.INBOX,
                      "labels": config.LABELS, "analysis": os.path.join(config.OUTPUT, "Analysis")}.get(body.get("what"))
            if body.get("what") == "analysis":
                os.makedirs(target, exist_ok=True)
            if target and os.path.exists(target):
                if hasattr(os, "startfile"):
                    os.startfile(target)
                else:
                    subprocess.Popen(["open" if sys.platform == "darwin" else "xdg-open", target])
                return self._send(200, {"ok": True})
            return self._send(404, {"error": "not found"})
        return self._send(404, {"error": "not found"})


def main():
    if not os.path.exists(config.QUEUE_FILE):
        import review_queue
        review_queue.build()

    def warm():                      # history database for Pricing / Ask: rebuild when a source changed, then cache the backtest
        try:
            import history, pricing
            if history.stale():
                history.build()
            pricing.backtest()
        except Exception as e:
            print("history database not built:", e)
    threading.Thread(target=warm, daemon=True).start()
    srv = ThreadingHTTPServer(("127.0.0.1", PORT), H)
    url = f"http://127.0.0.1:{PORT}/"
    print(f"Thaimachio Cost App is running at {url}  (close this window to stop)")
    if not os.environ.get("TM_NO_BROWSER"):
        threading.Timer(0.8, lambda: webbrowser.open(url)).start()
    srv.serve_forever()


if __name__ == "__main__":
    main()
