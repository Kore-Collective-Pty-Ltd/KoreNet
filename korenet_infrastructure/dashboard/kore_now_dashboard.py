"""
Kore Now Real-Time Monitoring Dashboard
HTML/CSS/JS single-page dashboard served via FastAPI.

Features:
- Live transaction feed with state indicators
- System health status panel
- Banking rail connector status grid
- Payment state distribution chart
- Transaction details drill-down
- Auto-refresh via AJAX polling (5s interval)
"""

import logging
from datetime import datetime, timezone
from typing import Any, Optional

logger = logging.getLogger("KoreNet.Dashboard")


def generate_dashboard_html(
    onboarding_mgr: Optional[Any] = None,
    topology_mgr: Optional[Any] = None,
    swift_connector: Optional[Any] = None,
    database: Optional[Any] = None,
) -> str:
    """
    Generate the complete Kore Now dashboard as a single HTML page.

    Accepts optional module managers to render additional panels:
    - Onboarding status (phase distribution, pending approvals)
    - Topology corridors (by region, by status)
    - SWIFT trackers (active, completed, rejected)
    - Database statistics (transaction count, ledger records, audit trail)
    """
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Kore Now - KoreNet Real-Time Dashboard v7.7.7</title>
    <style>
        :root {{
            --bg-primary: #0a0e17;
            --bg-secondary: #111827;
            --bg-card: #1f2937;
            --bg-card-hover: #374151;
            --text-primary: #f9fafb;
            --text-secondary: #9ca3af;
            --text-muted: #6b7280;
            --accent-blue: #3b82f6;
            --accent-green: #10b981;
            --accent-red: #ef4444;
            --accent-yellow: #f59e0b;
            --accent-purple: #8b5cf6;
            --accent-cyan: #06b6d4;
            --border-color: #374151;
            --shadow: 0 4px 6px -1px rgba(0, 0, 0, 0.3);
        }}

        * {{ margin: 0; padding: 0; box-sizing: border-box; }}

        body {{
            font-family: 'Segoe UI', system-ui, -apple-system, sans-serif;
            background: var(--bg-primary);
            color: var(--text-primary);
            min-height: 100vh;
        }}

        .header {{
            background: linear-gradient(135deg, #1e3a5f 0%, #0a0e17 100%);
            border-bottom: 1px solid var(--border-color);
            padding: 16px 24px;
            display: flex;
            justify-content: space-between;
            align-items: center;
        }}

        .header-left {{
            display: flex;
            align-items: center;
            gap: 16px;
        }}

        .logo {{
            font-size: 24px;
            font-weight: 700;
            background: linear-gradient(135deg, var(--accent-cyan), var(--accent-blue));
            -webkit-background-clip: text;
            -webkit-text-fill-color: transparent;
        }}

        .version-badge {{
            background: var(--accent-blue);
            color: white;
            padding: 2px 8px;
            border-radius: 12px;
            font-size: 11px;
            font-weight: 600;
        }}

        .header-right {{
            display: flex;
            align-items: center;
            gap: 16px;
        }}

        .status-indicator {{
            display: flex;
            align-items: center;
            gap: 6px;
            font-size: 13px;
        }}

        .status-dot {{
            width: 8px;
            height: 8px;
            border-radius: 50%;
            animation: pulse 2s infinite;
        }}

        .status-dot.green {{ background: var(--accent-green); box-shadow: 0 0 8px var(--accent-green); }}
        .status-dot.red {{ background: var(--accent-red); box-shadow: 0 0 8px var(--accent-red); }}
        .status-dot.yellow {{ background: var(--accent-yellow); box-shadow: 0 0 8px var(--accent-yellow); }}

        @keyframes pulse {{
            0%, 100% {{ opacity: 1; }}
            50% {{ opacity: 0.5; }}
        }}

        .main {{
            padding: 20px 24px;
            max-width: 1600px;
            margin: 0 auto;
        }}

        /* Stats row */
        .stats-row {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
            gap: 16px;
            margin-bottom: 20px;
        }}

        .stat-card {{
            background: var(--bg-card);
            border: 1px solid var(--border-color);
            border-radius: 12px;
            padding: 20px;
            transition: transform 0.2s, border-color 0.2s;
        }}

        .stat-card:hover {{
            transform: translateY(-2px);
            border-color: var(--accent-blue);
        }}

        .stat-label {{
            font-size: 12px;
            text-transform: uppercase;
            letter-spacing: 1px;
            color: var(--text-muted);
            margin-bottom: 8px;
        }}

        .stat-value {{
            font-size: 32px;
            font-weight: 700;
        }}

        .stat-value.blue {{ color: var(--accent-blue); }}
        .stat-value.green {{ color: var(--accent-green); }}
        .stat-value.red {{ color: var(--accent-red); }}
        .stat-value.yellow {{ color: var(--accent-yellow); }}
        .stat-value.purple {{ color: var(--accent-purple); }}

        .stat-change {{
            font-size: 11px;
            color: var(--text-secondary);
            margin-top: 4px;
        }}

        /* Grid layout */
        .grid {{
            display: grid;
            grid-template-columns: 2fr 1fr;
            gap: 20px;
            margin-bottom: 20px;
        }}

        .grid-full {{
            display: grid;
            grid-template-columns: 1fr 1fr;
            gap: 20px;
            margin-bottom: 20px;
        }}

        .card {{
            background: var(--bg-card);
            border: 1px solid var(--border-color);
            border-radius: 12px;
            overflow: hidden;
        }}

        .card-header {{
            padding: 16px 20px;
            border-bottom: 1px solid var(--border-color);
            display: flex;
            justify-content: space-between;
            align-items: center;
        }}

        .card-title {{
            font-size: 15px;
            font-weight: 600;
        }}

        .card-badge {{
            font-size: 11px;
            padding: 2px 8px;
            border-radius: 8px;
            background: rgba(59, 130, 246, 0.15);
            color: var(--accent-blue);
        }}

        .card-body {{
            padding: 16px 20px;
        }}

        /* Transaction table */
        .txn-table {{
            width: 100%;
            border-collapse: collapse;
        }}

        .txn-table th {{
            text-align: left;
            padding: 10px 12px;
            font-size: 11px;
            text-transform: uppercase;
            letter-spacing: 0.5px;
            color: var(--text-muted);
            border-bottom: 1px solid var(--border-color);
        }}

        .txn-table td {{
            padding: 10px 12px;
            font-size: 13px;
            border-bottom: 1px solid rgba(55, 65, 81, 0.5);
        }}

        .txn-table tr:hover {{ background: rgba(59, 130, 246, 0.05); }}

        .state-badge {{
            display: inline-block;
            padding: 2px 8px;
            border-radius: 6px;
            font-size: 11px;
            font-weight: 600;
        }}

        .state-badge.settled {{
            background: rgba(16, 185, 129, 0.15);
            color: var(--accent-green);
        }}

        .state-badge.failed {{
            background: rgba(239, 68, 68, 0.15);
            color: var(--accent-red);
        }}

        .state-badge.processing {{
            background: rgba(245, 158, 11, 0.15);
            color: var(--accent-yellow);
        }}

        /* Connector grid */
        .connector-grid {{
            display: grid;
            grid-template-columns: 1fr 1fr;
            gap: 10px;
        }}

        .connector-item {{
            background: var(--bg-secondary);
            border: 1px solid var(--border-color);
            border-radius: 8px;
            padding: 12px;
        }}

        .connector-name {{
            font-size: 12px;
            font-weight: 600;
            margin-bottom: 4px;
        }}

        .connector-bic {{
            font-size: 11px;
            color: var(--text-muted);
            font-family: monospace;
        }}

        .connector-status {{
            font-size: 11px;
            margin-top: 6px;
        }}

        .connected {{ color: var(--accent-green); }}
        .disconnected {{ color: var(--accent-red); }}

        /* State distribution */
        .state-bar {{
            display: flex;
            align-items: center;
            gap: 10px;
            margin-bottom: 8px;
        }}

        .state-bar-label {{
            font-size: 11px;
            width: 140px;
            color: var(--text-secondary);
            white-space: nowrap;
            overflow: hidden;
            text-overflow: ellipsis;
        }}

        .state-bar-track {{
            flex: 1;
            height: 6px;
            background: var(--bg-secondary);
            border-radius: 3px;
            overflow: hidden;
        }}

        .state-bar-fill {{
            height: 100%;
            border-radius: 3px;
            transition: width 0.5s ease;
        }}

        .state-bar-count {{
            font-size: 11px;
            color: var(--text-muted);
            width: 30px;
            text-align: right;
        }}

        /* Footer */
        .footer {{
            text-align: center;
            padding: 16px;
            color: var(--text-muted);
            font-size: 11px;
            border-top: 1px solid var(--border-color);
            margin-top: 20px;
        }}

        .kore-id {{
            font-family: monospace;
            font-size: 12px;
            color: var(--accent-cyan);
        }}

        .amount {{
            font-weight: 600;
        }}

        .refresh-indicator {{
            font-size: 11px;
            color: var(--text-muted);
        }}

        /* Transaction detail modal */
        .modal-overlay {{
            display: none;
            position: fixed;
            top: 0; left: 0; right: 0; bottom: 0;
            background: rgba(0, 0, 0, 0.7);
            z-index: 1000;
            justify-content: center;
            align-items: center;
        }}

        .modal-overlay.active {{ display: flex; }}

        .modal {{
            background: var(--bg-card);
            border: 1px solid var(--border-color);
            border-radius: 16px;
            width: 90%;
            max-width: 700px;
            max-height: 80vh;
            overflow-y: auto;
            padding: 24px;
        }}

        .modal-header {{
            display: flex;
            justify-content: space-between;
            align-items: center;
            margin-bottom: 20px;
        }}

        .modal-close {{
            background: none;
            border: none;
            color: var(--text-secondary);
            cursor: pointer;
            font-size: 20px;
        }}

        .detail-row {{
            display: flex;
            justify-content: space-between;
            padding: 8px 0;
            border-bottom: 1px solid rgba(55, 65, 81, 0.3);
        }}

        .detail-label {{
            color: var(--text-muted);
            font-size: 13px;
        }}

        .detail-value {{
            font-size: 13px;
            font-weight: 500;
        }}

        @media (max-width: 768px) {{
            .grid {{ grid-template-columns: 1fr; }}
            .grid-full {{ grid-template-columns: 1fr; }}
            .connector-grid {{ grid-template-columns: 1fr; }}
            .stats-row {{ grid-template-columns: repeat(2, 1fr); }}
        }}
    </style>
</head>
<body>
    <div class="header">
        <div class="header-left">
            <div class="logo">KORE NOW</div>
            <span class="version-badge">v7.7.7</span>
            <span style="color: var(--text-muted); font-size: 13px;">Real-Time Monitoring Dashboard</span>
        </div>
        <div class="header-right">
            <span class="status-indicator">
                <span class="status-dot green" id="system-dot"></span>
                <span id="system-status">OPERATIONAL</span>
            </span>
            <span class="refresh-indicator" id="last-refresh">Connecting...</span>
        </div>
    </div>

    <div class="main">
        <!-- Stats Row -->
        <div class="stats-row">
            <div class="stat-card">
                <div class="stat-label">Total Transactions</div>
                <div class="stat-value blue" id="total-txns">0</div>
                <div class="stat-change">All time</div>
            </div>
            <div class="stat-card">
                <div class="stat-label">Settled</div>
                <div class="stat-value green" id="settled-count">0</div>
                <div class="stat-change">FINAL_SETTLED</div>
            </div>
            <div class="stat-card">
                <div class="stat-label">Failed</div>
                <div class="stat-value red" id="failed-count">0</div>
                <div class="stat-change">FAILED state</div>
            </div>
            <div class="stat-card">
                <div class="stat-label">Success Rate</div>
                <div class="stat-value purple" id="success-rate">-</div>
                <div class="stat-change">Settled / Total</div>
            </div>
            <div class="stat-card">
                <div class="stat-label">Rail Connectors</div>
                <div class="stat-value yellow" id="connector-count">0</div>
                <div class="stat-change">Connected</div>
            </div>
        </div>

        <!-- Main Grid -->
        <div class="grid">
            <!-- Transaction Feed -->
            <div class="card">
                <div class="card-header">
                    <span class="card-title">Recent Transactions</span>
                    <span class="card-badge" id="txn-feed-count">0 transactions</span>
                </div>
                <div class="card-body" style="padding: 0; overflow-x: auto;">
                    <table class="txn-table">
                        <thead>
                            <tr>
                                <th>Kore ID</th>
                                <th>State</th>
                                <th>Amount</th>
                                <th>Sender</th>
                                <th>Beneficiary</th>
                                <th>Type</th>
                                <th>Time</th>
                            </tr>
                        </thead>
                        <tbody id="txn-table-body">
                            <tr><td colspan="7" style="text-align: center; color: var(--text-muted); padding: 40px;">
                                No transactions yet. Process a payment via the API.
                            </td></tr>
                        </tbody>
                    </table>
                </div>
            </div>

            <!-- Right column -->
            <div style="display: flex; flex-direction: column; gap: 20px;">
                <!-- Rail Connectors -->
                <div class="card">
                    <div class="card-header">
                        <span class="card-title">Banking Rail Connectors</span>
                        <span class="card-badge">SA Banks</span>
                    </div>
                    <div class="card-body">
                        <div class="connector-grid" id="connector-grid">
                            <div class="connector-item">
                                <div class="connector-name">Loading...</div>
                            </div>
                        </div>
                    </div>
                </div>

                <!-- State Distribution -->
                <div class="card">
                    <div class="card-header">
                        <span class="card-title">State Distribution</span>
                    </div>
                    <div class="card-body" id="state-distribution">
                        <div style="color: var(--text-muted); font-size: 13px; text-align: center; padding: 20px;">
                            No data yet
                        </div>
                    </div>
                </div>
            </div>
        </div>

        <!-- Module Panels Row -->
        <div class="grid-full">
            <!-- Onboarding Panel -->
            <div class="card">
                <div class="card-header">
                    <span class="card-title">Bank Onboarding</span>
                    <span class="card-badge" id="onboarding-count">0 banks</span>
                </div>
                <div class="card-body" id="onboarding-panel">
                    <div style="color: var(--text-muted); font-size: 13px; text-align: center; padding: 20px;">
                        No onboarding data yet
                    </div>
                </div>
            </div>

            <!-- Topology Panel -->
            <div class="card">
                <div class="card-header">
                    <span class="card-title">Payment Corridors</span>
                    <span class="card-badge" id="corridor-count">0 corridors</span>
                </div>
                <div class="card-body" id="topology-panel">
                    <div style="color: var(--text-muted); font-size: 13px; text-align: center; padding: 20px;">
                        No corridor data yet
                    </div>
                </div>
            </div>
        </div>

        <div class="grid-full">
            <!-- SWIFT Trackers Panel -->
            <div class="card">
                <div class="card-header">
                    <span class="card-title">SWIFT gpi Trackers</span>
                    <span class="card-badge" id="swift-count">0 trackers</span>
                </div>
                <div class="card-body" id="swift-panel">
                    <div style="color: var(--text-muted); font-size: 13px; text-align: center; padding: 20px;">
                        No SWIFT tracker data yet
                    </div>
                </div>
            </div>

            <!-- Database Statistics Panel -->
            <div class="card">
                <div class="card-header">
                    <span class="card-title">Database Statistics</span>
                    <span class="card-badge" id="db-backend">PostgreSQL</span>
                </div>
                <div class="card-body" id="database-panel">
                    <div style="color: var(--text-muted); font-size: 13px; text-align: center; padding: 20px;">
                        No database data yet
                    </div>
                </div>
            </div>
        </div>

        <!-- Features 5-8 Panels Row -->
        <div class="grid-full">
            <!-- Monitoring & Alerting Panel -->
            <div class="card">
                <div class="card-header">
                    <span class="card-title">Monitoring & Alerting</span>
                    <span class="card-badge" id="monitoring-status">HEALTHY</span>
                </div>
                <div class="card-body" id="monitoring-panel">
                    <div style="color: var(--text-muted); font-size: 13px; text-align: center; padding: 20px;">
                        No monitoring data yet
                    </div>
                </div>
            </div>

            <!-- FX & Settlement Panel -->
            <div class="card">
                <div class="card-header">
                    <span class="card-title">FX & Multi-Currency Settlement</span>
                    <span class="card-badge" id="fx-count">0 settlements</span>
                </div>
                <div class="card-body" id="fx-panel">
                    <div style="color: var(--text-muted); font-size: 13px; text-align: center; padding: 20px;">
                        No FX settlement data yet
                    </div>
                </div>
            </div>
        </div>

        <div class="grid-full">
            <!-- Authentication Panel -->
            <div class="card">
                <div class="card-header">
                    <span class="card-title">Authentication & Authorization</span>
                    <span class="card-badge" id="auth-user-count">0 users</span>
                </div>
                <div class="card-body" id="auth-panel">
                    <div style="color: var(--text-muted); font-size: 13px; text-align: center; padding: 20px;">
                        No auth data yet
                    </div>
                </div>
            </div>

            <!-- End-to-End Pipeline Panel -->
            <div class="card">
                <div class="card-header">
                    <span class="card-title">End-to-End Pipeline</span>
                    <span class="card-badge">Feature 5</span>
                </div>
                <div class="card-body" id="pipeline-panel">
                    <div style="color: var(--text-muted); font-size: 13px; text-align: center; padding: 20px;">
                        Pipeline: API &rarr; Interceptor &rarr; Rail &rarr; SWIFT &rarr; DB &rarr; Dashboard
                    </div>
                </div>
            </div>
        </div>

        <!-- Vault Operations & Webhook Retry Row -->
        <div class="grid-full">
            <!-- Vault Operations Panel -->
            <div class="card">
                <div class="card-header">
                    <span class="card-title">Vault Operations</span>
                    <span class="card-badge" id="vault-count">0 operations</span>
                </div>
                <div class="card-body" id="vault-panel">
                    <div style="color: var(--text-muted); font-size: 13px; text-align: center; padding: 20px;">
                        No vault operations yet
                    </div>
                </div>
            </div>

            <!-- Webhook Retry Dashboard -->
            <div class="card">
                <div class="card-header">
                    <span class="card-title">Webhook Delivery</span>
                    <span class="card-badge" id="webhook-delivery-count">0 deliveries</span>
                </div>
                <div class="card-body" id="webhook-retry-panel">
                    <div style="color: var(--text-muted); font-size: 13px; text-align: center; padding: 20px;">
                        No webhook deliveries yet
                    </div>
                </div>
            </div>
        </div>

        <!-- Multi-Tenant & Compliance Dashboard Row -->
        <div class="grid-full">
            <!-- Multi-Tenant Workspace Panel -->
            <div class="card">
                <div class="card-header">
                    <span class="card-title">Multi-Tenant Workspaces</span>
                    <span class="card-badge" id="workspace-count">0 tenants</span>
                </div>
                <div class="card-body" id="workspace-panel">
                    <div style="color: var(--text-muted); font-size: 13px; text-align: center; padding: 20px;">
                        No tenant workspaces yet
                    </div>
                </div>
            </div>

            <!-- Compliance Dashboard -->
            <div class="card">
                <div class="card-header">
                    <span class="card-title">Compliance Reporting</span>
                    <span class="card-badge" id="compliance-alert-count">0 alerts</span>
                </div>
                <div class="card-body" id="compliance-panel">
                    <div style="color: var(--text-muted); font-size: 13px; text-align: center; padding: 20px;">
                        No compliance data yet
                    </div>
                </div>
            </div>
        </div>

        <!-- Rate Limiter & Pipeline Orchestrator Row -->
        <div class="grid-full">
            <!-- Rate Limiter Panel -->
            <div class="card">
                <div class="card-header">
                    <span class="card-title">Rate Limiter</span>
                    <span class="card-badge" id="rate-limit-status">ENABLED</span>
                </div>
                <div class="card-body" id="rate-limiter-panel">
                    <div style="color: var(--text-muted); font-size: 13px; text-align: center; padding: 20px;">
                        No rate limit data yet
                    </div>
                </div>
            </div>

            <!-- Pipeline Orchestrator Panel -->
            <div class="card">
                <div class="card-header">
                    <span class="card-title">Pipeline Orchestrator</span>
                    <span class="card-badge" id="pipeline-exec-count">0 executions</span>
                </div>
                <div class="card-body" id="pipeline-orchestrator-panel">
                    <div style="color: var(--text-muted); font-size: 13px; text-align: center; padding: 20px;">
                        No pipeline executions yet
                    </div>
                </div>
            </div>
        </div>

        <!-- gRPC Client SDK Panel -->
        <div class="grid-full">
            <div class="card">
                <div class="card-header">
                    <span class="card-title">gRPC Client SDK</span>
                    <span class="card-badge" id="grpc-client-status">READY</span>
                </div>
                <div class="card-body" id="grpc-client-panel">
                    <div style="color: var(--text-muted); font-size: 13px; text-align: center; padding: 20px;">
                        No gRPC client calls yet
                    </div>
                </div>
            </div>

            <!-- Settlement Confirmations -->
            <div class="card">
                <div class="card-header">
                    <span class="card-title">Settlement Confirmations</span>
                    <span class="card-badge" id="settlement-conf-count">0 confirmations</span>
                </div>
                <div class="card-body" id="settlement-conf-panel">
                    <div style="color: var(--text-muted); font-size: 13px; text-align: center; padding: 20px;">
                        No settlement confirmations yet
                    </div>
                </div>
            </div>
        </div>

        <!-- Round 4 Feature Panels -->
        <div class="grid-full">
            <!-- Vault Manager Panel -->
            <div class="card">
                <div class="card-header">
                    <span class="card-title">Vault Manager</span>
                    <span class="card-badge" id="vault-mgr-count">0 vaults</span>
                </div>
                <div class="card-body" id="vault-mgr-panel">
                    <div style="color: var(--text-muted); font-size: 13px; text-align: center; padding: 20px;">
                        No managed vaults yet
                    </div>
                </div>
            </div>

            <!-- Persistent Pipeline Panel -->
            <div class="card">
                <div class="card-header">
                    <span class="card-title">Persistent Pipeline</span>
                    <span class="card-badge" id="persistent-pl-count">0 executions</span>
                </div>
                <div class="card-body" id="persistent-pipeline-panel">
                    <div style="color: var(--text-muted); font-size: 13px; text-align: center; padding: 20px;">
                        No persistent pipeline executions yet
                    </div>
                </div>
            </div>
        </div>

        <div class="grid-full">
            <!-- Redis Rate Limiter Panel -->
            <div class="card">
                <div class="card-header">
                    <span class="card-title">Redis Rate Limiter</span>
                    <span class="card-badge" id="redis-rl-status">ACTIVE</span>
                </div>
                <div class="card-body" id="redis-rl-panel">
                    <div style="color: var(--text-muted); font-size: 13px; text-align: center; padding: 20px;">
                        No rate limit activity yet
                    </div>
                </div>
            </div>

            <!-- Webhook Delivery Engine Panel -->
            <div class="card">
                <div class="card-header">
                    <span class="card-title">Webhook Delivery Engine</span>
                    <span class="card-badge" id="webhook-engine-count">0 deliveries</span>
                </div>
                <div class="card-body" id="webhook-engine-panel">
                    <div style="color: var(--text-muted); font-size: 13px; text-align: center; padding: 20px;">
                        No webhook deliveries yet
                    </div>
                </div>
            </div>
        </div>

        <div class="grid-full">
            <!-- Tenant Isolation Panel -->
            <div class="card">
                <div class="card-header">
                    <span class="card-title">Tenant Isolation</span>
                    <span class="card-badge" id="tenant-iso-count">0 workspaces</span>
                </div>
                <div class="card-body" id="tenant-iso-panel">
                    <div style="color: var(--text-muted); font-size: 13px; text-align: center; padding: 20px;">
                        No isolated workspaces yet
                    </div>
                </div>
            </div>

            <!-- Compliance Rules Engine Panel -->
            <div class="card">
                <div class="card-header">
                    <span class="card-title">Compliance Rules Engine</span>
                    <span class="card-badge" id="compliance-engine-count">0 screened</span>
                </div>
                <div class="card-body" id="compliance-engine-panel">
                    <div style="color: var(--text-muted); font-size: 13px; text-align: center; padding: 20px;">
                        No compliance screenings yet
                    </div>
                </div>
            </div>
        </div>

        <div class="grid-full">
            <!-- gRPC Proto Service Panel -->
            <div class="card">
                <div class="card-header">
                    <span class="card-title">gRPC Proto Service</span>
                    <span class="card-badge" id="grpc-proto-count">0 protos</span>
                </div>
                <div class="card-body" id="grpc-proto-panel">
                    <div style="color: var(--text-muted); font-size: 13px; text-align: center; padding: 20px;">
                        No proto files generated yet
                    </div>
                </div>
            </div>

            <!-- CI/CD Hardening Panel -->
            <div class="card">
                <div class="card-header">
                    <span class="card-title">CI/CD Pipeline</span>
                    <span class="card-badge" id="cicd-deploy-count">0 deployments</span>
                </div>
                <div class="card-body" id="cicd-panel">
                    <div style="color: var(--text-muted); font-size: 13px; text-align: center; padding: 20px;">
                        No deployments yet
                    </div>
                </div>
            </div>
        </div>

        <!-- Round 5 Feature Panels -->
        <div class="grid-full">
            <!-- Redis Rate Backend Panel -->
            <div class="card">
                <div class="card-header">
                    <span class="card-title">Redis Rate Backend</span>
                    <span class="card-badge" id="redis-backend-status">READY</span>
                </div>
                <div class="card-body" id="redis-backend-panel">
                    <div style="color: var(--text-muted); font-size: 13px; text-align: center; padding: 20px;">
                        No rate backend data yet
                    </div>
                </div>
            </div>

            <!-- PG Round 4 Persistence Panel -->
            <div class="card">
                <div class="card-header">
                    <span class="card-title">PG Round 4 Persistence</span>
                    <span class="card-badge" id="pg-round4-status">PostgreSQL</span>
                </div>
                <div class="card-body" id="pg-round4-panel">
                    <div style="color: var(--text-muted); font-size: 13px; text-align: center; padding: 20px;">
                        No persistence data yet
                    </div>
                </div>
            </div>

            <!-- SQL Round 4 Persistence Panel -->
            <div class="card">
                <div class="card-header">
                    <span class="card-title">SQL Round 4 Persistence</span>
                    <span class="card-badge" id="sql-round4-status">SQL Server</span>
                </div>
                <div class="card-body" id="sql-round4-panel">
                    <div style="color: var(--text-muted); font-size: 13px; text-align: center; padding: 20px;">
                        No persistence data yet
                    </div>
                </div>
            </div>
        </div>

        <div class="grid-full">
            <!-- Webhook Retry Worker Panel -->
            <div class="card">
                <div class="card-header">
                    <span class="card-title">Webhook Retry Worker</span>
                    <span class="card-badge" id="webhook-retry-count">0 retries</span>
                </div>
                <div class="card-body" id="webhook-retry-worker-panel">
                    <div style="color: var(--text-muted); font-size: 13px; text-align: center; padding: 20px;">
                        No retry activity yet
                    </div>
                </div>
            </div>

            <!-- gRPC Runtime Panel -->
            <div class="card">
                <div class="card-header">
                    <span class="card-title">gRPC Runtime</span>
                    <span class="card-badge" id="grpc-runtime-state">STOPPED</span>
                </div>
                <div class="card-body" id="grpc-runtime-panel">
                    <div style="color: var(--text-muted); font-size: 13px; text-align: center; padding: 20px;">
                        No gRPC runtime data yet
                    </div>
                </div>
            </div>
        </div>

        <div class="grid-full">
            <!-- Tenant API Middleware Panel -->
            <div class="card">
                <div class="card-header">
                    <span class="card-title">Tenant API Middleware</span>
                    <span class="card-badge" id="tenant-mw-count">0 requests</span>
                </div>
                <div class="card-body" id="tenant-mw-panel">
                    <div style="color: var(--text-muted); font-size: 13px; text-align: center; padding: 20px;">
                        No tenant middleware data yet
                    </div>
                </div>
            </div>

            <!-- Compliance Dashboard Panel -->
            <div class="card">
                <div class="card-header">
                    <span class="card-title">Compliance Dashboard</span>
                    <span class="card-badge" id="compliance-dash-count">0 screenings</span>
                </div>
                <div class="card-body" id="compliance-dash-panel">
                    <div style="color: var(--text-muted); font-size: 13px; text-align: center; padding: 20px;">
                        No compliance dashboard data yet
                    </div>
                </div>
            </div>
        </div>

        <div class="grid-full">
            <!-- Blue-Green Executor Panel -->
            <div class="card">
                <div class="card-header">
                    <span class="card-title">Blue-Green Executor</span>
                    <span class="card-badge" id="bluegreen-count">0 deployments</span>
                </div>
                <div class="card-body" id="bluegreen-panel">
                    <div style="color: var(--text-muted); font-size: 13px; text-align: center; padding: 20px;">
                        No blue-green deployments yet
                    </div>
                </div>
            </div>

            <!-- E2E Test Harness Panel -->
            <div class="card">
                <div class="card-header">
                    <span class="card-title">E2E Test Harness</span>
                    <span class="card-badge" id="e2e-test-count">0 runs</span>
                </div>
                <div class="card-body" id="e2e-test-panel">
                    <div style="color: var(--text-muted); font-size: 13px; text-align: center; padding: 20px;">
                        No test runs yet
                    </div>
                </div>
            </div>
        </div>
    </div>

        <!-- Round 6 Feature Panels -->
        <div class="grid-full">
            <!-- Azure Infrastructure Panel -->
            <div class="card">
                <div class="card-header">
                    <span class="card-title">Azure Infrastructure</span>
                    <span class="card-badge" id="azure-infra-status">HEALTHY</span>
                </div>
                <div class="card-body" id="azure-infra-panel">
                    <div style="color: var(--text-muted); font-size: 13px; text-align: center; padding: 20px;">
                        No Azure infrastructure data yet
                    </div>
                </div>
            </div>

            <!-- Redis Message Queue Panel -->
            <div class="card">
                <div class="card-header">
                    <span class="card-title">Redis Message Queue</span>
                    <span class="card-badge" id="redis-mq-status">ACTIVE</span>
                </div>
                <div class="card-body" id="redis-mq-panel">
                    <div style="color: var(--text-muted); font-size: 13px; text-align: center; padding: 20px;">
                        No message queue data yet
                    </div>
                </div>
            </div>
        </div>

        <div class="grid-full">
            <!-- Security Hardening Panel -->
            <div class="card">
                <div class="card-header">
                    <span class="card-title">Security Hardening</span>
                    <span class="card-badge" id="security-event-count">0 events</span>
                </div>
                <div class="card-body" id="security-panel">
                    <div style="color: var(--text-muted); font-size: 13px; text-align: center; padding: 20px;">
                        No security events yet
                    </div>
                </div>
            </div>

            <!-- Observability Panel -->
            <div class="card">
                <div class="card-header">
                    <span class="card-title">Observability</span>
                    <span class="card-badge" id="obs-metric-count">0 metrics</span>
                </div>
                <div class="card-body" id="observability-panel">
                    <div style="color: var(--text-muted); font-size: 13px; text-align: center; padding: 20px;">
                        No observability data yet
                    </div>
                </div>
            </div>
        </div>

        <div class="grid-full">
            <!-- Bank Onboarding Automation Panel -->
            <div class="card">
                <div class="card-header">
                    <span class="card-title">Bank Onboarding Automation</span>
                    <span class="card-badge" id="onboard-auto-count">0 banks</span>
                </div>
                <div class="card-body" id="onboard-auto-panel">
                    <div style="color: var(--text-muted); font-size: 13px; text-align: center; padding: 20px;">
                        No bank onboarding data yet
                    </div>
                </div>
            </div>

            <!-- Load Testing Panel -->
            <div class="card">
                <div class="card-header">
                    <span class="card-title">Load Testing &amp; Performance</span>
                    <span class="card-badge" id="loadtest-count">0 results</span>
                </div>
                <div class="card-body" id="loadtest-panel">
                    <div style="color: var(--text-muted); font-size: 13px; text-align: center; padding: 20px;">
                        No load test data yet
                    </div>
                </div>
            </div>
        </div>
    </div>

    <div class="footer">
        KoreNet Financial Operations Platform &middot; Kore Collective Pty Ltd &middot; v7.7.7
        &middot; Generated {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')}
    </div>

    <!-- Transaction Detail Modal -->
    <div class="modal-overlay" id="modal-overlay">
        <div class="modal">
            <div class="modal-header">
                <span class="card-title" id="modal-title">Transaction Details</span>
                <button class="modal-close" onclick="closeModal()">&times;</button>
            </div>
            <div id="modal-body"></div>
        </div>
    </div>

    <script>
        const API_BASE = window.location.origin;
        let refreshTimer = null;

        function escapeHtml(str) {{
            if (str === null || str === undefined) return '';
            return String(str)
                .replace(/&/g, '&amp;')
                .replace(/</g, '&lt;')
                .replace(/>/g, '&gt;')
                .replace(/"/g, '&quot;')
                .replace(/'/g, '&#039;');
        }}

        function getAuthHeaders() {{
            // Dashboard endpoints are authenticated — resolve a bearer token
            // from ?token=/?api_key= (persisted), window.KORENET_DASHBOARD_TOKEN,
            // or localStorage 'korenet_token'.
            const params = new URLSearchParams(window.location.search);
            const urlToken = params.get('token') || params.get('api_key');
            if (urlToken) {{
                try {{ localStorage.setItem('korenet_token', urlToken); }} catch (e) {{}}
            }}
            let token = urlToken || (window.KORENET_DASHBOARD_TOKEN || '');
            if (!token) {{
                try {{ token = localStorage.getItem('korenet_token') || ''; }} catch (e) {{ token = ''; }}
            }}
            const headers = {{}};
            if (token) headers['Authorization'] = 'Bearer ' + token;
            return headers;
        }}

        async function fetchDashboardData() {{
            try {{
                const resp = await fetch(API_BASE + '/dashboard/data', {{ headers: getAuthHeaders() }});
                if (resp.status === 401 || resp.status === 403) throw new Error(
                    'Authentication required — provide ?token=<bearer> or set localStorage korenet_token ' +
                    '(or set KORENET_DASHBOARD_PUBLIC=true for dev)');
                if (!resp.ok) throw new Error('API error');
                const data = await resp.json();
                updateDashboard(data);
                document.getElementById('last-refresh').textContent =
                    'Updated ' + new Date().toLocaleTimeString();
            }} catch (err) {{
                document.getElementById('last-refresh').textContent = 'Error: ' + err.message;
            }}
        }}

        function updateDashboard(data) {{
            // Stats
            document.getElementById('total-txns').textContent = data.total_transactions;
            document.getElementById('settled-count').textContent = data.settled_count;
            document.getElementById('failed-count').textContent = data.failed_count;

            const rate = data.total_transactions > 0
                ? ((data.settled_count / data.total_transactions) * 100).toFixed(1) + '%'
                : '-';
            document.getElementById('success-rate').textContent = rate;

            // Connector count
            const rh = data.rail_health || {{}};
            document.getElementById('connector-count').textContent =
                rh.connected_connectors || 0;

            // System status
            const dot = document.getElementById('system-dot');
            const statusEl = document.getElementById('system-status');
            statusEl.textContent = data.system_status || 'UNKNOWN';
            dot.className = 'status-dot ' +
                (data.system_status === 'OPERATIONAL' ? 'green' : 'yellow');

            // Transaction feed
            updateTransactionTable(data.recent_transactions || []);
            document.getElementById('txn-feed-count').textContent =
                data.total_transactions + ' transactions';

            // Connector grid
            updateConnectorGrid(rh.connectors || {{}});

            // State distribution
            updateStateDistribution(data.state_distribution || {{}}, data.total_transactions);

            // Module panels
            updateOnboardingPanel(data.onboarding || {{}});
            updateTopologyPanel(data.topology || {{}});
            updateSWIFTPanel(data.swift_trackers || {{}});
            updateDatabasePanel(data.database || {{}});
            updateMonitoringPanel(data.monitoring || {{}});
            updateFXPanel(data.fx_settlement || {{}});
            updateAuthPanel(data.auth || {{}});
            updatePipelinePanel(data);

            // New feature panels
            updateVaultPanel(data.vault_operations || {{}});
            updateWebhookRetryPanel(data.webhooks || {{}});
            updateWorkspacePanel(data.tenants || {{}});
            updateCompliancePanel(data.compliance_reporting || {{}});
            updateRateLimiterPanel(data.rate_limiter || {{}});
            updatePipelineOrchestratorPanel(data.pipeline || {{}});
            updateGrpcClientPanel(data.grpc_client || {{}});
            updateSettlementConfPanel(data.settlement_confirmations || {{}});

            // Round 4 panels
            updateVaultMgrPanel(data.vault_manager || {{}});
            updatePersistentPipelinePanel(data.persistent_pipeline || {{}});
            updateRedisRLPanel(data.redis_rate_limiter || {{}});
            updateWebhookEnginePanel(data.webhook_engine || {{}});
            updateTenantIsoPanel(data.tenant_isolation || {{}});
            updateComplianceEnginePanel(data.compliance_engine || {{}});
            updateGrpcProtoPanel(data.grpc_protos || {{}});
            updateCICDPanel(data.cicd || {{}});

            // Round 5 panels
            updateRedisBackendPanel(data.redis_rate_backend || {{}});
            updatePGRound4Panel(data.pg_round4 || {{}});
            updateSqlRound4Panel(data.sql_round4 || {{}});
            updateWebhookRetryWorkerPanel(data.webhook_retry || {{}});
            updateGrpcRuntimePanel(data.grpc_runtime || {{}});
            updateTenantMWPanel(data.tenant_middleware || {{}});
            updateComplianceDashPanel(data.compliance_dashboard || {{}});
            updateBlueGreenPanel(data.bluegreen_executor || {{}});
            updateE2ETestPanel(data.e2e_test_harness || {{}});

            // Round 6 panels
            updateAzureInfraPanel(data.azure_infrastructure || {{}});
            updateRedisMQPanel(data.redis_message_queue || {{}});
            updateSecurityPanel(data.security_hardening || {{}});
            updateObservabilityPanel(data.observability || {{}});
            updateOnboardAutoPanel(data.onboarding_automation || {{}});
            updateLoadTestPanel(data.load_testing || {{}});
        }}

        function updateTransactionTable(txns) {{
            const tbody = document.getElementById('txn-table-body');
            if (txns.length === 0) {{
                tbody.innerHTML = '<tr><td colspan="7" style="text-align:center;color:var(--text-muted);padding:40px;">No transactions yet</td></tr>';
                return;
            }}

            tbody.innerHTML = txns.map(t => {{
                const stateClass = t.state === 'FINAL_SETTLED' ? 'settled'
                    : t.state === 'FAILED' ? 'failed' : 'processing';
                const shortId = escapeHtml(t.kore_id.substring(0, 20)) + '...';
                const time = new Date(t.created_at).toLocaleTimeString();
                const safeKoreId = escapeHtml(t.kore_id).replace(/'/g, "\\'");
                return `<tr onclick="showDetail('${{safeKoreId}}')" style="cursor:pointer">
                    <td class="kore-id">${{shortId}}</td>
                    <td><span class="state-badge ${{stateClass}}">${{escapeHtml(t.state)}}</span></td>
                    <td class="amount">R${{t.amount.toFixed(2)}} ${{escapeHtml(t.currency)}}</td>
                    <td>${{escapeHtml(t.sender_name)}}</td>
                    <td>${{escapeHtml(t.beneficiary_name)}}</td>
                    <td>${{escapeHtml(t.payment_type)}}</td>
                    <td>${{time}}</td>
                </tr>`;
            }}).join('');
        }}

        function updateConnectorGrid(connectors) {{
            const grid = document.getElementById('connector-grid');
            const entries = Object.entries(connectors);
            if (entries.length === 0) {{
                grid.innerHTML = '<div class="connector-item"><div class="connector-name" style="color:var(--text-muted)">No connectors</div></div>';
                return;
            }}

            grid.innerHTML = entries.map(([bic, info]) => {{
                const connected = info.connected;
                const bankName = info.bank_name || bic;
                return `<div class="connector-item">
                    <div class="connector-name">${{escapeHtml(bankName)}}</div>
                    <div class="connector-bic">${{escapeHtml(bic)}}</div>
                    <div class="connector-status ${{connected ? 'connected' : 'disconnected'}}">
                        ${{connected ? 'CONNECTED' : 'DISCONNECTED'}}
                    </div>
                </div>`;
            }}).join('');
        }}

        function updateStateDistribution(dist, total) {{
            const container = document.getElementById('state-distribution');
            const entries = Object.entries(dist).sort((a, b) => b[1] - a[1]);

            if (entries.length === 0) {{
                container.innerHTML = '<div style="color:var(--text-muted);font-size:13px;text-align:center;padding:20px;">No data yet</div>';
                return;
            }}

            const colors = {{
                'FINAL_SETTLED': 'var(--accent-green)',
                'FAILED': 'var(--accent-red)',
                'BLOCKED': 'var(--accent-yellow)',
            }};

            container.innerHTML = entries.map(([state, count]) => {{
                const pct = total > 0 ? (count / total * 100) : 0;
                const color = colors[state] || 'var(--accent-blue)';
                return `<div class="state-bar">
                    <span class="state-bar-label">${{escapeHtml(state)}}</span>
                    <div class="state-bar-track">
                        <div class="state-bar-fill" style="width:${{pct}}%;background:${{color}}"></div>
                    </div>
                    <span class="state-bar-count">${{count}}</span>
                </div>`;
            }}).join('');
        }}

        function updateOnboardingPanel(ob) {{
            const panel = document.getElementById('onboarding-panel');
            const countEl = document.getElementById('onboarding-count');
            const total = ob.total_banks || 0;
            countEl.textContent = total + ' banks';

            if (total === 0) {{
                panel.innerHTML = '<div style="color:var(--text-muted);font-size:13px;text-align:center;padding:20px;">No onboarding data yet. Use POST /api/v1/onboarding/sa-banks to initiate.</div>';
                return;
            }}

            const byPhase = ob.by_phase || {{}};
            const byStatus = ob.by_status || {{}};
            let html = '<div style="display:grid;grid-template-columns:1fr 1fr;gap:12px;">';
            html += '<div><div style="font-size:11px;color:var(--text-muted);margin-bottom:6px;">BY PHASE</div>';
            Object.entries(byPhase).forEach(([phase, count]) => {{
                html += `<div style="display:flex;justify-content:space-between;font-size:12px;padding:2px 0;"><span>${{escapeHtml(phase)}}</span><span style="color:var(--accent-blue)">${{count}}</span></div>`;
            }});
            html += '</div><div><div style="font-size:11px;color:var(--text-muted);margin-bottom:6px;">BY STATUS</div>';
            Object.entries(byStatus).forEach(([status, count]) => {{
                const color = status === 'COMPLETED' ? 'var(--accent-green)' : status === 'BLOCKED' ? 'var(--accent-red)' : 'var(--accent-yellow)';
                html += `<div style="display:flex;justify-content:space-between;font-size:12px;padding:2px 0;"><span>${{escapeHtml(status)}}</span><span style="color:${{color}}">${{count}}</span></div>`;
            }});
            html += '</div></div>';
            panel.innerHTML = html;
        }}

        function updateTopologyPanel(tp) {{
            const panel = document.getElementById('topology-panel');
            const countEl = document.getElementById('corridor-count');
            const total = tp.total_corridors || 0;
            countEl.textContent = total + ' corridors';

            if (total === 0) {{
                panel.innerHTML = '<div style="color:var(--text-muted);font-size:13px;text-align:center;padding:20px;">No corridor data yet. Use POST /api/v1/topology/sadc to create SADC corridors.</div>';
                return;
            }}

            const byStatus = tp.by_status || {{}};
            const byRegion = tp.by_region || {{}};
            let html = '<div style="display:grid;grid-template-columns:1fr 1fr;gap:12px;">';
            html += '<div><div style="font-size:11px;color:var(--text-muted);margin-bottom:6px;">BY STATUS</div>';
            Object.entries(byStatus).forEach(([status, count]) => {{
                const color = status === 'LIVE' ? 'var(--accent-green)' : status === 'INTEGRATION_READY' ? 'var(--accent-blue)' : 'var(--accent-yellow)';
                html += `<div style="display:flex;justify-content:space-between;font-size:12px;padding:2px 0;"><span>${{escapeHtml(status)}}</span><span style="color:${{color}}">${{count}}</span></div>`;
            }});
            html += '</div><div><div style="font-size:11px;color:var(--text-muted);margin-bottom:6px;">BY REGION</div>';
            Object.entries(byRegion).forEach(([region, count]) => {{
                html += `<div style="display:flex;justify-content:space-between;font-size:12px;padding:2px 0;"><span>${{escapeHtml(region)}}</span><span style="color:var(--accent-purple)">${{count}}</span></div>`;
            }});
            html += '</div></div>';
            panel.innerHTML = html;
        }}

        function updateSWIFTPanel(sw) {{
            const panel = document.getElementById('swift-panel');
            const countEl = document.getElementById('swift-count');
            const total = sw.total || 0;
            countEl.textContent = total + ' trackers';

            if (total === 0) {{
                panel.innerHTML = '<div style="color:var(--text-muted);font-size:13px;text-align:center;padding:20px;">No SWIFT trackers yet. Process a SWIFT payment to generate trackers.</div>';
                return;
            }}

            const active = sw.active || 0;
            const completed = sw.completed || 0;
            const rejected = sw.rejected || 0;
            let html = '<div style="display:grid;grid-template-columns:1fr 1fr 1fr;gap:8px;text-align:center;">';
            html += `<div><div style="font-size:20px;font-weight:700;color:var(--accent-yellow)">${{active}}</div><div style="font-size:11px;color:var(--text-muted)">Active</div></div>`;
            html += `<div><div style="font-size:20px;font-weight:700;color:var(--accent-green)">${{completed}}</div><div style="font-size:11px;color:var(--text-muted)">Completed</div></div>`;
            html += `<div><div style="font-size:20px;font-weight:700;color:var(--accent-red)">${{rejected}}</div><div style="font-size:11px;color:var(--text-muted)">Rejected</div></div>`;
            html += '</div>';
            panel.innerHTML = html;
        }}

        function updateDatabasePanel(db) {{
            const panel = document.getElementById('database-panel');
            const backendEl = document.getElementById('db-backend');
            backendEl.textContent = db.backend || 'SQLite';

            const stats = [
                ['Transactions', db.total_transactions || 0],
                ['Ledger Records', db.total_ledger_records || 0],
                ['Audit Trail', db.total_audit_entries || 0],
                ['Bank Slips', db.total_bank_slips || 0],
                ['Dispatches', db.total_dispatches || 0],
            ];

            let html = '';
            stats.forEach(([label, count]) => {{
                html += `<div style="display:flex;justify-content:space-between;padding:4px 0;border-bottom:1px solid rgba(55,65,81,0.3);font-size:13px;">
                    <span style="color:var(--text-secondary)">${{escapeHtml(label)}}</span>
                    <span style="font-weight:600;color:var(--accent-blue)">${{count}}</span>
                </div>`;
            }});
            panel.innerHTML = html;
        }}

        function updateMonitoringPanel(mon) {{
            const panel = document.getElementById('monitoring-panel');
            const statusEl = document.getElementById('monitoring-status');
            const status = mon.status || 'HEALTHY';
            statusEl.textContent = status;
            statusEl.style.background = status === 'CRITICAL' ? 'rgba(239,68,68,0.15)'
                : status === 'WARNING' ? 'rgba(245,158,11,0.15)' : 'rgba(16,185,129,0.15)';
            statusEl.style.color = status === 'CRITICAL' ? 'var(--accent-red)'
                : status === 'WARNING' ? 'var(--accent-yellow)' : 'var(--accent-green)';

            const metrics = mon.metrics || {{}};
            const alerts = mon.alerts || {{}};
            let html = '<div style="display:grid;grid-template-columns:1fr 1fr;gap:12px;">';
            html += '<div><div style="font-size:11px;color:var(--text-muted);margin-bottom:6px;">METRICS</div>';
            const metricItems = [
                ['Success Rate', ((metrics.success_rate || 0) * 100).toFixed(1) + '%'],
                ['Failure Rate', ((metrics.failure_rate || 0) * 100).toFixed(1) + '%'],
                ['Latency P95', (metrics.latency_p95 || 0).toFixed(0) + 'ms'],
                ['Throughput', metrics.throughput || 0],
            ];
            metricItems.forEach(([label, value]) => {{
                html += '<div style="display:flex;justify-content:space-between;font-size:12px;padding:2px 0;"><span>' + escapeHtml(label) + '</span><span style="color:var(--accent-cyan)">' + escapeHtml(String(value)) + '</span></div>';
            }});
            html += '</div><div><div style="font-size:11px;color:var(--text-muted);margin-bottom:6px;">ALERTS</div>';
            html += '<div style="display:flex;justify-content:space-between;font-size:12px;padding:2px 0;"><span>Open</span><span style="color:var(--accent-yellow)">' + (alerts.open || 0) + '</span></div>';
            html += '<div style="display:flex;justify-content:space-between;font-size:12px;padding:2px 0;"><span>Critical</span><span style="color:var(--accent-red)">' + (alerts.critical || 0) + '</span></div>';
            html += '<div style="display:flex;justify-content:space-between;font-size:12px;padding:2px 0;"><span>Total</span><span style="color:var(--accent-blue)">' + (alerts.total || 0) + '</span></div>';
            html += '<div style="display:flex;justify-content:space-between;font-size:12px;padding:2px 0;"><span>Rules</span><span style="color:var(--accent-purple)">' + (mon.enabled_rules || 0) + '</span></div>';
            html += '</div></div>';
            panel.innerHTML = html;
        }}

        function updateFXPanel(fx) {{
            const panel = document.getElementById('fx-panel');
            const countEl = document.getElementById('fx-count');
            const total = fx.total_settlements || 0;
            countEl.textContent = total + ' settlements';

            let html = '<div style="display:grid;grid-template-columns:1fr 1fr;gap:12px;">';
            html += '<div><div style="font-size:11px;color:var(--text-muted);margin-bottom:6px;">OVERVIEW</div>';
            html += '<div style="display:flex;justify-content:space-between;font-size:12px;padding:2px 0;"><span>Settlements</span><span style="color:var(--accent-blue)">' + total + '</span></div>';
            html += '<div style="display:flex;justify-content:space-between;font-size:12px;padding:2px 0;"><span>Quotes</span><span style="color:var(--accent-cyan)">' + (fx.total_quotes || 0) + '</span></div>';
            html += '<div style="display:flex;justify-content:space-between;font-size:12px;padding:2px 0;"><span>Currencies</span><span style="color:var(--accent-purple)">' + (fx.supported_currencies || 0) + '</span></div>';
            html += '<div style="display:flex;justify-content:space-between;font-size:12px;padding:2px 0;"><span>Rate Source</span><span style="color:var(--accent-green)">' + escapeHtml(fx.rate_source || 'INTERNAL') + '</span></div>';
            html += '</div><div><div style="font-size:11px;color:var(--text-muted);margin-bottom:6px;">CORRIDOR FEES (BPS)</div>';
            const fees = fx.corridor_fees_bps || {{}};
            Object.entries(fees).forEach(([corridor, bps]) => {{
                html += '<div style="display:flex;justify-content:space-between;font-size:12px;padding:2px 0;"><span>' + escapeHtml(corridor) + '</span><span style="color:var(--accent-yellow)">' + bps + ' bps</span></div>';
            }});
            html += '</div></div>';
            panel.innerHTML = html;
        }}

        function updateAuthPanel(auth) {{
            const panel = document.getElementById('auth-panel');
            const countEl = document.getElementById('auth-user-count');
            const total = auth.total_users || 0;
            countEl.textContent = total + ' users';

            let html = '<div style="display:grid;grid-template-columns:1fr 1fr;gap:12px;">';
            html += '<div><div style="font-size:11px;color:var(--text-muted);margin-bottom:6px;">USERS</div>';
            html += '<div style="display:flex;justify-content:space-between;font-size:12px;padding:2px 0;"><span>Total</span><span style="color:var(--accent-blue)">' + total + '</span></div>';
            html += '<div style="display:flex;justify-content:space-between;font-size:12px;padding:2px 0;"><span>Active</span><span style="color:var(--accent-green)">' + (auth.active_users || 0) + '</span></div>';
            html += '<div style="display:flex;justify-content:space-between;font-size:12px;padding:2px 0;"><span>API Keys</span><span style="color:var(--accent-cyan)">' + (auth.total_api_keys || 0) + '</span></div>';
            html += '</div><div><div style="font-size:11px;color:var(--text-muted);margin-bottom:6px;">SECURITY</div>';
            html += '<div style="display:flex;justify-content:space-between;font-size:12px;padding:2px 0;"><span>Revoked Tokens</span><span style="color:var(--accent-red)">' + (auth.revoked_tokens || 0) + '</span></div>';
            html += '<div style="display:flex;justify-content:space-between;font-size:12px;padding:2px 0;"><span>Active Refresh</span><span style="color:var(--accent-yellow)">' + (auth.active_refresh_tokens || 0) + '</span></div>';
            html += '<div style="display:flex;justify-content:space-between;font-size:12px;padding:2px 0;"><span>Recent Failures</span><span style="color:var(--accent-red)">' + (auth.recent_failures || 0) + '</span></div>';
            const roles = auth.roles || {{}};
            Object.entries(roles).forEach(([role, count]) => {{
                if (count > 0) html += '<div style="display:flex;justify-content:space-between;font-size:12px;padding:2px 0;"><span>' + escapeHtml(role) + '</span><span style="color:var(--accent-purple)">' + count + '</span></div>';
            }});
            html += '</div></div>';
            panel.innerHTML = html;
        }}

        function updatePipelinePanel(data) {{
            const panel = document.getElementById('pipeline-panel');
            const total = data.total_transactions || 0;
            const settled = data.settled_count || 0;
            const failed = data.failed_count || 0;
            const mon = data.monitoring || {{}};
            const metrics = mon.metrics || {{}};

            let html = '<div style="display:grid;grid-template-columns:repeat(4,1fr);gap:8px;text-align:center;">';
            html += '<div><div style="font-size:18px;font-weight:700;color:var(--accent-blue)">' + total + '</div><div style="font-size:10px;color:var(--text-muted)">Processed</div></div>';
            html += '<div><div style="font-size:18px;font-weight:700;color:var(--accent-green)">' + settled + '</div><div style="font-size:10px;color:var(--text-muted)">Settled</div></div>';
            html += '<div><div style="font-size:18px;font-weight:700;color:var(--accent-red)">' + failed + '</div><div style="font-size:10px;color:var(--text-muted)">Failed</div></div>';
            html += '<div><div style="font-size:18px;font-weight:700;color:var(--accent-cyan)">' + ((metrics.success_rate || 0) * 100).toFixed(0) + '%</div><div style="font-size:10px;color:var(--text-muted)">Success</div></div>';
            html += '</div>';
            html += '<div style="margin-top:12px;font-size:11px;color:var(--text-muted);text-align:center;">API &rarr; Interceptor &rarr; Rail Dispatch &rarr; SWIFT &rarr; DB Persist &rarr; Monitor &rarr; Dashboard</div>';
            panel.innerHTML = html;
        }}

        function updateVaultPanel(vault) {{
            const panel = document.getElementById('vault-panel');
            const countEl = document.getElementById('vault-count');
            const total = vault.total || 0;
            countEl.textContent = total + ' operations';
            if (total === 0) {{
                panel.innerHTML = '<div style="color:var(--text-muted);font-size:13px;text-align:center;padding:20px;">No vault operations yet</div>';
                return;
            }}
            let html = '<div style="display:grid;grid-template-columns:1fr 1fr 1fr;gap:8px;text-align:center;">';
            html += '<div><div style="font-size:20px;font-weight:700;color:var(--accent-green)">' + (vault.releases || 0) + '</div><div style="font-size:10px;color:var(--text-muted)">Fund Releases</div></div>';
            html += '<div><div style="font-size:20px;font-weight:700;color:var(--accent-blue)">' + (vault.syncs || 0) + '</div><div style="font-size:10px;color:var(--text-muted)">Master Syncs</div></div>';
            html += '<div><div style="font-size:20px;font-weight:700;color:var(--accent-purple)">' + total + '</div><div style="font-size:10px;color:var(--text-muted)">Total Ops</div></div>';
            html += '</div>';
            panel.innerHTML = html;
        }}

        function updateWebhookRetryPanel(wh) {{
            const panel = document.getElementById('webhook-retry-panel');
            const countEl = document.getElementById('webhook-delivery-count');
            const total = wh.total_deliveries || 0;
            countEl.textContent = total + ' deliveries';
            if (total === 0) {{
                panel.innerHTML = '<div style="color:var(--text-muted);font-size:13px;text-align:center;padding:20px;">No webhook deliveries yet</div>';
                return;
            }}
            let html = '<div style="display:grid;grid-template-columns:1fr 1fr 1fr;gap:8px;text-align:center;">';
            html += '<div><div style="font-size:20px;font-weight:700;color:var(--accent-green)">' + (wh.delivered || 0) + '</div><div style="font-size:10px;color:var(--text-muted)">Delivered</div></div>';
            html += '<div><div style="font-size:20px;font-weight:700;color:var(--accent-red)">' + (wh.failed || 0) + '</div><div style="font-size:10px;color:var(--text-muted)">Failed</div></div>';
            html += '<div><div style="font-size:20px;font-weight:700;color:var(--accent-yellow)">' + ((wh.total_deliveries || 0) - (wh.delivered || 0) - (wh.failed || 0)) + '</div><div style="font-size:10px;color:var(--text-muted)">Pending Retry</div></div>';
            html += '</div>';
            panel.innerHTML = html;
        }}

        function updateWorkspacePanel(tenants) {{
            const panel = document.getElementById('workspace-panel');
            const countEl = document.getElementById('workspace-count');
            const total = tenants.total_tenants || 0;
            countEl.textContent = total + ' tenants';
            if (total === 0) {{
                panel.innerHTML = '<div style="color:var(--text-muted);font-size:13px;text-align:center;padding:20px;">No tenant workspaces yet</div>';
                return;
            }}
            let html = '<div style="display:grid;grid-template-columns:1fr 1fr;gap:12px;">';
            html += '<div><div style="font-size:11px;color:var(--text-muted);margin-bottom:6px;">STATUS</div>';
            html += '<div style="display:flex;justify-content:space-between;font-size:12px;padding:2px 0;"><span>Active</span><span style="color:var(--accent-green)">' + (tenants.active || 0) + '</span></div>';
            html += '<div style="display:flex;justify-content:space-between;font-size:12px;padding:2px 0;"><span>Suspended</span><span style="color:var(--accent-red)">' + (tenants.suspended || 0) + '</span></div>';
            html += '</div><div><div style="font-size:11px;color:var(--text-muted);margin-bottom:6px;">KEYS</div>';
            html += '<div style="display:flex;justify-content:space-between;font-size:12px;padding:2px 0;"><span>API Keys</span><span style="color:var(--accent-cyan)">' + (tenants.total_api_keys || 0) + '</span></div>';
            html += '</div></div>';
            panel.innerHTML = html;
        }}

        function updateCompliancePanel(comp) {{
            const panel = document.getElementById('compliance-panel');
            const countEl = document.getElementById('compliance-alert-count');
            const total = comp.total_alerts || 0;
            countEl.textContent = total + ' alerts';
            if (total === 0) {{
                panel.innerHTML = '<div style="color:var(--text-muted);font-size:13px;text-align:center;padding:20px;">No compliance data yet</div>';
                return;
            }}
            let html = '<div style="display:grid;grid-template-columns:1fr 1fr;gap:12px;">';
            html += '<div><div style="font-size:11px;color:var(--text-muted);margin-bottom:6px;">ALERT TYPES</div>';
            const types = comp.by_type || {{}};
            Object.entries(types).forEach(([type, count]) => {{
                html += '<div style="display:flex;justify-content:space-between;font-size:12px;padding:2px 0;"><span>' + escapeHtml(type) + '</span><span style="color:var(--accent-purple)">' + count + '</span></div>';
            }});
            html += '</div><div><div style="font-size:11px;color:var(--text-muted);margin-bottom:6px;">RISK</div>';
            const riskLevel = comp.overall_risk || 'LOW';
            const riskColor = riskLevel === 'HIGH' || riskLevel === 'CRITICAL' ? 'var(--accent-red)' : riskLevel === 'MEDIUM' ? 'var(--accent-yellow)' : 'var(--accent-green)';
            html += '<div style="display:flex;justify-content:space-between;font-size:12px;padding:2px 0;"><span>Overall</span><span style="color:' + riskColor + '">' + escapeHtml(riskLevel) + '</span></div>';
            html += '<div style="display:flex;justify-content:space-between;font-size:12px;padding:2px 0;"><span>Unresolved</span><span style="color:var(--accent-yellow)">' + (comp.unresolved_alerts || 0) + '</span></div>';
            html += '<div style="display:flex;justify-content:space-between;font-size:12px;padding:2px 0;"><span>High Risk</span><span style="color:var(--accent-red)">' + (comp.high_risk_alerts || 0) + '</span></div>';
            html += '</div></div>';
            panel.innerHTML = html;
        }}

        function updateRateLimiterPanel(rl) {{
            const panel = document.getElementById('rate-limiter-panel');
            const statusEl = document.getElementById('rate-limit-status');
            statusEl.textContent = rl.enabled ? 'ENABLED' : 'DISABLED';
            statusEl.style.background = rl.enabled ? 'rgba(16,185,129,0.15)' : 'rgba(239,68,68,0.15)';
            statusEl.style.color = rl.enabled ? 'var(--accent-green)' : 'var(--accent-red)';
            const groups = rl.groups || {{}};
            const entries = Object.entries(groups);
            if (entries.length === 0) {{
                panel.innerHTML = '<div style="color:var(--text-muted);font-size:13px;text-align:center;padding:20px;">No rate limit data yet</div>';
                return;
            }}
            let html = '<div style="font-size:11px;color:var(--text-muted);margin-bottom:6px;">GROUPS</div>';
            entries.forEach(([name, info]) => {{
                const rejected = info.total_rejected || 0;
                const total = info.total_requests || 0;
                const rateColor = rejected > 0 ? 'var(--accent-red)' : 'var(--accent-green)';
                html += '<div style="display:flex;justify-content:space-between;font-size:12px;padding:3px 0;border-bottom:1px solid rgba(55,65,81,0.3);"><span>' + escapeHtml(name) + '</span><span style="color:' + rateColor + '">' + total + ' req / ' + rejected + ' rej</span></div>';
            }});
            panel.innerHTML = html;
        }}

        function updatePipelineOrchestratorPanel(pl) {{
            const panel = document.getElementById('pipeline-orchestrator-panel');
            const countEl = document.getElementById('pipeline-exec-count');
            const total = pl.total_executed || 0;
            countEl.textContent = total + ' executions';
            if (total === 0) {{
                panel.innerHTML = '<div style="color:var(--text-muted);font-size:13px;text-align:center;padding:20px;">No pipeline executions yet</div>';
                return;
            }}
            let html = '<div style="display:grid;grid-template-columns:1fr 1fr 1fr;gap:8px;text-align:center;">';
                        html += '<div><div style="font-size:20px;font-weight:700;color:var(--accent-green)">' + (pl.total_succeeded || 0) + '</div><div style="font-size:10px;color:var(--text-muted)">Completed</div></div>';
                        html += '<div><div style="font-size:20px;font-weight:700;color:var(--accent-red)">' + (pl.total_failed || 0) + '</div><div style="font-size:10px;color:var(--text-muted)">Failed</div></div>';
                        html += '<div><div style="font-size:20px;font-weight:700;color:var(--accent-cyan)">' + (pl.success_rate * 100).toFixed(1) + '%</div><div style="font-size:10px;color:var(--text-muted)">Success Rate</div></div>';
            html += '</div>';
            if (pl.avg_duration_ms) {{
                html += '<div style="text-align:center;margin-top:8px;font-size:12px;color:var(--text-secondary);">Avg Duration: ' + pl.avg_duration_ms.toFixed(0) + 'ms</div>';
            }}
            panel.innerHTML = html;
        }}

        function updateGrpcClientPanel(grpc) {{
            const panel = document.getElementById('grpc-client-panel');
            const statusEl = document.getElementById('grpc-client-status');
            statusEl.textContent = grpc.total_calls > 0 && grpc.error_rate < 1.0 ? 'ACTIVE' : 'READY';
            const total = grpc.total_calls || 0;
            if (total === 0) {{
                panel.innerHTML = '<div style="color:var(--text-muted);font-size:13px;text-align:center;padding:20px;">No gRPC client calls yet</div>';
                return;
            }}
            let html = '<div style="display:grid;grid-template-columns:1fr 1fr 1fr 1fr;gap:8px;text-align:center;">';
            html += '<div><div style="font-size:18px;font-weight:700;color:var(--accent-blue)">' + total + '</div><div style="font-size:10px;color:var(--text-muted)">Total Calls</div></div>';
                        html += '<div><div style="font-size:18px;font-weight:700;color:var(--accent-green)">' + (grpc.success_count || 0) + '</div><div style="font-size:10px;color:var(--text-muted)">Success</div></div>';
                        html += '<div><div style="font-size:18px;font-weight:700;color:var(--accent-red)">' + (grpc.error_count || 0) + '</div><div style="font-size:10px;color:var(--text-muted)">Failed</div></div>';
            html += '<div><div style="font-size:18px;font-weight:700;color:var(--accent-cyan)">' + (grpc.avg_latency_ms || 0).toFixed(0) + 'ms</div><div style="font-size:10px;color:var(--text-muted)">Avg Latency</div></div>';
            html += '</div>';
            panel.innerHTML = html;
        }}

        function updateSettlementConfPanel(sc) {{
            const panel = document.getElementById('settlement-conf-panel');
            const countEl = document.getElementById('settlement-conf-count');
            const total = sc.total || 0;
            countEl.textContent = total + ' confirmations';
            if (total === 0) {{
                panel.innerHTML = '<div style="color:var(--text-muted);font-size:13px;text-align:center;padding:20px;">No settlement confirmations yet</div>';
                return;
            }}
            let html = '<div style="display:grid;grid-template-columns:1fr 1fr;gap:8px;text-align:center;">';
            html += '<div><div style="font-size:20px;font-weight:700;color:var(--accent-green)">' + (sc.confirmed || 0) + '</div><div style="font-size:10px;color:var(--text-muted)">Confirmed</div></div>';
            html += '<div><div style="font-size:20px;font-weight:700;color:var(--accent-yellow)">' + (total - (sc.confirmed || 0)) + '</div><div style="font-size:10px;color:var(--text-muted)">Pending</div></div>';
            html += '</div>';
            panel.innerHTML = html;
        }}

        // Round 4 panel update functions
        function updateVaultMgrPanel(vm) {{
            const panel = document.getElementById('vault-mgr-panel');
            const countEl = document.getElementById('vault-mgr-count');
            if (!panel || !vm) return;
            const total = vm.total_vaults || 0;
            countEl.textContent = total + ' vaults';
            if (total === 0) return;
            let html = '<div style="display:grid;grid-template-columns:1fr 1fr 1fr;gap:8px;text-align:center;">';
            html += '<div><div style="font-size:20px;font-weight:700;color:var(--accent-blue)">' + total + '</div><div style="font-size:10px;color:var(--text-muted)">Vaults</div></div>';
            html += '<div><div style="font-size:20px;font-weight:700;color:var(--accent-green)">' + (vm.total_operations || 0) + '</div><div style="font-size:10px;color:var(--text-muted)">Operations</div></div>';
            html += '<div><div style="font-size:20px;font-weight:700;color:var(--accent-yellow)">' + (vm.total_released || 0).toFixed(2) + '</div><div style="font-size:10px;color:var(--text-muted)">Released</div></div>';
            html += '</div>';
            panel.innerHTML = html;
        }}

        function updatePersistentPipelinePanel(pp) {{
            const panel = document.getElementById('persistent-pipeline-panel');
            const countEl = document.getElementById('persistent-pl-count');
            if (!panel || !pp) return;
            const total = pp.total_executed || 0;
            countEl.textContent = total + ' executions';
            if (total === 0) return;
            let html = '<div style="display:grid;grid-template-columns:1fr 1fr 1fr;gap:8px;text-align:center;">';
            html += '<div><div style="font-size:20px;font-weight:700;color:var(--accent-green)">' + (pp.total_succeeded || 0) + '</div><div style="font-size:10px;color:var(--text-muted)">Succeeded</div></div>';
            html += '<div><div style="font-size:20px;font-weight:700;color:var(--accent-red)">' + (pp.total_failed || 0) + '</div><div style="font-size:10px;color:var(--text-muted)">Failed</div></div>';
            html += '<div><div style="font-size:20px;font-weight:700;color:var(--accent-blue)">' + (pp.total_persisted || 0) + '</div><div style="font-size:10px;color:var(--text-muted)">Persisted</div></div>';
            html += '</div>';
            panel.innerHTML = html;
        }}

        function updateRedisRLPanel(rl) {{
            const panel = document.getElementById('redis-rl-panel');
            const statusEl = document.getElementById('redis-rl-status');
            if (!panel || !rl) return;
            statusEl.textContent = rl.enabled ? 'ACTIVE' : 'DISABLED';
            let html = '<div style="display:grid;grid-template-columns:1fr 1fr 1fr;gap:8px;text-align:center;">';
            html += '<div><div style="font-size:20px;font-weight:700;color:var(--accent-blue)">' + (rl.total_requests || 0) + '</div><div style="font-size:10px;color:var(--text-muted)">Requests</div></div>';
            html += '<div><div style="font-size:20px;font-weight:700;color:var(--accent-green)">' + (rl.total_allowed || 0) + '</div><div style="font-size:10px;color:var(--text-muted)">Allowed</div></div>';
            html += '<div><div style="font-size:20px;font-weight:700;color:var(--accent-red)">' + (rl.total_rejected || 0) + '</div><div style="font-size:10px;color:var(--text-muted)">Rejected</div></div>';
            html += '</div>';
            panel.innerHTML = html;
        }}

        function updateWebhookEnginePanel(we) {{
            const panel = document.getElementById('webhook-engine-panel');
            const countEl = document.getElementById('webhook-engine-count');
            if (!panel || !we) return;
            const total = we.total_deliveries || 0;
            countEl.textContent = total + ' deliveries';
            if (total === 0) return;
            let html = '<div style="display:grid;grid-template-columns:1fr 1fr 1fr;gap:8px;text-align:center;">';
            html += '<div><div style="font-size:20px;font-weight:700;color:var(--accent-green)">' + (we.delivered || 0) + '</div><div style="font-size:10px;color:var(--text-muted)">Delivered</div></div>';
            html += '<div><div style="font-size:20px;font-weight:700;color:var(--accent-red)">' + (we.failed || 0) + '</div><div style="font-size:10px;color:var(--text-muted)">Failed</div></div>';
            html += '<div><div style="font-size:20px;font-weight:700;color:var(--accent-yellow)">' + (we.dead_letter || 0) + '</div><div style="font-size:10px;color:var(--text-muted)">Dead Letter</div></div>';
            html += '</div>';
            panel.innerHTML = html;
        }}

        function updateTenantIsoPanel(ti) {{
            const panel = document.getElementById('tenant-iso-panel');
            const countEl = document.getElementById('tenant-iso-count');
            if (!panel || !ti) return;
            const total = ti.total_workspaces || 0;
            countEl.textContent = total + ' workspaces';
            if (total === 0) return;
            let html = '<div style="display:grid;grid-template-columns:1fr 1fr 1fr;gap:8px;text-align:center;">';
            html += '<div><div style="font-size:20px;font-weight:700;color:var(--accent-blue)">' + total + '</div><div style="font-size:10px;color:var(--text-muted)">Workspaces</div></div>';
            html += '<div><div style="font-size:20px;font-weight:700;color:var(--accent-green)">' + (ti.active_workspaces || 0) + '</div><div style="font-size:10px;color:var(--text-muted)">Active</div></div>';
            html += '<div><div style="font-size:20px;font-weight:700;color:var(--accent-yellow)">' + (ti.active_sessions || 0) + '</div><div style="font-size:10px;color:var(--text-muted)">Contexts</div></div>';
            html += '</div>';
            panel.innerHTML = html;
        }}

        function updateComplianceEnginePanel(ce) {{
            const panel = document.getElementById('compliance-engine-panel');
            const countEl = document.getElementById('compliance-engine-count');
            if (!panel || !ce) return;
            const total = ce.total_screened || 0;
            countEl.textContent = total + ' screened';
            if (total === 0) return;
            let html = '<div style="display:grid;grid-template-columns:1fr 1fr 1fr 1fr;gap:8px;text-align:center;">';
            html += '<div><div style="font-size:18px;font-weight:700;color:var(--accent-green)">' + (ce.total_approved || 0) + '</div><div style="font-size:10px;color:var(--text-muted)">Approved</div></div>';
            html += '<div><div style="font-size:18px;font-weight:700;color:var(--accent-yellow)">' + (ce.total_review || 0) + '</div><div style="font-size:10px;color:var(--text-muted)">Review</div></div>';
            html += '<div><div style="font-size:18px;font-weight:700;color:var(--accent-red)">' + (ce.total_blocked || 0) + '</div><div style="font-size:10px;color:var(--text-muted)">Blocked</div></div>';
            html += '<div><div style="font-size:18px;font-weight:700;color:var(--text-secondary)">' + ((ce.approval_rate || 0) * 100).toFixed(1) + '%</div><div style="font-size:10px;color:var(--text-muted)">Approval Rate</div></div>';
            html += '</div>';
            panel.innerHTML = html;
        }}

        function updateGrpcProtoPanel(gp) {{
            const panel = document.getElementById('grpc-proto-panel');
            const countEl = document.getElementById('grpc-proto-count');
            if (!panel || !gp) return;
            const total = gp.total_proto_files || 0;
            countEl.textContent = total + ' protos';
            if (total === 0) return;
            let html = '<div style="display:grid;grid-template-columns:1fr 1fr 1fr;gap:8px;text-align:center;">';
            html += '<div><div style="font-size:20px;font-weight:700;color:var(--accent-blue)">' + total + '</div><div style="font-size:10px;color:var(--text-muted)">Proto Files</div></div>';
            html += '<div><div style="font-size:20px;font-weight:700;color:var(--accent-green)">' + (gp.total_services || 0) + '</div><div style="font-size:10px;color:var(--text-muted)">Services</div></div>';
            html += '<div><div style="font-size:20px;font-weight:700;color:var(--accent-yellow)">' + (gp.total_methods || 0) + '</div><div style="font-size:10px;color:var(--text-muted)">Methods</div></div>';
            html += '</div>';
            panel.innerHTML = html;
        }}

        function updateCICDPanel(cd) {{
            const panel = document.getElementById('cicd-panel');
            const countEl = document.getElementById('cicd-deploy-count');
            if (!panel || !cd) return;
            const total = cd.total_deployments || 0;
            countEl.textContent = total + ' deployments';
            if (total === 0) return;
            let html = '<div style="display:grid;grid-template-columns:1fr 1fr 1fr;gap:8px;text-align:center;">';
            html += '<div><div style="font-size:20px;font-weight:700;color:var(--accent-green)">' + (cd.active_deployments || 0) + '</div><div style="font-size:10px;color:var(--text-muted)">Active</div></div>';
            html += '<div><div style="font-size:20px;font-weight:700;color:var(--accent-yellow)">' + (cd.total_rollbacks || 0) + '</div><div style="font-size:10px;color:var(--text-muted)">Rollbacks</div></div>';
            html += '<div><div style="font-size:20px;font-weight:700;color:var(--accent-blue)">' + (cd.total_promotions || 0) + '</div><div style="font-size:10px;color:var(--text-muted)">Promotions</div></div>';
            html += '</div>';
            panel.innerHTML = html;
        }}

        // Round 5 panel update functions
        function updateRedisBackendPanel(rb) {{
            const panel = document.getElementById('redis-backend-panel');
            const statusEl = document.getElementById('redis-backend-status');
            if (!panel || !rb) return;
            statusEl.textContent = rb.backend || 'MEMORY';
            let html = '<div style="display:grid;grid-template-columns:1fr 1fr 1fr;gap:8px;text-align:center;">';
            html += '<div><div style="font-size:20px;font-weight:700;color:var(--accent-blue)">' + (rb.total_consumed || 0) + '</div><div style="font-size:10px;color:var(--text-muted)">Consumed</div></div>';
            html += '<div><div style="font-size:20px;font-weight:700;color:var(--accent-green)">' + (rb.total_allowed || 0) + '</div><div style="font-size:10px;color:var(--text-muted)">Allowed</div></div>';
            html += '<div><div style="font-size:20px;font-weight:700;color:var(--accent-red)">' + (rb.total_rejected || 0) + '</div><div style="font-size:10px;color:var(--text-muted)">Rejected</div></div>';
            html += '</div>';
            panel.innerHTML = html;
        }}

        function updatePGRound4Panel(pg) {{
            const panel = document.getElementById('pg-round4-panel');
            const statusEl = document.getElementById('pg-round4-status');
            if (!panel || !pg) return;
            statusEl.textContent = pg.backend || 'PostgreSQL';
            let html = '<div style="display:grid;grid-template-columns:1fr 1fr 1fr;gap:8px;text-align:center;">';
            html += '<div><div style="font-size:20px;font-weight:700;color:var(--accent-blue)">' + (pg.total_records || 0) + '</div><div style="font-size:10px;color:var(--text-muted)">Records</div></div>';
            html += '<div><div style="font-size:20px;font-weight:700;color:var(--accent-green)">' + (pg.tables_count || 0) + '</div><div style="font-size:10px;color:var(--text-muted)">Tables</div></div>';
            html += '<div><div style="font-size:20px;font-weight:700;color:var(--accent-yellow)">' + (pg.total_queries || 0) + '</div><div style="font-size:10px;color:var(--text-muted)">Queries</div></div>';
            html += '</div>';
            panel.innerHTML = html;
        }}

        function updateSqlRound4Panel(sql) {{
            const panel = document.getElementById('sql-round4-panel');
            const statusEl = document.getElementById('sql-round4-status');
            if (!panel || !sql) return;
            statusEl.textContent = sql.backend || 'SQL Server';
            let html = '<div style="display:grid;grid-template-columns:1fr 1fr 1fr;gap:8px;text-align:center;">';
            html += '<div><div style="font-size:20px;font-weight:700;color:var(--accent-blue)">' + (sql.total_records || 0) + '</div><div style="font-size:10px;color:var(--text-muted)">Records</div></div>';
            html += '<div><div style="font-size:20px;font-weight:700;color:var(--accent-green)">' + (sql.total_reads || 0) + '</div><div style="font-size:10px;color:var(--text-muted)">Reads</div></div>';
            html += '<div><div style="font-size:20px;font-weight:700;color:var(--accent-yellow)">' + (sql.total_writes || 0) + '</div><div style="font-size:10px;color:var(--text-muted)">Writes</div></div>';
            html += '</div>';
            panel.innerHTML = html;
        }}

        function updateWebhookRetryWorkerPanel(wr) {{
            const panel = document.getElementById('webhook-retry-worker-panel');
            const countEl = document.getElementById('webhook-retry-count');
            if (!panel || !wr) return;
            const total = wr.total_retried || 0;
            countEl.textContent = total + ' retries';
            let html = '<div style="display:grid;grid-template-columns:1fr 1fr 1fr;gap:8px;text-align:center;">';
            html += '<div><div style="font-size:20px;font-weight:700;color:var(--accent-green)">' + (wr.total_succeeded || 0) + '</div><div style="font-size:10px;color:var(--text-muted)">Succeeded</div></div>';
            html += '<div><div style="font-size:20px;font-weight:700;color:var(--accent-red)">' + (wr.total_failed || 0) + '</div><div style="font-size:10px;color:var(--text-muted)">Failed</div></div>';
            html += '<div><div style="font-size:20px;font-weight:700;color:var(--accent-yellow)">' + (wr.queue_size || 0) + '</div><div style="font-size:10px;color:var(--text-muted)">In Queue</div></div>';
            html += '</div>';
            panel.innerHTML = html;
        }}

        function updateGrpcRuntimePanel(gr) {{
            const panel = document.getElementById('grpc-runtime-panel');
            const stateEl = document.getElementById('grpc-runtime-state');
            if (!panel || !gr) return;
            stateEl.textContent = gr.state || 'STOPPED';
            let html = '<div style="display:grid;grid-template-columns:1fr 1fr 1fr;gap:8px;text-align:center;">';
            html += '<div><div style="font-size:20px;font-weight:700;color:var(--accent-blue)">' + (gr.total_services || 0) + '</div><div style="font-size:10px;color:var(--text-muted)">Services</div></div>';
            html += '<div><div style="font-size:20px;font-weight:700;color:var(--accent-green)">' + (gr.total_invocations || 0) + '</div><div style="font-size:10px;color:var(--text-muted)">Invocations</div></div>';
            html += '<div><div style="font-size:20px;font-weight:700;color:var(--accent-yellow)">' + (gr.compiled_protos || 0) + '</div><div style="font-size:10px;color:var(--text-muted)">Protos</div></div>';
            html += '</div>';
            panel.innerHTML = html;
        }}

        function updateTenantMWPanel(tm) {{
            const panel = document.getElementById('tenant-mw-panel');
            const countEl = document.getElementById('tenant-mw-count');
            if (!panel || !tm) return;
            const total = tm.total_requests || 0;
            countEl.textContent = total + ' requests';
            let html = '<div style="display:grid;grid-template-columns:1fr 1fr 1fr;gap:8px;text-align:center;">';
            html += '<div><div style="font-size:20px;font-weight:700;color:var(--accent-blue)">' + total + '</div><div style="font-size:10px;color:var(--text-muted)">Requests</div></div>';
            html += '<div><div style="font-size:20px;font-weight:700;color:var(--accent-green)">' + (tm.total_scoped || 0) + '</div><div style="font-size:10px;color:var(--text-muted)">Scoped</div></div>';
            html += '<div><div style="font-size:20px;font-weight:700;color:var(--accent-yellow)">' + (tm.total_exempt || 0) + '</div><div style="font-size:10px;color:var(--text-muted)">Exempt</div></div>';
            html += '</div>';
            panel.innerHTML = html;
        }}

        function updateComplianceDashPanel(cd) {{
            const panel = document.getElementById('compliance-dash-panel');
            const countEl = document.getElementById('compliance-dash-count');
            if (!panel || !cd) return;
            const total = cd.total_screenings || 0;
            countEl.textContent = total + ' screenings';
            let html = '<div style="display:grid;grid-template-columns:1fr 1fr 1fr 1fr;gap:8px;text-align:center;">';
            html += '<div><div style="font-size:18px;font-weight:700;color:var(--accent-green)">' + (cd.total_clear || 0) + '</div><div style="font-size:10px;color:var(--text-muted)">Clear</div></div>';
            html += '<div><div style="font-size:18px;font-weight:700;color:var(--accent-yellow)">' + (cd.total_review || 0) + '</div><div style="font-size:10px;color:var(--text-muted)">Review</div></div>';
            html += '<div><div style="font-size:18px;font-weight:700;color:var(--accent-red)">' + (cd.total_blocked || 0) + '</div><div style="font-size:10px;color:var(--text-muted)">Blocked</div></div>';
            html += '<div><div style="font-size:18px;font-weight:700;color:var(--accent-purple)">' + (cd.total_alerts || 0) + '</div><div style="font-size:10px;color:var(--text-muted)">Alerts</div></div>';
            html += '</div>';
            panel.innerHTML = html;
        }}

        function updateBlueGreenPanel(bg) {{
            const panel = document.getElementById('bluegreen-panel');
            const countEl = document.getElementById('bluegreen-count');
            if (!panel || !bg) return;
            const total = bg.total_deployments || 0;
            countEl.textContent = total + ' deployments';
            if (total === 0) return;
            let html = '<div style="display:grid;grid-template-columns:1fr 1fr 1fr 1fr;gap:8px;text-align:center;">';
            html += '<div><div style="font-size:18px;font-weight:700;color:var(--accent-green)">' + (bg.total_successful || 0) + '</div><div style="font-size:10px;color:var(--text-muted)">Successful</div></div>';
            html += '<div><div style="font-size:18px;font-weight:700;color:var(--accent-red)">' + (bg.total_failed || 0) + '</div><div style="font-size:10px;color:var(--text-muted)">Failed</div></div>';
            html += '<div><div style="font-size:18px;font-weight:700;color:var(--accent-yellow)">' + (bg.total_rollbacks || 0) + '</div><div style="font-size:10px;color:var(--text-muted)">Rollbacks</div></div>';
            html += '<div><div style="font-size:18px;font-weight:700;color:var(--accent-cyan)">' + ((bg.success_rate || 0) * 100).toFixed(0) + '%</div><div style="font-size:10px;color:var(--text-muted)">Success</div></div>';
            html += '</div>';
            panel.innerHTML = html;
        }}

        // Round 6 panel update functions
        function updateAzureInfraPanel(az) {{
            const panel = document.getElementById('azure-infra-panel');
            const statusEl = document.getElementById('azure-infra-status');
            if (!panel || !az) return;
            statusEl.textContent = az.overall_health || 'UNKNOWN';
            const healthColor = az.overall_health === 'HEALTHY' ? 'var(--accent-green)' : az.overall_health === 'DEGRADED' ? 'var(--accent-yellow)' : 'var(--accent-red)';
            statusEl.style.color = healthColor;
            let html = '<div style="display:grid;grid-template-columns:1fr 1fr 1fr;gap:8px;text-align:center;">';
            html += '<div><div style="font-size:20px;font-weight:700;color:var(--accent-blue)">' + (az.total_resources || 0) + '</div><div style="font-size:10px;color:var(--text-muted)">Resources</div></div>';
            html += '<div><div style="font-size:20px;font-weight:700;color:var(--accent-green)">' + (az.healthy_resources || 0) + '</div><div style="font-size:10px;color:var(--text-muted)">Healthy</div></div>';
            html += '<div><div style="font-size:20px;font-weight:700;color:var(--accent-purple)">' + (az.total_templates || 0) + '</div><div style="font-size:10px;color:var(--text-muted)">ARM Templates</div></div>';
            html += '</div>';
            panel.innerHTML = html;
        }}

        function updateRedisMQPanel(rmq) {{
            const panel = document.getElementById('redis-mq-panel');
            const statusEl = document.getElementById('redis-mq-status');
            if (!panel || !rmq) return;
            statusEl.textContent = rmq.connected ? 'CONNECTED' : 'IN-MEMORY';
            let html = '<div style="display:grid;grid-template-columns:1fr 1fr 1fr 1fr;gap:8px;text-align:center;">';
            html += '<div><div style="font-size:18px;font-weight:700;color:var(--accent-blue)">' + (rmq.total_tasks || 0) + '</div><div style="font-size:10px;color:var(--text-muted)">Tasks</div></div>';
            html += '<div><div style="font-size:18px;font-weight:700;color:var(--accent-green)">' + (rmq.completed_tasks || 0) + '</div><div style="font-size:10px;color:var(--text-muted)">Completed</div></div>';
            html += '<div><div style="font-size:18px;font-weight:700;color:var(--accent-yellow)">' + (rmq.total_channels || 0) + '</div><div style="font-size:10px;color:var(--text-muted)">Channels</div></div>';
            html += '<div><div style="font-size:18px;font-weight:700;color:var(--accent-cyan)">' + (rmq.total_rate_buckets || 0) + '</div><div style="font-size:10px;color:var(--text-muted)">Rate Buckets</div></div>';
            html += '</div>';
            panel.innerHTML = html;
        }}

        function updateSecurityPanel(sec) {{
            const panel = document.getElementById('security-panel');
            const countEl = document.getElementById('security-event-count');
            if (!panel || !sec) return;
            const total = sec.total_events || 0;
            countEl.textContent = total + ' events';
            let html = '<div style="display:grid;grid-template-columns:1fr 1fr 1fr 1fr;gap:8px;text-align:center;">';
            html += '<div><div style="font-size:18px;font-weight:700;color:var(--accent-red)">' + (sec.total_blocked || 0) + '</div><div style="font-size:10px;color:var(--text-muted)">Blocked</div></div>';
            html += '<div><div style="font-size:18px;font-weight:700;color:var(--accent-yellow)">' + (sec.total_sanitized || 0) + '</div><div style="font-size:10px;color:var(--text-muted)">Sanitized</div></div>';
            html += '<div><div style="font-size:18px;font-weight:700;color:var(--accent-green)">' + (sec.total_mtls_configs || 0) + '</div><div style="font-size:10px;color:var(--text-muted)">mTLS Configs</div></div>';
            html += '<div><div style="font-size:18px;font-weight:700;color:var(--accent-blue)">' + (sec.url_allowlist_size || 0) + '</div><div style="font-size:10px;color:var(--text-muted)">Allowlist</div></div>';
            html += '</div>';
            panel.innerHTML = html;
        }}

        function updateObservabilityPanel(obs) {{
            const panel = document.getElementById('observability-panel');
            const countEl = document.getElementById('obs-metric-count');
            if (!panel || !obs) return;
            countEl.textContent = (obs.total_metrics || 0) + ' metrics';
            let html = '<div style="display:grid;grid-template-columns:1fr 1fr 1fr 1fr;gap:8px;text-align:center;">';
            html += '<div><div style="font-size:18px;font-weight:700;color:var(--accent-blue)">' + (obs.total_metrics || 0) + '</div><div style="font-size:10px;color:var(--text-muted)">Metrics</div></div>';
            html += '<div><div style="font-size:18px;font-weight:700;color:var(--accent-green)">' + (obs.total_traces || 0) + '</div><div style="font-size:10px;color:var(--text-muted)">Traces</div></div>';
            html += '<div><div style="font-size:18px;font-weight:700;color:var(--accent-yellow)">' + (obs.alerts_firing || 0) + '</div><div style="font-size:10px;color:var(--text-muted)">Alerts Firing</div></div>';
            html += '<div><div style="font-size:18px;font-weight:700;color:var(--accent-purple)">' + (obs.total_slos || 0) + '</div><div style="font-size:10px;color:var(--text-muted)">SLOs</div></div>';
            html += '</div>';
            panel.innerHTML = html;
        }}

        function updateOnboardAutoPanel(oa) {{
            const panel = document.getElementById('onboard-auto-panel');
            const countEl = document.getElementById('onboard-auto-count');
            if (!panel || !oa) return;
            const total = oa.total_onboardings || 0;
            countEl.textContent = total + ' banks';
            if (total === 0) return;
            let html = '<div style="display:grid;grid-template-columns:1fr 1fr 1fr 1fr;gap:8px;text-align:center;">';
            html += '<div><div style="font-size:18px;font-weight:700;color:var(--accent-blue)">' + total + '</div><div style="font-size:10px;color:var(--text-muted)">Total</div></div>';
            html += '<div><div style="font-size:18px;font-weight:700;color:var(--accent-green)">' + (oa.total_completed || 0) + '</div><div style="font-size:10px;color:var(--text-muted)">Completed</div></div>';
            html += '<div><div style="font-size:18px;font-weight:700;color:var(--accent-yellow)">' + (oa.in_progress || 0) + '</div><div style="font-size:10px;color:var(--text-muted)">In Progress</div></div>';
            html += '<div><div style="font-size:18px;font-weight:700;color:var(--accent-cyan)">' + (oa.total_credentials_issued || 0) + '</div><div style="font-size:10px;color:var(--text-muted)">Credentials</div></div>';
            html += '</div>';
            panel.innerHTML = html;
        }}

        function updateLoadTestPanel(lt) {{
            const panel = document.getElementById('loadtest-panel');
            const countEl = document.getElementById('loadtest-count');
            if (!panel || !lt) return;
            const total = lt.total_results || 0;
            countEl.textContent = total + ' results';
            if (total === 0) {{
                let html = '<div style="display:grid;grid-template-columns:1fr 1fr;gap:8px;text-align:center;">';
                html += '<div><div style="font-size:20px;font-weight:700;color:var(--accent-blue)">' + (lt.total_scenarios || 0) + '</div><div style="font-size:10px;color:var(--text-muted)">Scenarios</div></div>';
                html += '<div><div style="font-size:20px;font-weight:700;color:var(--accent-purple)">' + (lt.connection_pools || 0) + '</div><div style="font-size:10px;color:var(--text-muted)">Conn Pools</div></div>';
                html += '</div>';
                panel.innerHTML = html;
                return;
            }}
            let html = '<div style="display:grid;grid-template-columns:1fr 1fr 1fr 1fr;gap:8px;text-align:center;">';
            html += '<div><div style="font-size:18px;font-weight:700;color:var(--accent-blue)">' + (lt.total_scenarios || 0) + '</div><div style="font-size:10px;color:var(--text-muted)">Scenarios</div></div>';
            html += '<div><div style="font-size:18px;font-weight:700;color:var(--accent-green)">' + (lt.total_passed || 0) + '</div><div style="font-size:10px;color:var(--text-muted)">Passed</div></div>';
            html += '<div><div style="font-size:18px;font-weight:700;color:var(--accent-red)">' + (lt.total_failed || 0) + '</div><div style="font-size:10px;color:var(--text-muted)">Failed</div></div>';
            html += '<div><div style="font-size:18px;font-weight:700;color:var(--accent-purple)">' + (lt.connection_pools || 0) + '</div><div style="font-size:10px;color:var(--text-muted)">Conn Pools</div></div>';
            html += '</div>';
            panel.innerHTML = html;
        }}

        function updateE2ETestPanel(et) {{
            const panel = document.getElementById('e2e-test-panel');
            const countEl = document.getElementById('e2e-test-count');
            if (!panel || !et) return;
            const total = et.total_runs || 0;
            countEl.textContent = total + ' runs';
            if (total === 0) return;
            let html = '<div style="display:grid;grid-template-columns:1fr 1fr 1fr 1fr;gap:8px;text-align:center;">';
            html += '<div><div style="font-size:18px;font-weight:700;color:var(--accent-blue)">' + (et.total_scenarios || 0) + '</div><div style="font-size:10px;color:var(--text-muted)">Scenarios</div></div>';
            html += '<div><div style="font-size:18px;font-weight:700;color:var(--accent-green)">' + (et.total_passed || 0) + '</div><div style="font-size:10px;color:var(--text-muted)">Passed</div></div>';
            html += '<div><div style="font-size:18px;font-weight:700;color:var(--accent-red)">' + (et.total_failed || 0) + '</div><div style="font-size:10px;color:var(--text-muted)">Failed</div></div>';
            html += '<div><div style="font-size:18px;font-weight:700;color:var(--accent-cyan)">' + ((et.overall_pass_rate || 0) * 100).toFixed(0) + '%</div><div style="font-size:10px;color:var(--text-muted)">Pass Rate</div></div>';
            html += '</div>';
            panel.innerHTML = html;
        }}

        async function showDetail(koreId) {{
            try {{
                const resp = await fetch(API_BASE + '/api/v1/payments/' + encodeURIComponent(koreId));
                if (!resp.ok) throw new Error('Not found');
                const data = await resp.json();

                const modal = document.getElementById('modal-overlay');
                const body = document.getElementById('modal-body');
                const title = document.getElementById('modal-title');
                title.textContent = 'Transaction: ' + koreId.substring(0, 30) + '...';

                const rows = [
                    ['Kore ID', data.kore_id],
                    ['UETR', data.uetr],
                    ['State', data.current_state],
                    ['Amount', 'R' + data.amount.toFixed(2) + ' ' + data.currency],
                    ['Sender', data.sender_name + ' (' + data.sender_bic + ')'],
                    ['Beneficiary', data.beneficiary_name + ' (' + data.beneficiary_account + ')'],
                    ['Payment Type', data.payment_type],
                    ['Created', data.created_at],
                    ['State Transitions', data.state_history ? data.state_history.length : 0],
                    ['Bank Slip', data.bank_slip ? data.bank_slip.slip_type : 'None'],
                    ['PayPack', data.paypack_path || 'N/A'],
                    ['Escrow Status', data.escrow ? data.escrow.status : 'N/A'],
                    ['Ledger Records', data.ledger_records ? data.ledger_records.length : 0],
                ];

                body.innerHTML = rows.map(([label, value]) =>
                    `<div class="detail-row">
                        <span class="detail-label">${{escapeHtml(label)}}</span>
                        <span class="detail-value">${{escapeHtml(value)}}</span>
                    </div>`
                ).join('');

                modal.classList.add('active');
            }} catch (err) {{
                console.error('Detail fetch error:', err);
            }}
        }}

        function closeModal() {{
            document.getElementById('modal-overlay').classList.remove('active');
        }}

        document.getElementById('modal-overlay').addEventListener('click', function(e) {{
            if (e.target === this) closeModal();
        }});

        // Feature 8: WebSocket real-time dashboard
        let ws = null;
        let wsRetryCount = 0;
        const MAX_WS_RETRIES = 5;

        function connectWebSocket() {{
            const wsProto = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
            const wsUrl = wsProto + '//' + window.location.host + '/ws/dashboard';

            try {{
                ws = new WebSocket(wsUrl);

                ws.onopen = function() {{
                    console.log('WebSocket connected');
                    wsRetryCount = 0;
                    ws.send('subscribe');
                    const wsIndicator = document.getElementById('system-status');
                    if (wsIndicator) wsIndicator.textContent = 'LIVE';
                }};

                ws.onmessage = function(event) {{
                    try {{
                        const msg = JSON.parse(event.data);
                        handleWSMessage(msg);
                    }} catch (e) {{
                        console.warn('WS parse error:', e);
                    }}
                }};

                ws.onclose = function() {{
                    console.log('WebSocket closed');
                    if (wsRetryCount < MAX_WS_RETRIES) {{
                        wsRetryCount++;
                        setTimeout(connectWebSocket, 2000 * wsRetryCount);
                    }}
                }};

                ws.onerror = function(err) {{
                    console.warn('WebSocket error:', err);
                }};
            }} catch (e) {{
                console.warn('WebSocket not available, using AJAX polling');
            }}
        }}

        function handleWSMessage(msg) {{
            if (msg.type === 'payment_update') {{
                // Real-time payment event - refresh transaction feed
                fetchDashboardData();
            }} else if (msg.type === 'alert') {{
                // Real-time monitoring alert
                const panel = document.getElementById('monitoring-panel');
                if (panel && msg.data) {{
                    const alertHtml = '<div style="color:var(--accent-red);font-size:12px;padding:4px 8px;">' +
                        escapeHtml(msg.data.rule_name || 'Alert') + ': ' +
                        escapeHtml(msg.data.message || '') + '</div>';
                    panel.insertAdjacentHTML('afterbegin', alertHtml);
                }}
            }} else if (msg.type === 'fx_update') {{
                // Real-time FX rate update
                fetchDashboardData();
            }} else if (msg.type === 'repair_update') {{
                // Transaction repair event
                fetchDashboardData();
            }} else if (msg.type === 'pong') {{
                // Heartbeat response
            }} else if (msg.type === 'subscribed') {{
                console.log('Subscribed to channels:', msg.channels);
            }}
        }}

        // Start WebSocket connection
        connectWebSocket();

        // Keep AJAX polling as fallback (longer interval when WS connected)
        fetchDashboardData();
        refreshTimer = setInterval(function() {{
            if (!ws || ws.readyState !== WebSocket.OPEN) {{
                fetchDashboardData();
            }}
        }}, 5000);

        // WebSocket heartbeat
        setInterval(function() {{
            if (ws && ws.readyState === WebSocket.OPEN) {{
                ws.send('ping');
            }}
        }}, 30000);
    </script>
</body>
</html>"""
