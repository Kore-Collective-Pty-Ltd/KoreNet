#!/usr/bin/env python3
"""
Simple HTTP server to serve the client dashboard
"""

import http.server
import socketserver
import webbrowser
import os
import sys
from pathlib import Path


def serve_dashboard(port=8080):
    """Serve the client dashboard on localhost"""

    # Change to the directory containing the HTML files
    os.chdir(Path(__file__).parent)

    # Find the most recent dashboard HTML file
    html_files = [
        f
        for f in os.listdir(".")
        if f.startswith("client_dashboard_") and f.endswith(".html")
    ]
    if not html_files:
        print("❌ No dashboard HTML files found")
        return

    # Get the most recent file
    html_files.sort(reverse=True)
    dashboard_file = html_files[0]

    print(f"🌐 Starting web server for dashboard: {dashboard_file}")
    print(f"📡 Server running at: http://localhost:{port}")
    print(f"🔗 Dashboard URL: http://localhost:{port}/{dashboard_file}")
    print()
    print("Press Ctrl+C to stop the server")

    # Create HTTP request handler
    class DashboardHandler(http.server.SimpleHTTPRequestHandler):
        def end_headers(self):
            self.send_header("Cache-Control", "no-cache, no-store, must-revalidate")
            self.send_header("Pragma", "no-cache")
            self.send_header("Expires", "0")
            super().end_headers()

    try:
        with socketserver.TCPServer(("", port), DashboardHandler) as httpd:
            # Try to open browser automatically
            try:
                webbrowser.open(f"http://localhost:{port}/{dashboard_file}")
                print("✅ Opened dashboard in browser")
            except:
                print("⚠️  Could not open browser automatically")

            httpd.serve_forever()

    except KeyboardInterrupt:
        print("\n\n🛑 Server stopped")
    except Exception as e:
        print(f"❌ Server error: {str(e)}")


if __name__ == "__main__":
    port = 8080
    if len(sys.argv) > 1:
        try:
            port = int(sys.argv[1])
        except ValueError:
            print("Invalid port number, using default 8080")

    serve_dashboard(port)
