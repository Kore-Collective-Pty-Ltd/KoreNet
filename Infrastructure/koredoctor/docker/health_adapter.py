#!/usr/bin/env python3
import socket, argparse, time, http.server, json, threading


class HealthHandler(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path in ("/healthz", "/readyz"):
            ok = check_target()
            self.send_response(200 if ok else 503)
            self.end_headers()
            self.wfile.write(json.dumps({"ok": ok}).encode())
        else:
            self.send_response(404)
            self.end_headers()


def check_target():
    try:
        s = socket.create_connection((TARGET_HOST, TARGET_PORT), timeout=1.5)
        s.close()
        return True
    except Exception:
        return False


def serve():
    server = http.server.ThreadingHTTPServer(("0.0.0.0", ADAPTER_PORT), HealthHandler)
    server.serve_forever()


if __name__ == "__main__":
    import os

    TARGET = os.environ.get("TARGET", "127.0.0.1:50051")
    TARGET_HOST, TARGET_PORT = TARGET.split(":")
    TARGET_PORT = int(TARGET_PORT)
    ADAPTER_PORT = int(os.environ.get("ADAPTER_PORT", "8080"))
    serve()
