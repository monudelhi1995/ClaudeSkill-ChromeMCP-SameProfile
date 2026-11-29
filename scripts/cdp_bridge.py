"""One persistent CDP websocket to the user's Chrome (one "Allow remote debugging?" approval), served over
http://127.0.0.1:9333 so short-lived scripts can drive it:

    python scripts/cdp_bridge.py          (run in the background; start scripts/ChromeAutoAllowDebug.ps1 first)
    POST /cmd  {"method": "...", "params": {...}, "sessionId": "..."}  -> CDP result JSON
    GET  /ping

Chrome writes the browser websocket path to %LOCALAPPDATA%/Google/Chrome/User Data/DevToolsActivePort.
Env: CHROME_USER_DATA (other channel/profile dir), CDP_HTTP (fallback http endpoint), BRIDGE_PORT (default 9333).
Needs: pip install websocket-client
"""
import itertools
import json
import os
import threading
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import websocket

# shortcut: defaults to Windows Chrome stable; set CHROME_USER_DATA for Beta/Canary/macOS/Linux.
USER_DATA = os.environ.get("CHROME_USER_DATA") or os.path.join(os.environ.get("LOCALAPPDATA", ""), "Google", "Chrome", "User Data")
PORT_FILE = os.path.join(USER_DATA, "DevToolsActivePort")
CDP_HTTP = os.environ.get("CDP_HTTP", "http://127.0.0.1:9222")  # Chrome started with --remote-debugging-port
ids = itertools.count(1)
pending = {}
lock = threading.Lock()
state = {"ws": None}


def connect():
    """(Re)connects; Chrome may show an Allow prompt (Tools/ChromeAutoAllowDebug.ps1 clicks it)."""
    if os.path.exists(PORT_FILE):
        port, path = open(PORT_FILE).read().split()[:2]
        url = f"ws://127.0.0.1:{port}{path}"
    else:
        url = json.load(urllib.request.urlopen(CDP_HTTP + "/json/version", timeout=10))["webSocketDebuggerUrl"]
    ws = websocket.create_connection(url, timeout=None, suppress_origin=True)
    state["ws"] = ws
    threading.Thread(target=reader, args=(ws,), daemon=True).start()
    print("connected", flush=True)


def reader(ws):
    try:
        while True:
            msg = json.loads(ws.recv())
            if "id" in msg and msg["id"] in pending:
                ev, box = pending[msg["id"]]
                box.append(msg)
                ev.set()
    except Exception as e:  # noqa: BLE001
        print(f"reader stopped: {e}", flush=True)
        if state["ws"] is ws:
            state["ws"] = None


connect()


def call(method, params=None, session=None, timeout=120):
    i = next(ids)
    ev, box = threading.Event(), []
    pending[i] = (ev, box)
    m = {"id": i, "method": method, "params": params or {}}
    if session:
        m["sessionId"] = session
    with lock:
        if state["ws"] is None:
            try:
                connect()
            except Exception as e:  # noqa: BLE001
                pending.pop(i, None)
                return {"error": f"reconnect failed: {e}"}
        try:
            state["ws"].send(json.dumps(m))
        except Exception as e:  # noqa: BLE001
            state["ws"] = None
            pending.pop(i, None)
            return {"error": f"send failed: {e}"}
    ev.wait(timeout)
    pending.pop(i, None)
    return box[0] if box else {"error": "timeout"}


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"pong")

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        res = call(body["method"], body.get("params"), body.get("sessionId"), body.get("timeout", 120))
        out = json.dumps(res).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(out)


ThreadingHTTPServer(("127.0.0.1", int(os.environ.get("BRIDGE_PORT", "9333"))), H).serve_forever()
