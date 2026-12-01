"""Direct StreamableHTTP MCP client for mcp-runbook-executor.

Usage: python Scripts/mcp_runbook_call.py <url> <tool> <args-json-file>
Performs initialize -> notifications/initialized -> tools/call.
"""

import json
import sys
import urllib.request


def post(url, body, headers=None, timeout=1800):
    h = {
        "Content-Type": "application/json",
        "Accept": "application/json, text/event-stream",
    }
    if headers:
        h.update(headers)
    req = urllib.request.Request(
        url, data=json.dumps(body).encode(), headers=h, method="POST"
    )
    resp = urllib.request.urlopen(req, timeout=timeout)
    raw = resp.read().decode()
    sid = resp.headers.get("mcp-session-id")
    # StreamableHTTP may answer with SSE events; extract the JSON payload.
    if raw.lstrip().startswith("event:") or "data:" in raw:
        for line in raw.splitlines():
            if line.startswith("data:"):
                data = line[5:].strip()
                if data.startswith("{"):
                    return json.loads(data), sid
    try:
        return json.loads(raw), sid
    except json.JSONDecodeError:
        return {"raw": raw}, sid


def main():
    url, tool, args_file = sys.argv[1], sys.argv[2], sys.argv[3]
    args = json.load(open(args_file))

    init = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "initialize",
        "params": {
            "protocolVersion": "2025-03-26",
            "capabilities": {},
            "clientInfo": {"name": "direct-cli", "version": "1.0.0"},
        },
    }
    resp, sid = post(url, init, timeout=60)
    if "result" not in resp:
        print("INIT FAILED:", json.dumps(resp)[:2000])
        sys.exit(1)
    print(
        "session:", sid, "| server:", resp["result"].get("serverInfo", {}).get("name")
    )

    h = {"mcp-session-id": sid} if sid else {}
    post(
        url,
        {"jsonrpc": "2.0", "method": "notifications/initialized"},
        headers=h,
        timeout=60,
    )

    call = {
        "jsonrpc": "2.0",
        "id": 2,
        "method": "tools/call",
        "params": {"name": tool, "arguments": args},
    }
    resp, _ = post(url, call, headers=h)
    print(json.dumps(resp, indent=2)[:12000])


if __name__ == "__main__":
    main()
