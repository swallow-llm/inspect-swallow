"""In-sandbox relay script between Inspect host and the local EnterpriseOps MCP server.

Usage:
    python3 /tmp/eops_client.py < request.json

Arguments:
    Reads a single JSON object from stdin with key "op" ("start", "seed", "list", "call", or "sql").

Behavior:
    Communicates with the local FastAPI MCP server on 127.0.0.1:8005 using Python 3.11 stdlib only and prints a single JSON result object to stdout.
"""

import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

BASE_URL = "http://127.0.0.1:8005"
SERVER_LOG = "/tmp/eops_server.log"


def _strip_nulls(value):
    if isinstance(value, dict):
        return {k: _strip_nulls(v) for k, v in value.items() if v is not None}
    if isinstance(value, list):
        return [_strip_nulls(v) for v in value]
    return value


def _error_response(exc):
    if isinstance(exc, urllib.error.URLError) and exc.reason is not None:
        error_type = type(exc.reason).__name__
    else:
        error_type = type(exc).__name__
    return {"ok": False, "error_type": error_type, "error": str(exc)}


def _http_request(method, path, payload=None, headers=None, timeout=180.0, strip_nulls=False):
    req_headers = dict(headers or {})
    data = None
    if payload is not None:
        req_headers.setdefault("Content-Type", "application/json")
        data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(f"{BASE_URL}{path}", data=data, headers=req_headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            status = resp.status
            raw = resp.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as exc:
        status = exc.code
        raw = exc.read().decode("utf-8", "replace")
    except Exception as exc:
        return _error_response(exc)

    parsed = None
    if raw.strip():
        try:
            parsed = json.loads(raw)
            if strip_nulls:
                parsed = _strip_nulls(parsed)
        except json.JSONDecodeError:
            pass
    return {"ok": True, "status": status, "data": parsed, "raw": raw}


def _health_ok(timeout=2.0):
    try:
        with urllib.request.urlopen(f"{BASE_URL}/health", timeout=timeout) as resp:
            return 200 <= resp.status < 300
    except Exception:
        return False


def _op_start(req):
    timeout = float(req.get("timeout", 60.0))
    if _health_ok():
        return {"ok": True, "status": 200, "started": False}

    cwd = "/app" if Path("/app").is_dir() else os.getcwd()
    with open(SERVER_LOG, "ab") as log_handle:
        subprocess.Popen(
            [sys.executable, "-m", "uvicorn", "main:app", "--host", "127.0.0.1", "--port", "8005"],
            cwd=cwd,
            stdin=subprocess.DEVNULL,
            stdout=log_handle,
            stderr=subprocess.STDOUT,
            start_new_session=True,
        )

    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if _health_ok():
            return {"ok": True, "status": 200, "started": True}
        time.sleep(0.5)

    log_tail = ""
    if Path(SERVER_LOG).is_file():
        log_tail = Path(SERVER_LOG).read_text(encoding="utf-8", errors="replace")[-1000:]
    return {
        "ok": False,
        "error_type": "TimeoutError",
        "error": f"MCP server did not become healthy within {timeout}s. Log tail: {log_tail}",
    }


def _op_seed(req):
    sql_path = Path(req["sql_path"])
    sql_content = sql_path.read_text(encoding="utf-8")
    payload = {
        "database_id": req["database_id"],
        "name": "Inspect EnterpriseOps trial",
        "description": "Seeded by inspect_swallow",
        "sql_content": sql_content,
    }
    return _http_request(
        "POST",
        "/api/seed-database",
        payload=payload,
        headers=req.get("headers"),
        timeout=float(req.get("timeout", 120.0)),
    )


def _op_list(req):
    headers = {"Accept": "application/json, text/event-stream", **dict(req.get("headers") or {})}
    payload = {"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}}
    return _http_request(
        "POST",
        "/mcp",
        payload=payload,
        headers=headers,
        timeout=float(req.get("timeout", 60.0)),
        strip_nulls=True,
    )


def _op_call(req):
    headers = {"Accept": "application/json, text/event-stream", **dict(req.get("headers") or {})}
    payload = {
        "jsonrpc": "2.0",
        "id": 2,
        "method": "tools/call",
        "params": {"name": req["name"], "arguments": req.get("arguments", {})},
    }
    return _http_request(
        "POST",
        "/mcp",
        payload=payload,
        headers=headers,
        timeout=float(req.get("timeout", 180.0)),
        strip_nulls=True,
    )


def _op_sql(req):
    return _http_request(
        "POST",
        "/api/sql-runner",
        payload={"query": req["query"]},
        headers=req.get("headers"),
        timeout=float(req.get("timeout", 60.0)),
    )


def main():
    req = json.loads(sys.stdin.read())
    op = req.get("op")
    handlers = {
        "start": _op_start,
        "seed": _op_seed,
        "list": _op_list,
        "call": _op_call,
        "sql": _op_sql,
    }
    handler = handlers.get(op)
    if handler is None:
        out = {"ok": False, "error_type": "ValueError", "error": f"Unknown op: {op!r}"}
    else:
        try:
            out = handler(req)
        except Exception as exc:
            out = _error_response(exc)
    print(json.dumps(out))


if __name__ == "__main__":
    main()
