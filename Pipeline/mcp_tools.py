"""Minimal MCP server (stdio, JSON-RPC 2.0) exposing the app's tools to Claude Code when the app runs on the user's
Claude subscription instead of an API key (see claude_code.py). Claude Code is started with all of its own tools
disabled, so these are the only things it can do.

  python -I mcp_tools.py read SCAN.pdf OUT_DIR    reading tools for one scan (view_page, view_region, check_sheet, …)
  python -I mcp_tools.py chat                     Ask tools (query_data, make_chart, recommend_price, save_csv)
Progress lines go to stderr; stdout carries only protocol messages."""
import sys, os, json, io
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.stdout.reconfigure(encoding="utf-8")
sys.stdin.reconfigure(encoding="utf-8")

EXTRA_READ_TOOLS = [
    {"name": "view_page", "description": "Overview image of one whole page of the scan (start by viewing every page).",
     "input_schema": {"type": "object", "properties": {"page": {"type": "integer", "description": "1-based page number"}},
                      "required": ["page"], "additionalProperties": False}},
    {"name": "handwriting_examples", "description": "Crops of this factory's handwriting with the values a reviewer confirmed, "
     "including earlier misreadings to avoid. Look at them before reading digits.",
     "input_schema": {"type": "object", "properties": {}, "additionalProperties": False}},
]


def log(msg):
    print(msg, file=sys.stderr, flush=True)


def to_mcp(blocks):
    out = []
    for b in blocks:
        if b.get("type") == "image":
            out.append({"type": "image", "data": b["source"]["data"], "mimeType": b["source"].get("media_type", "image/png")})
        else:
            out.append({"type": "text", "text": b.get("text", "")})
    return out


def main():
    mode = sys.argv[1]
    if mode == "read":
        import reader
        sess = reader.ReadSession(sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else None, emit=log,
                                  model_note="Claude Code (subscription)")
        tools = [t for t in reader.TOOLS] + EXTRA_READ_TOOLS
        def call(name, args):
            return sess.call(name, args)
    elif mode == "chat":
        import chat
        tools = chat.TOOLS
        def call(name, args):
            try:
                return [{"type": "text", "text": chat.run_tool(name, args, lambda e: None)}], False
            except Exception as e:
                return [{"type": "text", "text": f"Error: {e}"}], True
    else:
        raise SystemExit("mode must be read or chat")
    listing = [{"name": t["name"], "description": t["description"], "inputSchema": t["input_schema"]} for t in tools]

    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except json.JSONDecodeError:
            continue
        mid, method = msg.get("id"), msg.get("method")
        if mid is None:                       # notification (e.g. notifications/initialized)
            continue
        if method == "initialize":
            ver = (msg.get("params") or {}).get("protocolVersion") or "2025-06-18"
            result = {"protocolVersion": ver, "capabilities": {"tools": {}},
                      "serverInfo": {"name": "thaimachio", "version": "1.0"}}
        elif method == "tools/list":
            result = {"tools": listing}
        elif method == "tools/call":
            p = msg.get("params") or {}
            blocks, err = call(p.get("name"), p.get("arguments") or {})
            result = {"content": to_mcp(blocks), "isError": bool(err)}
        elif method == "ping":
            result = {}
        else:
            print(json.dumps({"jsonrpc": "2.0", "id": mid, "error": {"code": -32601, "message": f"unknown method {method}"}}),
                  flush=True)
            continue
        print(json.dumps({"jsonrpc": "2.0", "id": mid, "result": result}, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
