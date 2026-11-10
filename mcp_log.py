"""mitmproxy-Addon: protokolliert MCP-Traffic zu Todoist als JSON Lines.

Start:  mitmweb -s mcp_log.py
Log:    mcp_traffic.jsonl im aktuellen Verzeichnis
"""
import json
import logging
import time

from mitmproxy import http

HOSTS = ("todoist.net", "todoist.com")  # MCP-Server und OAuth-Server
LOGFILE = "mcp_traffic.jsonl"
PV_KEY = "io.modelcontextprotocol/protocolVersion"


def _relevant(flow: http.HTTPFlow) -> bool:
    return flow.request.pretty_host.endswith(HOSTS)


def _json(text):
    try:
        data = json.loads(text or "null")
    except ValueError:
        return {}
    return data if isinstance(data, dict) else {}


def request(flow: http.HTTPFlow):
    if _relevant(flow):
        flow.metadata["t0"] = time.time()


def responseheaders(flow: http.HTTPFlow):
    # SSE-Antworten durchstreamen, sonst hängt der Client
    if _relevant(flow) and "text/event-stream" in flow.response.headers.get("content-type", ""):
        flow.response.stream = True


def response(flow: http.HTTPFlow):
    if not _relevant(flow):
        return

    h = flow.request.headers
    rpc = _json(flow.request.get_text())
    params = rpc.get("params") or {}
    meta = params.get("_meta") or {}
    method = h.get("mcp-method") or rpc.get("method")

    entry = {
        "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "host": flow.request.pretty_host,
        "http": f"{flow.request.method} {flow.request.path.split('?')[0]}",
        "status": flow.response.status_code,
        "ms": round((time.time() - flow.metadata.get("t0", time.time())) * 1000),
        "rpc_method": method,
        "tool": h.get("mcp-name") or (params.get("name") if method == "tools/call" else None),
        "protocol": h.get("mcp-protocol-version") or meta.get(PV_KEY) or params.get("protocolVersion"),
        "via_header": "mcp-method" in h,  # True = neues Protokoll mit Mcp-Headern
        "content_type": flow.response.headers.get("content-type"),
    }

    if not flow.response.stream:
        err = _json(flow.response.get_text()).get("error")
        if err:
            entry["rpc_error"] = err
    # Authorization-Header und Tokens werden bewusst NICHT geloggt.

    with open(LOGFILE, "a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")
    logging.info("MCP %s %s %s %sms", entry["status"], method or entry["http"], entry["tool"] or "", entry["ms"])
