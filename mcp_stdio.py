#!/usr/bin/env python3
"""Stdio MCP bridge to the Watchlist Streamable HTTP endpoint."""
import json
import os
import sys
import urllib.error
import urllib.request

URL = os.environ.get("WATCHLIST_MCP_URL", "http://127.0.0.1:8792/mcp")
TOKEN = os.environ.get("WATCHLIST_MCP_TOKEN", "").strip()


def request_line(line: str) -> str | None:
    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json, text/event-stream",
    }
    if TOKEN:
        headers["Authorization"] = f"Bearer {TOKEN}"
    req = urllib.request.Request(URL, data=line.encode("utf-8"), headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=300) as resp:
            if resp.status == 202:
                return None
            body = resp.read().decode("utf-8", "replace").strip()
            return body or None
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", "replace").strip()
        if body:
            return body
        try:
            has_id = "id" in json.loads(line)
        except Exception:
            has_id = True
        if not has_id:
            return None
        return json.dumps({"jsonrpc": "2.0", "id": None, "error": {"code": -32000, "message": f"Watchlist HTTP {exc.code}"}})
    except Exception as exc:
        try:
            msg = json.loads(line)
            if "id" not in msg:
                return None
        except Exception:
            pass
        return json.dumps({"jsonrpc": "2.0", "id": None, "error": {"code": -32000, "message": f"Watchlist unreachable: {exc}"}})


def main() -> None:
    for raw in sys.stdin:
        line = raw.strip()
        if not line:
            continue
        response = request_line(line)
        if response is not None:
            sys.stdout.write(response + "\n")
            sys.stdout.flush()


if __name__ == "__main__":
    main()
