#!/usr/bin/env python3
"""
KoreNet AutoHeal Prometheus Metrics Exporter
Version: 2.0
Author: KoreOps Security Automation Team

Exports AutoHeal metrics in Prometheus format for monitoring and alerting.
"""

import json
import time
from pathlib import Path
from datetime import datetime, timezone
from http.server import HTTPServer, BaseHTTPRequestHandler

METRICS_FILE = Path("/var/log/korenet/orchestrator-metrics.json")
PORT = 9090


class PrometheusMetricsHandler(BaseHTTPRequestHandler):
    """HTTP handler for Prometheus metrics endpoint"""

    def do_GET(self):
        """Handle GET requests"""
        if self.path == "/metrics":
            self.send_response(200)
            self.send_header("Content-type", "text/plain; version=0.0.4")
            self.end_headers()

            metrics = self.generate_metrics()
            self.wfile.write(metrics.encode())
        elif self.path == "/":
            self.send_response(200)
            self.send_header("Content-type", "text/html")
            self.end_headers()
            html = """
            <html>
            <head><title>KoreNet AutoHeal Metrics</title></head>
            <body>
                <h1>KoreNet AutoHeal Prometheus Exporter</h1>
                <p>Metrics available at: <a href="/metrics">/metrics</a></p>
            </body>
            </html>
            """
            self.wfile.write(html.encode())
        else:
            self.send_response(404)
            self.end_headers()

    def generate_metrics(self) -> str:
        """Generate Prometheus metrics from AutoHeal data"""
        try:
            if not METRICS_FILE.exists():
                return "# No metrics available yet\n"

            with open(METRICS_FILE, "r") as f:
                data = json.load(f)

            metrics = []

            metrics.append(
                "# HELP korenet_autoheal_uptime_percentage System uptime percentage"
            )
            metrics.append("# TYPE korenet_autoheal_uptime_percentage gauge")
            metrics.append(
                f"korenet_autoheal_uptime_percentage {data.get('uptime_percentage', 100)}"
            )

            metrics.append(
                "# HELP korenet_autoheal_certificate_checks_total Total certificate validation checks"
            )
            metrics.append("# TYPE korenet_autoheal_certificate_checks_total counter")
            metrics.append(
                f"korenet_autoheal_certificate_checks_total {data.get('certificate_checks', 0)}"
            )

            metrics.append(
                "# HELP korenet_autoheal_certificate_failures_total Total certificate validation failures"
            )
            metrics.append("# TYPE korenet_autoheal_certificate_failures_total counter")
            metrics.append(
                f"korenet_autoheal_certificate_failures_total {data.get('certificate_failures', 0)}"
            )

            metrics.append(
                "# HELP korenet_autoheal_api_checks_total Total API health checks"
            )
            metrics.append("# TYPE korenet_autoheal_api_checks_total counter")
            metrics.append(
                f"korenet_autoheal_api_checks_total {data.get('api_checks', 0)}"
            )

            metrics.append(
                "# HELP korenet_autoheal_api_failures_total Total API health check failures"
            )
            metrics.append("# TYPE korenet_autoheal_api_failures_total counter")
            metrics.append(
                f"korenet_autoheal_api_failures_total {data.get('api_failures', 0)}"
            )

            metrics.append(
                "# HELP korenet_autoheal_triggers_total Total autoheal script triggers"
            )
            metrics.append("# TYPE korenet_autoheal_triggers_total counter")
            metrics.append(
                f"korenet_autoheal_triggers_total {data.get('autoheal_triggers', 0)}"
            )

            metrics.append(
                "# HELP korenet_autoheal_rollback_triggers_total Total rollback script triggers"
            )
            metrics.append("# TYPE korenet_autoheal_rollback_triggers_total counter")
            metrics.append(
                f"korenet_autoheal_rollback_triggers_total {data.get('rollback_triggers', 0)}"
            )

            metrics.append(
                "# HELP korenet_endpoint_checks_total Total checks per endpoint"
            )
            metrics.append("# TYPE korenet_endpoint_checks_total counter")

            metrics.append(
                "# HELP korenet_endpoint_failures_total Total failures per endpoint"
            )
            metrics.append("# TYPE korenet_endpoint_failures_total counter")

            metrics.append(
                "# HELP korenet_endpoint_response_time_seconds Average response time per endpoint"
            )
            metrics.append("# TYPE korenet_endpoint_response_time_seconds gauge")

            metrics.append(
                "# HELP korenet_endpoint_up Endpoint health status (1=up, 0=down)"
            )
            metrics.append("# TYPE korenet_endpoint_up gauge")

            for endpoint, endpoint_data in data.get("endpoints", {}).items():
                label = f'endpoint="{endpoint}"'

                metrics.append(
                    f'korenet_endpoint_checks_total{{{label}}} {endpoint_data.get("total_checks", 0)}'
                )
                metrics.append(
                    f'korenet_endpoint_failures_total{{{label}}} {endpoint_data.get("failures", 0)}'
                )
                metrics.append(
                    f'korenet_endpoint_response_time_seconds{{{label}}} {endpoint_data.get("avg_response_time", 0)}'
                )

                is_up = 0
                if endpoint_data.get("last_success"):
                    last_success = datetime.fromisoformat(
                        endpoint_data["last_success"].replace("Z", "+00:00")
                    )
                    if (
                        datetime.now(timezone.utc) - last_success.replace(tzinfo=None)
                    ).seconds < 600:
                        is_up = 1

                metrics.append(f"korenet_endpoint_up{{{label}}} {is_up}")

            return "\n".join(metrics) + "\n"

        except Exception as e:
            return f"# Error generating metrics: {e}\n"

    def log_message(self, format, *args):
        """Override to suppress default logging"""
        pass


def run_exporter(port=PORT):
    """Run the Prometheus exporter server"""
    server = HTTPServer(("0.0.0.0", port), PrometheusMetricsHandler)
    print(f"🚀 KoreNet AutoHeal Prometheus Exporter started on port {port}")
    print(f"📊 Metrics endpoint: http://localhost:{port}/metrics")

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n⏸ Exporter stopped")
        server.shutdown()


if __name__ == "__main__":
    run_exporter()
