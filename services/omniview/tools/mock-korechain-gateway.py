#!/usr/bin/env python3
"""
Mock KoreChain Gateway for KRPT Anchor Smoke Testing

This minimal HTTP server simulates the KoreChain gateway endpoint
for testing KRPT anchor functionality without a real KoreChain instance.

Usage:
    python mock-korechain-gateway.py [port]

Default port: 5200

The mock gateway accepts POST requests to /api/anchor/krpt-event
and logs the received payload for verification.
"""

import json
import sys
from datetime import datetime
from http.server import HTTPServer, BaseHTTPRequestHandler


class MockKoreChainHandler(BaseHTTPRequestHandler):
    """Handler for mock KoreChain gateway requests."""

    def do_POST(self):
        """Handle POST requests to the anchor endpoint."""
        if self.path == "/api/anchor/krpt-event":
            content_length = int(self.headers.get("Content-Length", 0))
            body = self.rfile.read(content_length).decode("utf-8")
            
            auth_header = self.headers.get("Authorization", "")
            
            print(f"\n{'='*60}")
            print(f"[{datetime.utcnow().isoformat()}Z] KRPT Anchor Request Received")
            print(f"{'='*60}")
            print(f"Authorization: {auth_header if auth_header else '(none)'}")
            print(f"Content-Type: {self.headers.get('Content-Type', '(none)')}")
            print(f"\nPayload:")
            
            try:
                payload = json.loads(body)
                print(json.dumps(payload, indent=2))
                
                # Validate expected fields
                expected_fields = ["eventName", "severity", "raisedAtUtc", "sourceSystem", "payloadHash"]
                missing = [f for f in expected_fields if f not in payload]
                if missing:
                    print(f"\nWARNING: Missing fields: {missing}")
                else:
                    print(f"\nAll expected fields present")
                    print(f"  - eventName: {payload.get('eventName')}")
                    print(f"  - severity: {payload.get('severity')}")
                    print(f"  - payloadHash: {payload.get('payloadHash')[:16]}...")
                    print(f"  - koreLedgerRef: {payload.get('koreLedgerRef', '(null)')}")
                
            except json.JSONDecodeError as e:
                print(f"ERROR: Invalid JSON - {e}")
                print(f"Raw body: {body}")
            
            print(f"{'='*60}\n")
            
            # Return success response
            response = {
                "status": "anchored",
                "timestamp": datetime.utcnow().isoformat() + "Z",
                "message": "KRPT event anchored to KoreChain (mock)"
            }
            
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps(response).encode("utf-8"))
        else:
            self.send_response(404)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"error": "Not found"}).encode("utf-8"))

    def do_GET(self):
        """Handle GET requests for health check."""
        if self.path == "/health":
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({
                "status": "ok",
                "service": "mock-korechain-gateway"
            }).encode("utf-8"))
        else:
            self.send_response(404)
            self.end_headers()

    def log_message(self, format, *args):
        """Suppress default logging."""
        pass


def main():
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 5200
    server = HTTPServer(("0.0.0.0", port), MockKoreChainHandler)
    
    print(f"Mock KoreChain Gateway started on http://localhost:{port}")
    print(f"Anchor endpoint: POST http://localhost:{port}/api/anchor/krpt-event")
    print(f"Health endpoint: GET http://localhost:{port}/health")
    print(f"\nWaiting for KRPT anchor requests...\n")
    
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down mock gateway...")
        server.shutdown()


if __name__ == "__main__":
    main()
