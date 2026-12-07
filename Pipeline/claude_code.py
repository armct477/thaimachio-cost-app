"""Run Claude through the user's own Claude Code CLI (`claude -p`, signed in with their Claude subscription) instead of
an API key. Used by reader.py (Read new scans) and chat.py (Ask) when the AI backend is "subscription".

Terms (Claude Code docs, legal-and-compliance): subscription sign-in is for the subscriber's own, ordinary use of Claude
Code; products offered to others must use API keys. So this route is for the user running their own copy with their own
login. Safety: Claude Code starts with ALL built-in tools disabled (`--tools ""`), only this app's MCP tools allowed,
no project/user MCP servers, `dontAsk` permissions, in a neutral working folder, and with ANTHROPIC_API_KEY removed so
the subscription (not a key) is used."""
import sys, os, json, io, shutil, subprocess, tempfile, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import config

MODEL = "opus"                       # alias → the latest Opus available on the user's plan
PREF_DIR = os.path.join(os.environ.get("LOCALAPPDATA") or os.path.expanduser("~"), "ThaimachioCostApp")
PREF_FILE = os.path.join(PREF_DIR, "ai_backend.txt")
RUN_DIR = os.path.join(config.WORK, "claude_code")
_STATUS = {"t": 0, "v": None}


def find_cli():
    p = shutil.which("claude")
    if p:
        return p
    for c in (os.path.join(os.path.expanduser("~"), ".local", "bin", "claude.exe"),
              os.path.join(os.path.expanduser("~"), ".local", "bin", "claude")):
        if os.path.exists(c):
            return c
    return None


def _env():
    env = os.environ.copy()
    for k in ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "CLAUDECODE", "CLAUDE_CODE_ENTRYPOINT"):
        env.pop(k, None)
    env["PYTHONIOENCODING"] = "utf-8"
    env["MCP_CONNECTION_NONBLOCKING"] = "0"   # newer Claude Code connects --mcp-config servers in the background; wait for them
    return env


def status(force=False):
    """{"installed", "logged_in", "method"} — cached for a minute."""
    if not force and _STATUS["v"] and time.time() - _STATUS["t"] < 60:
        return _STATUS["v"]
    cli = find_cli()
    v = {"installed": bool(cli), "logged_in": False, "method": None}
    if cli:
        try:
            r = subprocess.run([cli, "auth", "status"], capture_output=True, text=True, encoding="utf-8", errors="replace",
                               timeout=30, env=_env())
            s = json.loads(r.stdout[r.stdout.find("{"):]) if "{" in r.stdout else {}
            exp = s.get("loginExpiresAt")
            expired = False
            if exp:
                import datetime
                try:
                    expired = datetime.datetime.fromisoformat(exp.replace("Z", "+00:00")) < datetime.datetime.now(datetime.timezone.utc)
                except ValueError:
                    pass
            v.update(logged_in=bool(s.get("loggedIn")) and not expired, method=s.get("authMethod"), expires=exp,
                     expired=expired)
        except Exception as e:
            v["error"] = str(e)
    _STATUS.update(t=time.time(), v=v)
    return v


def get_backend():
    """'subscription' or 'api' — the saved choice, else API if a key exists, else the subscription if Claude Code is signed in."""
    try:
        pref = io.open(PREF_FILE, encoding="utf-8").read().strip()
    except OSError:
        pref = "auto"
    if pref in ("subscription", "api"):
        return pref
    import chat
    if chat._api_key():
        return "api"
    return "subscription" if status().get("logged_in") else "api"


def set_backend(choice):
    os.makedirs(PREF_DIR, exist_ok=True)
    io.open(PREF_FILE, "w", encoding="utf-8").write(choice if choice in ("subscription", "api", "auto") else "auto")
    return get_backend()


def run(prompt, system, server_args, on_event=None, max_turns=90, resume=None, model=MODEL):
    """Run `claude -p` with the app's MCP server. Streams parsed events to on_event(dict). Returns the final result dict."""
    cli = find_cli()
    if not cli:
        raise RuntimeError("Claude Code is not installed — install it (claude.ai/install) or use an API key.")
    os.makedirs(RUN_DIR, exist_ok=True)
    cfg = {"mcpServers": {"tm": {"command": sys.executable, "args": ["-I", os.path.join(config.PIPELINE, "mcp_tools.py"), *server_args]}}}
    fd, cfg_path = tempfile.mkstemp(suffix=".json", dir=RUN_DIR)
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        json.dump(cfg, fh)
    fd, sys_path = tempfile.mkstemp(suffix=".txt", dir=RUN_DIR)
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        fh.write(system)
    cmd = [cli, "-p", prompt, "--output-format", "stream-json", "--verbose", "--model", model,
           "--tools", "", "--allowedTools", "mcp__tm__*", "--permission-mode", "dontAsk",
           "--strict-mcp-config", "--mcp-config", cfg_path, "--system-prompt-file", sys_path, "--max-turns", str(max_turns)]
    if resume:
        cmd += ["--resume", resume]
    final, err_lines = {}, []
    try:
        proc = subprocess.Popen(cmd, cwd=RUN_DIR, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8",
                                errors="replace", env=_env())
        import threading
        threading.Thread(target=lambda: err_lines.extend(proc.stderr), daemon=True).start()
        for line in proc.stdout:
            line = line.strip()
            if not line.startswith("{"):
                continue
            try:
                ev = json.loads(line)
            except json.JSONDecodeError:
                continue
            if ev.get("type") == "result":
                final = ev
            if on_event:
                on_event(ev)
        proc.wait()
    finally:
        for p in (cfg_path, sys_path):
            try:
                os.remove(p)
            except OSError:
                pass
    if not final:
        raise RuntimeError("Claude Code stopped without a result. " + "".join(err_lines[-5:]).strip()[:400])
    final["stderr_tail"] = "".join(err_lines[-5:])[-600:]
    return final


def blocks(ev, kind):
    """Content blocks of a given type from an assistant/user stream event."""
    msg = ev.get("message") or {}
    return [b for b in (msg.get("content") or []) if isinstance(b, dict) and b.get("type") == kind]


def result_text(block):
    c = block.get("content")
    if isinstance(c, list):
        return " ".join(x.get("text", "") for x in c if isinstance(x, dict) and x.get("type") == "text")
    return str(c or "")
