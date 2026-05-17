#!/usr/bin/env python3
"""
KoreNet AutoHeal Monitoring Dashboard
Version: 2.0
Author: KoreOps Security Automation Team

Real-time monitoring dashboard with web interface for AutoHeal metrics and status.
"""

import os
import json
import time
from pathlib import Path
from datetime import datetime, timezone
from flask import Flask, render_template_string, jsonify
from threading import Thread
import subprocess

app = Flask(__name__)

LOG_DIR = Path("/var/log/korenet")
METRICS_FILE = LOG_DIR / "orchestrator-metrics.json"
STATE_FILE = LOG_DIR / "orchestrator-state.json"

DASHBOARD_HTML = """
<!DOCTYPE html>
<html>
<head>
    <title>KoreNet AutoHeal Dashboard</title>
    <meta http-equiv="refresh" content="30">
    <style>
        * { margin: 0; padding: 0; box-sizing: border-box; }
        body {
            font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: #333;
            padding: 20px;
        }
        .container {
            max-width: 1400px;
            margin: 0 auto;
        }
        .header {
            background: white;
            padding: 30px;
            border-radius: 10px;
            box-shadow: 0 4px 6px rgba(0,0,0,0.1);
            margin-bottom: 20px;
        }
        h1 {
            color: #667eea;
            font-size: 2.5em;
            margin-bottom: 10px;
        }
        .subtitle {
            color: #666;
            font-size: 1.1em;
        }
        .grid {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(300px, 1fr));
            gap: 20px;
            margin-bottom: 20px;
        }
        .card {
            background: white;
            padding: 25px;
            border-radius: 10px;
            box-shadow: 0 4px 6px rgba(0,0,0,0.1);
        }
        .card-title {
            font-size: 1.2em;
            color: #667eea;
            margin-bottom: 15px;
            font-weight: 600;
        }
        .metric {
            display: flex;
            justify-content: space-between;
            padding: 10px 0;
            border-bottom: 1px solid #eee;
        }
        .metric:last-child {
            border-bottom: none;
        }
        .metric-label {
            color: #666;
        }
        .metric-value {
            font-weight: 600;
            color: #333;
        }
        .status-good { color: #10b981; }
        .status-warning { color: #f59e0b; }
        .status-error { color: #ef4444; }
        .uptime-bar {
            height: 30px;
            background: #e5e7eb;
            border-radius: 15px;
            overflow: hidden;
            margin-top: 10px;
        }
        .uptime-fill {
            height: 100%;
            background: linear-gradient(90deg, #10b981 0%, #059669 100%);
            display: flex;
            align-items: center;
            justify-content: center;
            color: white;
            font-weight: 600;
            transition: width 0.5s ease;
        }
        .endpoint-list {
            max-height: 400px;
            overflow-y: auto;
        }
        .endpoint {
            padding: 12px;
            margin-bottom: 8px;
            border-radius: 8px;
            background: #f9fafb;
            display: flex;
            justify-content: space-between;
            align-items: center;
        }
        .endpoint-name {
            font-weight: 500;
        }
        .endpoint-status {
            padding: 4px 12px;
            border-radius: 12px;
            font-size: 0.85em;
            font-weight: 600;
        }
        .status-online {
            background: #d1fae5;
            color: #065f46;
        }
        .status-offline {
            background: #fee2e2;
            color: #991b1b;
        }
        .timestamp {
            color: #999;
            font-size: 0.9em;
            margin-top: 20px;
            text-align: center;
        }
        .actions {
            display: flex;
            gap: 10px;
            margin-top: 15px;
        }
        .btn {
            flex: 1;
            padding: 12px;
            border: none;
            border-radius: 8px;
            font-weight: 600;
            cursor: pointer;
            transition: all 0.3s ease;
        }
        .btn-primary {
            background: #667eea;
            color: white;
        }
        .btn-primary:hover {
            background: #5568d3;
        }
        .btn-secondary {
            background: #f59e0b;
            color: white;
        }
        .btn-secondary:hover {
            background: #d97706;
        }
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>🛡️ KoreNet AutoHeal Dashboard</h1>
            <p class="subtitle">Real-time monitoring and orchestration control</p>
        </div>
        
        <div class="grid">
            <div class="card">
                <div class="card-title">📊 System Uptime</div>
                <div class="uptime-bar">
                    <div class="uptime-fill" style="width: {{ uptime }}%;">
                        {{ uptime }}%
                    </div>
                </div>
                <div class="metric">
                    <span class="metric-label">Status</span>
                    <span class="metric-value {% if uptime >= 99 %}status-good{% elif uptime >= 95 %}status-warning{% else %}status-error{% endif %}">
                        {% if uptime >= 99 %}Excellent{% elif uptime >= 95 %}Good{% else %}Needs Attention{% endif %}
                    </span>
                </div>
            </div>
            
            <div class="card">
                <div class="card-title">🔍 Health Checks</div>
                <div class="metric">
                    <span class="metric-label">Total Checks</span>
                    <span class="metric-value">{{ metrics.certificate_checks + metrics.api_checks }}</span>
                </div>
                <div class="metric">
                    <span class="metric-label">Certificate Checks</span>
                    <span class="metric-value">{{ metrics.certificate_checks }}</span>
                </div>
                <div class="metric">
                    <span class="metric-label">API Checks</span>
                    <span class="metric-value">{{ metrics.api_checks }}</span>
                </div>
                <div class="metric">
                    <span class="metric-label">Total Failures</span>
                    <span class="metric-value status-{% if (metrics.certificate_failures + metrics.api_failures) == 0 %}good{% elif (metrics.certificate_failures + metrics.api_failures) < 5 %}warning{% else %}error{% endif %}">
                        {{ metrics.certificate_failures + metrics.api_failures }}
                    </span>
                </div>
            </div>
            
            <div class="card">
                <div class="card-title">🔧 Automation Actions</div>
                <div class="metric">
                    <span class="metric-label">AutoHeal Triggers</span>
                    <span class="metric-value">{{ metrics.autoheal_triggers }}</span>
                </div>
                <div class="metric">
                    <span class="metric-label">Rollback Triggers</span>
                    <span class="metric-value status-{% if metrics.rollback_triggers == 0 %}good{% elif metrics.rollback_triggers < 3 %}warning{% else %}error{% endif %}">
                        {{ metrics.rollback_triggers }}
                    </span>
                </div>
                <div class="metric">
                    <span class="metric-label">Last Success</span>
                    <span class="metric-value">{{ last_success }}</span>
                </div>
            </div>
        </div>
        
        <div class="card">
            <div class="card-title">🌐 Endpoint Status ({{ healthy_endpoints }}/{{ total_endpoints }} Healthy)</div>
            <div class="endpoint-list">
                {% for endpoint, data in endpoints.items() %}
                <div class="endpoint">
                    <span class="endpoint-name">{{ endpoint }}</span>
                    <div>
                        <span class="endpoint-status {% if data.failures == 0 or (data.last_success and data.last_success > data.last_check) %}status-online{% else %}status-offline{% endif %}">
                            {% if data.failures == 0 or (data.last_success and data.last_success > data.last_check) %}
                                ✓ Online ({{ "%.2f"|format(data.avg_response_time) }}s)
                            {% else %}
                                ✗ Offline
                            {% endif %}
                        </span>
                    </div>
                </div>
                {% endfor %}
            </div>
        </div>
        
        <div class="card">
            <div class="card-title">⚡ Manual Actions</div>
            <div class="actions">
                <button class="btn btn-primary" onclick="triggerAction('autoheal')">
                    🛠️ Run AutoHeal
                </button>
                <button class="btn btn-secondary" onclick="triggerAction('rollback')">
                    🔄 Run Rollback
                </button>
            </div>
        </div>
        
        <div class="timestamp">
            Last updated: {{ current_time }}
            <br>
            <small>Page auto-refreshes every 30 seconds</small>
        </div>
    </div>
    
    <script>
        function triggerAction(action) {
            fetch('/api/trigger/' + action, { method: 'POST' })
                .then(response => response.json())
                .then(data => {
                    alert(data.message);
                    setTimeout(() => location.reload(), 2000);
                })
                .catch(error => {
                    alert('Failed to trigger ' + action + ': ' + error);
                });
        }
    </script>
</body>
</html>
"""


def load_metrics():
    """Load metrics from file"""
    try:
        if METRICS_FILE.exists():
            with open(METRICS_FILE, "r") as f:
                return json.load(f)
    except Exception as e:
        print(f"Error loading metrics: {e}")

    return {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "certificate_checks": 0,
        "certificate_failures": 0,
        "api_checks": 0,
        "api_failures": 0,
        "autoheal_triggers": 0,
        "rollback_triggers": 0,
        "last_success": None,
        "last_failure": None,
        "uptime_percentage": 100.0,
        "endpoints": {},
    }


@app.route("/")
def dashboard():
    """Render dashboard"""
    metrics = load_metrics()

    total_endpoints = len(metrics.get("endpoints", {}))
    healthy_endpoints = len(
        [
            ep
            for ep, data in metrics.get("endpoints", {}).items()
            if data.get("failures", 0) == 0
            or (
                data.get("last_success")
                and data.get("last_check")
                and data.get("last_success") >= data.get("last_check")
            )
        ]
    )

    uptime = round(metrics.get("uptime_percentage", 100), 2)

    last_success = metrics.get("last_success", "Never")
    if last_success and last_success != "Never":
        try:
            dt = datetime.fromisoformat(last_success.replace("Z", "+00:00"))
            last_success = dt.strftime("%Y-%m-%d %H:%M:%S UTC")
        except:
            pass

    return render_template_string(
        DASHBOARD_HTML,
        metrics=metrics,
        endpoints=metrics.get("endpoints", {}),
        uptime=uptime,
        healthy_endpoints=healthy_endpoints,
        total_endpoints=total_endpoints,
        last_success=last_success,
        current_time=datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC"),
    )


@app.route("/api/metrics")
def api_metrics():
    """Return metrics as JSON"""
    return jsonify(load_metrics())


@app.route("/api/trigger/<action>", methods=["POST"])
def trigger_action(action):
    """Trigger manual actions"""
    scripts = {
        "autoheal": "/home/ubuntu/repos/KoreNet/ops/scripts/diag-api-autoheal.sh",
        "rollback": "/home/ubuntu/repos/KoreNet/ops/scripts/rollback-api.sh",
    }

    if action not in scripts:
        return jsonify({"success": False, "message": "Invalid action"}), 400

    try:
        subprocess.Popen(["bash", scripts[action]])
        return jsonify(
            {
                "success": True,
                "message": f"{action.capitalize()} triggered successfully. Check logs for progress.",
            }
        )
    except Exception as e:
        return jsonify({"success": False, "message": str(e)}), 500


def run_dashboard(host="0.0.0.0", port=8088):
    """Run the dashboard server"""
    print(f"🚀 Starting KoreNet AutoHeal Dashboard on http://{host}:{port}")
    print(f"📊 Dashboard URL: http://localhost:{port}")
    app.run(host=host, port=port, debug=False)


if __name__ == "__main__":
    run_dashboard()
