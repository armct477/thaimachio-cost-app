"""Ask panel: a chat with Claude (Claude API, Messages + tool use) that can query the history database, draw charts,
save CSV extracts and run the price recommendation. The tools run here on this computer; only the question, the tool
results Claude asks for and its answers go to the Claude API.

API key: the ANTHROPIC_API_KEY environment variable, or the key saved from the Ask panel to
%LOCALAPPDATA%\\ThaimachioCostApp\\anthropic_api_key.txt (kept outside OneDrive so it is not synced)."""
import sys, os, re, json, io, csv, uuid, threading, datetime, sqlite3
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import config, history

MODEL = "claude-opus-5-5"
EFFORT = "medium"
PRICE_IN, PRICE_OUT, PRICE_CACHE_READ, PRICE_CACHE_WRITE = 4.0, 20.0, 0.20, 5.0     # USD per 1M tokens (Opus 5.5)
KEY_DIR = os.path.join(os.environ.get("LOCALAPPDATA") or os.path.expanduser("~"), "ThaimachioCostApp")
KEY_FILE = os.path.join(KEY_DIR, "anthropic_api_key.txt")
ANALYSIS = os.path.join(config.OUTPUT, "Analysis")
SESSIONS = {}
MAX_ROWS = 400

TOOLS = [
    {"name": "query_data",
     "description": "Run one read-only SQL query (SQLite dialect, SELECT or WITH only) on the Thai Machio history database and "
                    "get the rows back as JSON (at most 400 rows; aggregate in SQL for big results). Use it for every number you "
                    "report — never guess figures.",
     "input_schema": {"type": "object", "properties": {"sql": {"type": "string", "description": "The SELECT query."}},
                      "required": ["sql"], "additionalProperties": False}},
    {"name": "make_chart",
     "description": "Show a chart to the user in the chat (rendered with Chart.js). Use after querying the data. Keep to one "
                    "clear message per chart; at most ~40 labels.",
     "input_schema": {"type": "object", "properties": {
         "type": {"type": "string", "enum": ["bar", "line", "pie", "doughnut", "scatter", "horizontalBar"]},
         "title": {"type": "string"}, "x_label": {"type": "string"}, "y_label": {"type": "string"},
         "labels": {"type": "array", "items": {"type": "string"}, "description": "Category / x-axis labels (not used for scatter)."},
         "series": {"type": "array", "items": {"type": "object", "properties": {
             "name": {"type": "string"},
             "values": {"type": "array", "items": {"type": "number"}, "description": "One value per label."},
             "points": {"type": "array", "items": {"type": "object", "properties": {"x": {"type": "number"}, "y": {"type": "number"}}},
                        "description": "Scatter only: x/y points."}},
             "required": ["name"]}},
         "stacked": {"type": "boolean"}, "y_format": {"type": "string", "enum": ["number", "thb", "percent"]}},
         "required": ["type", "title", "series"], "additionalProperties": False}},
    {"name": "recommend_price",
     "description": "Recommended selling price per piece for a new job, from comparable past jobs (cost built bottom-up + typical "
                    "margin). Returns the cost breakdown, price and range, comparable jobs and the customer's history.",
     "input_schema": {"type": "object", "properties": {
         "code": {"type": "string", "description": "Body-fabric inventory code, e.g. TK45/O7-JST-36"},
         "qty": {"type": "number", "description": "Order quantity (pieces)"},
         "garment": {"type": "string", "description": "Garment type exactly as in jobs.garment_type, e.g. 'Round-neck T-shirt', 'Polo shirt'"},
         "sleeve": {"type": "string", "description": "Short, Long, 'Short, cuffed', Sleeveless, 3/4 or n/a"},
         "decoration": {"type": "string", "enum": ["none", "print", "embroidery", "both"]},
         "customer": {"type": "string"}, "print_quote": {"type": "number"}, "emb_quote": {"type": "number"}},
         "required": ["qty", "garment", "decoration"], "additionalProperties": False}},
    {"name": "save_csv",
     "description": "Save the result of a read-only SQL query as a CSV file in the Output\\Analysis folder so the user can open "
                    "it in Excel. Returns the file path.",
     "input_schema": {"type": "object", "properties": {"name": {"type": "string", "description": "Short file name, no extension"},
                                                       "sql": {"type": "string"}},
                      "required": ["name", "sql"], "additionalProperties": False}},
]


def _schema_text():
    db = history.connect_ro()
    try:
        parts = []
        for name, sql in db.execute("SELECT name, sql FROM sqlite_master WHERE type IN ('table','view') AND name <> 'meta' ORDER BY type, name"):
            n = db.execute(f"SELECT COUNT(*) FROM {name}").fetchone()[0]
            parts.append(f"-- {name}: {n} rows\n{sql.strip()};")
        vals = lambda col, t="jobs": ", ".join(f"{v} ({c})" for v, c in db.execute(
            f"SELECT {col}, COUNT(*) FROM {t} WHERE {col} IS NOT NULL GROUP BY 1 ORDER BY 2 DESC LIMIT 25"))
        parts.append("-- jobs.garment_type values: " + vals("garment_type"))
        parts.append("-- jobs.sleeve values: " + vals("sleeve"))
        parts.append("-- jobs.decoration values: " + vals("decoration"))
        parts.append("-- jobs.month range: " + " to ".join(str(x) for x in db.execute("SELECT MIN(month), MAX(month) FROM jobs").fetchone()))
        return "\n".join(parts)
    finally:
        db.close()


SYSTEM_TMPL = """You are the data analyst inside the Thai Machio Cost App, talking to the company's costing analyst. Thai Machio
Co., Ltd. (Thailand) makes uniforms and promotional garments (T-shirts, polos, aprons, work shirts) for corporate customers.
Answer in English, concisely, with the key numbers first. Money is in THB; "per pc" = per piece.

Data (SQLite, read-only) — all text is in English:
{schema}

What the tables mean
- jobs: one row per costed job from the user's costing workbook (Cost69F.xlsx; months Jan–Sep 2026 = Thai year 2569, written
  "Jan 69" etc.). Cost columns are PER PIECE and are divided by the ORDER quantity (order_qty), not pieces cut. total_cost =
  sum of the cost columns; margin = price − total_cost (per pc); margin_pct = margin / price; order_value / order_cost /
  order_margin are per-order totals (per pc × order_qty). decoration is derived from the print and embroidery costs.
  garment_type and sleeve were classified from the Thai job name; kg_per_piece = all body (non-rib) fabric kg ÷ order_qty
  (only for jobs whose body fabric is measured in kg).
- job_fabrics: fabric lines used by each job (qty in kg unless unit says yd; is_rib=1 for rib fabric; label 'Repair' = re-cut).
- job_sizes: ordered sizes per job. po_lines: fabric purchase orders from PO.xlsx (tabs 65–69 = Thai years 2565–2569;
  price per kg or yd). cutting_orders / stacks / sizes: detail transcribed from scanned cutting orders for a few PDs (2026-08/09).
- PD numbers look like "PD69-8/1" (Thai year 69, month 8, job 1). The monthly view sums revenue/cost/margin per month.

How to work
- Use query_data for every figure; check row counts and NULLs; say when data is thin (e.g. few jobs of a type) or when a
  month is incomplete (Sep 2026 has only a few jobs; Oct–Dec have none yet).
- Use make_chart whenever a comparison, trend or distribution is easier to see than to read; give the chart a clear title and
  axis labels, then explain the takeaway in one or two sentences.
- For "what should we charge" questions use recommend_price, then explain the drivers and the range; it is a recommendation
  from history, not a quote.
- Offer save_csv when the user wants the data itself.
- Show small result tables in Markdown. Do not invent columns; if something is not in the data, say so.
"""


def _system():
    return SYSTEM_TMPL.format(schema=_schema_text())


def _api_key():
    if os.environ.get("ANTHROPIC_API_KEY"):
        return os.environ["ANTHROPIC_API_KEY"]
    if os.path.exists(KEY_FILE):
        k = io.open(KEY_FILE, encoding="utf-8").read().strip()
        return k or None
    return None


def key_status():
    """API key + Claude Code status, and which one the app uses ('backend')."""
    import claude_code
    k = _api_key()
    cc = claude_code.status()
    backend = claude_code.get_backend()
    ready = bool(k) if backend == "api" else bool(cc.get("logged_in"))
    return {"configured": ready, "backend": backend, "has_key": bool(k),
            "source": "environment" if os.environ.get("ANTHROPIC_API_KEY") else ("saved key" if k else None),
            "hint": (k[:7] + "…" + k[-4:]) if k and len(k) > 12 else None,
            "claude_code": cc}


def save_key(key):
    key = (key or "").strip()
    os.makedirs(KEY_DIR, exist_ok=True)
    if not key:
        if os.path.exists(KEY_FILE):
            os.remove(KEY_FILE)
        return key_status()
    with io.open(KEY_FILE, "w", encoding="utf-8") as fh:
        fh.write(key)
    return key_status()


def _client():
    import anthropic
    k = _api_key()
    return anthropic.Anthropic(api_key=k) if k else anthropic.Anthropic()


# ---------------------------------------------------------------- tools
def _readonly_sql(sql):
    """Must start with SELECT / WITH (after leading comments). The database is also opened read-only and sqlite3 runs
    one statement per call, so nothing can write or attach."""
    s = (sql or "").strip()
    while True:                                           # strip leading comments only (literals stay intact)
        if s.startswith("--"):
            s = s.split("\n", 1)[1].lstrip() if "\n" in s else ""
        elif s.startswith("/*") and "*/" in s:
            s = s.split("*/", 1)[1].lstrip()
        else:
            break
    s = s.rstrip().rstrip(";").rstrip()
    if not re.match(r"(?is)^(select|with)\b", s):
        raise ValueError("Only SELECT / WITH queries are allowed.")
    return s


QUERY_SECONDS = 15


def query(sql, limit=MAX_ROWS):
    import time
    s = _readonly_sql(sql)
    db = history.connect_ro()
    t0 = time.monotonic()
    db.set_progress_handler(lambda: 1 if time.monotonic() - t0 > QUERY_SECONDS else 0, 10000)   # stop runaway queries
    try:
        cur = db.execute(s)
        cols = [d[0] for d in cur.description]
        rows = cur.fetchmany(limit + 1)
    finally:
        db.close()
    rnd = lambda v: round(v, 4) if isinstance(v, float) else v
    return {"columns": cols, "rows": [[rnd(v) for v in r] for r in rows[:limit]], "row_count": min(len(rows), limit),
            "truncated": len(rows) > limit}


def run_tool(name, inp, emit):
    if name == "query_data":
        r = query(inp["sql"])
        emit({"type": "tool", "name": "query", "detail": inp["sql"], "rows": r["row_count"]})
        return json.dumps(r, ensure_ascii=False, default=str)
    if name == "make_chart":
        emit({"type": "chart", "spec": inp})
        return "Chart shown to the user."
    if name == "recommend_price":
        import pricing
        r = pricing.recommend(code=inp.get("code"), qty=inp["qty"], garment=inp["garment"], sleeve=inp.get("sleeve", "Short"),
                              decoration=inp["decoration"], customer=inp.get("customer"), print_quote=inp.get("print_quote"),
                              emb_quote=inp.get("emb_quote"))
        emit({"type": "tool", "name": "recommend_price", "detail": f"{inp.get('garment')} · {inp.get('qty'):,.0f} pcs · {inp.get('decoration')}"})
        return json.dumps(r, ensure_ascii=False, default=str)
    if name == "save_csv":
        r = query(inp["sql"], limit=100000)
        os.makedirs(ANALYSIS, exist_ok=True)
        fn = re.sub(r"[^A-Za-z0-9 _-]+", "", inp["name"]).strip() or "extract"
        path = os.path.join(ANALYSIS, f"{fn} {datetime.datetime.now():%Y-%m-%d %H%M}.csv")
        with io.open(path, "w", encoding="utf-8-sig", newline="") as fh:
            w = csv.writer(fh)
            w.writerow(r["columns"])
            w.writerows(r["rows"])
        emit({"type": "file", "path": path, "rows": r["row_count"]})
        return json.dumps({"saved": path, "rows": r["row_count"]})
    raise ValueError(f"Unknown tool {name}")


# ---------------------------------------------------------------- conversation
def new_session():
    sid = uuid.uuid4().hex[:12]
    SESSIONS[sid] = {"messages": [], "events": [], "busy": False, "usage": {"in": 0, "out": 0, "cache_read": 0, "cache_write": 0},
                     "cost_usd": 0.0, "system": None}
    return sid


def _cost(u):
    return (u["in"] * PRICE_IN + u["out"] * PRICE_OUT + u["cache_read"] * PRICE_CACHE_READ + u["cache_write"] * PRICE_CACHE_WRITE) / 1e6


def ask(sid, text):
    s = SESSIONS.get(sid)
    if s is None:
        sid = new_session()
        s = SESSIONS[sid]
    if s["busy"]:
        return sid, False
    s["busy"] = True
    s["events"].append({"type": "user", "text": text})
    threading.Thread(target=_run, args=(s, text), daemon=True).start()
    return sid, True


def _run(s, text):
    import claude_code
    try:
        backend = claude_code.get_backend()
    except Exception:
        backend = "api"
    return _run_cc(s, text) if backend == "subscription" else _run_api(s, text)


def _run_cc(s, text):
    """Ask via the user's Claude Code (subscription); the session is resumed for follow-up questions."""
    import claude_code as cc
    emit = s["events"].append
    try:
        if s["system"] is None:
            s["system"] = _system()

        def on_event(ev):
            if ev.get("type") == "assistant":
                for b in cc.blocks(ev, "text"):
                    if b.get("text", "").strip():
                        emit({"type": "text", "text": b["text"]})
                for b in cc.blocks(ev, "tool_use"):
                    name, inp = b["name"].replace("mcp__tm__", ""), b.get("input") or {}
                    if name == "make_chart":
                        emit({"type": "chart", "spec": inp})
                    elif name == "query_data":
                        emit({"type": "tool", "name": "query", "detail": inp.get("sql", "")})
                    elif name == "recommend_price":
                        emit({"type": "tool", "name": "recommend_price",
                              "detail": f"{inp.get('garment')} · {inp.get('qty')} pcs · {inp.get('decoration')}"})
            for b in cc.blocks(ev, "tool_result"):
                t = cc.result_text(b)
                if t.startswith('{"saved"'):
                    try:
                        d = json.loads(t)
                        emit({"type": "file", "path": d["saved"], "rows": d.get("rows")})
                    except (ValueError, KeyError):
                        pass

        r = cc.run(text, s["system"], ["chat"], on_event=on_event, max_turns=25, resume=s.get("cc_session"))
        if r.get("is_error"):
            msg = str(r.get("result") or "Claude Code reported an error.")
            if "authenticate" in msg.lower() or "login" in msg.lower():
                msg = "Claude Code is not signed in — run `claude auth login` once in a terminal, then ask again."
            emit({"type": "error", "text": msg[:400]})
        else:
            s["cc_session"] = r.get("session_id") or s.get("cc_session")
        emit({"type": "done", "cost_usd": 0.0, "session_cost_usd": 0.0, "plan": True,
              "api_equiv_usd": round(r.get("total_cost_usd") or 0, 4)})
    except Exception as e:
        emit({"type": "error", "text": f"Error: {e}"})
    finally:
        s["busy"] = False


def _run_api(s, text):
    import anthropic
    emit = s["events"].append
    start = len(s["messages"])                                # roll back to here if the question cannot be completed
    finished = False
    try:
        if s["system"] is None:
            s["system"] = _system()                           # history.db is kept fresh by app start-up and Finalize
        client = _client()
        s["messages"].append({"role": "user", "content": text})
        before = dict(s["usage"])
        from reader import add_usage
        for _ in range(25):                                   # at most 25 model turns per question
            resp = client.beta.messages.create(
                model=MODEL, max_tokens=16000, system=s["system"], tools=TOOLS, messages=s["messages"],
                output_config={"effort": EFFORT}, cache_control={"type": "ephemeral"},
                betas=["server-side-fallback-2026-07-01"], fallbacks="default")
            add_usage(s["usage"], resp)
            blocks = list(resp.content)
            fb = [i for i, b in enumerate(blocks) if b.type == "fallback"]
            live = blocks[fb[-1] + 1:] if fb else blocks
            if resp.stop_reason in ("refusal", "max_tokens"):
                del s["messages"][start:]                     # keep the conversation valid for the next question
                emit({"type": "error", "text": "Claude declined to answer this request." if resp.stop_reason == "refusal" else
                      "The answer was cut off (too long). Ask for a shorter or narrower answer."})
                break
            s["messages"].append({"role": "assistant", "content": resp.content})
            for b in live:
                if b.type == "text" and b.text.strip():
                    emit({"type": "text", "text": b.text})
            if resp.stop_reason == "pause_turn":
                continue
            calls = [b for b in live if b.type == "tool_use"]
            if resp.stop_reason != "tool_use" or not calls:
                break
            results = []
            for b in calls:
                try:
                    out = run_tool(b.name, b.input if isinstance(b.input, dict) else json.loads(b.input), emit)
                    results.append({"type": "tool_result", "tool_use_id": b.id, "content": out})
                except Exception as e:
                    emit({"type": "tool", "name": b.name, "detail": f"error: {e}"})
                    results.append({"type": "tool_result", "tool_use_id": b.id, "content": f"Error: {e}", "is_error": True})
            s["messages"].append({"role": "user", "content": results})
        spent = {k: s["usage"][k] - before[k] for k in before}
        s["cost_usd"] = _cost(s["usage"])
        emit({"type": "done", "cost_usd": round(_cost(spent), 4), "session_cost_usd": round(s["cost_usd"], 4)})
        finished = True
    except anthropic.AuthenticationError:
        emit({"type": "error", "text": "The API key was rejected. Check it under 'API key' in this panel."})
    except anthropic.RateLimitError:
        emit({"type": "error", "text": "Rate limit reached — wait a minute and ask again."})
    except anthropic.APIConnectionError:
        emit({"type": "error", "text": "Could not reach the Claude API — check the internet connection."})
    except anthropic.APIStatusError as e:
        emit({"type": "error", "text": f"Claude API error {e.status_code}: {e.message}"})
    except TypeError as e:
        if "api_key" in str(e) or "auth" in str(e).lower():
            emit({"type": "error", "text": "No API key yet — add one under 'API key' in this panel."})
        else:
            emit({"type": "error", "text": f"Error: {e}"})
    except Exception as e:
        emit({"type": "error", "text": f"Error: {e}"})
    finally:
        if not finished:
            del s["messages"][start:]                         # an unfinished exchange would break the next request
            s["cost_usd"] = _cost(s["usage"])
        s["busy"] = False


def poll(sid, since=0):
    s = SESSIONS.get(sid)
    if not s:
        return {"events": [], "busy": False, "next": 0}
    ev = s["events"][since:]
    return {"events": ev, "busy": s["busy"], "next": since + len(ev), "session_cost_usd": round(s["cost_usd"], 4)}
