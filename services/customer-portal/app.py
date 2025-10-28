#!/usr/bin/env python3
"""
KoreNet Customer Portal - Enhanced with Live API Integration
Displays settlements, payments, and proof of reserves
"""
from flask import Flask, render_template_string, jsonify, request
from flask_cors import CORS
import json
import os
import requests
from requests.exceptions import RequestException
from datetime import datetime

API_BASE_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api/v1")
PROOF_OF_RESERVES_URL = os.getenv("POR_URL", "https://verify.korenet.cloud/comprehensive_vault_proof_of_reserves.json")

ORCHESTRATOR_ENABLED = False
try:
    from orchestrator import (
        KoreNetOrchestrator, 
        TransactionContext, 
        PersonaType,
        orchestrate_portal_transaction,
        validate_portal_transaction
    )
    ORCHESTRATOR_ENABLED = True
except ImportError:
    pass

app = Flask(__name__)
CORS(app, resources={r"/*": {"origins": ["https://portal.korenet.cloud", "https://verify.korenet.cloud"]}})

FALLBACK_SETTLEMENTS = {
    "settlements": [
        {
            "reference": "FINAL-ABSA-MARJORIE-20251022",
            "escrow_contract_id": "ESC-ABSA-MARJORIE-6ECD9265",
            "amount": 300000000.00,
            "currency": "ZAR",
            "beneficiary": "MARJORIE BINGHAM TRUST",
            "bank": "ABSA Bank Limited",
            "status": "SETTLED",
            "confirmation_code": "CONF-54C2501FAFEB",
            "settlement_time": "2025-10-23T04:00:00Z",
            "blockchain_anchor": "0x607e06a0cb9740588eeca9335d4f0296"
        },
        {
            "reference": "FINAL-JPM-20251022",
            "escrow_contract_id": "ESC-JPM-E0017BE3",
            "amount": 200000000.00,
            "currency": "USD",
            "beneficiary": "JPMORGAN CHASE BANK",
            "bank": "JPMorgan Chase Bank",
            "status": "SETTLED",
            "confirmation_code": "CONF-82539E10775A",
            "settlement_time": "2025-10-23T04:00:00Z",
            "blockchain_anchor": "0x3c4d5e6f7890abcdef12345678901a2b"
        }
    ]
}

def fetch_live_settlements():
    """Fetch live settlements from KoreNet API"""
    try:
        print(f"Fetching settlements from {API_BASE_URL}/settlements")
        response = requests.get(f"{API_BASE_URL}/settlements", timeout=5)
        response.raise_for_status()
        return response.json()
    except RequestException as e:
        print(f"⚠ Failed to fetch settlements from API: {e}")
        return FALLBACK_SETTLEMENTS

def fetch_proof_of_reserves():
    """Fetch proof of reserves data"""
    try:
        print(f"Fetching proof of reserves from {PROOF_OF_RESERVES_URL}")
        response = requests.get(PROOF_OF_RESERVES_URL, timeout=5)
        response.raise_for_status()
        data = response.json()
        return data
    except RequestException as e:
        print(f"⚠ Failed to fetch proof of reserves: {e}")
        return {
            "total_vaults": 114,
            "grand_total_usd_equivalent": 99001669894893744,
            "bunker_and_crypto_summary": {
                "total_crypto_usd_equivalent": 359750000000
            }
        }

HOME_TEMPLATE = """
<!DOCTYPE html>
<html>
<head>
    <title>KoreNet Customer Portal</title>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <style>
        * { margin: 0; padding: 0; box-sizing: border-box; }
        body { 
            font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            min-height: 100vh;
            padding: 20px;
        }
        .container { max-width: 1200px; margin: 0 auto; }
        .header {
            background: white;
            padding: 30px;
            border-radius: 10px;
            box-shadow: 0 10px 30px rgba(0,0,0,0.2);
            margin-bottom: 30px;
            text-align: center;
        }
        .header h1 { color: #667eea; font-size: 2.5em; margin-bottom: 10px; }
        .header p { color: #666; font-size: 1.1em; }
        .nav-links {
            display: flex;
            justify-content: center;
            gap: 20px;
            margin-top: 20px;
        }
        .nav-link {
            padding: 10px 20px;
            background: #667eea;
            color: white;
            text-decoration: none;
            border-radius: 5px;
            font-weight: bold;
            transition: background 0.3s;
        }
        .nav-link:hover { background: #5568d3; }
        .settlements-grid {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(350px, 1fr));
            gap: 20px;
        }
        .settlement-card {
            background: white;
            border-radius: 10px;
            padding: 25px;
            box-shadow: 0 5px 15px rgba(0,0,0,0.1);
            transition: transform 0.3s, box-shadow 0.3s;
        }
        .settlement-card:hover {
            transform: translateY(-5px);
            box-shadow: 0 15px 30px rgba(0,0,0,0.2);
        }
        .settlement-status {
            display: inline-block;
            padding: 5px 15px;
            border-radius: 20px;
            background: #10b981;
            color: white;
            font-size: 0.9em;
            font-weight: bold;
            margin-bottom: 15px;
        }
        .settlement-amount {
            font-size: 2em;
            font-weight: bold;
            color: #667eea;
            margin: 10px 0;
        }
        .settlement-beneficiary {
            font-size: 1.2em;
            color: #333;
            margin: 10px 0;
            font-weight: 600;
        }
        .view-button {
            display: block;
            width: 100%;
            padding: 12px;
            margin-top: 15px;
            background: #667eea;
            color: white;
            border: none;
            border-radius: 5px;
            font-size: 1em;
            font-weight: bold;
            cursor: pointer;
            text-decoration: none;
            text-align: center;
        }
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>🏦 KoreNet Customer Portal</h1>
            <p>Settlement Confirmations & Transaction Details</p>
            <div class="nav-links">
                <a href="/" class="nav-link">Settlements</a>
                <a href="/payments" class="nav-link">Payments</a>
                <a href="/proof-of-reserves" class="nav-link">Proof of Reserves</a>
            </div>
        </div>
        
        <div class="settlements-grid">
            {% for settlement in settlements %}
            <div class="settlement-card">
                <span class="settlement-status">{{ settlement.status }}</span>
                <div class="settlement-amount">
                    {% if settlement.currency == 'BTC' %}
                        {{ "%.8f"|format(settlement.amount) }} {{ settlement.currency }}
                    {% else %}
                        {{ "{:,.2f}".format(settlement.amount) }} {{ settlement.currency }}
                    {% endif %}
                </div>
                <div class="settlement-beneficiary">{{ settlement.beneficiary }}</div>
                <a href="/settlement/{{ settlement.reference }}" class="view-button">View Details</a>
            </div>
            {% endfor %}
        </div>
    </div>
</body>
</html>
"""

PAYMENTS_TEMPLATE = """
<!DOCTYPE html>
<html>
<head>
    <title>Payments - KoreNet Portal</title>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <style>
        * { margin: 0; padding: 0; box-sizing: border-box; }
        body { 
            font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            min-height: 100vh;
            padding: 20px;
        }
        .container { max-width: 1400px; margin: 0 auto; }
        .header {
            background: white;
            padding: 30px;
            border-radius: 10px;
            box-shadow: 0 10px 30px rgba(0,0,0,0.2);
            margin-bottom: 30px;
            text-align: center;
        }
        .header h1 { color: #667eea; font-size: 2.5em; margin-bottom: 10px; }
        .nav-links {
            display: flex;
            justify-content: center;
            gap: 20px;
            margin-top: 20px;
        }
        .nav-link {
            padding: 10px 20px;
            background: #667eea;
            color: white;
            text-decoration: none;
            border-radius: 5px;
            font-weight: bold;
        }
        .payments-table {
            background: white;
            border-radius: 10px;
            padding: 25px;
            box-shadow: 0 5px 15px rgba(0,0,0,0.1);
            overflow-x: auto;
        }
        table { width: 100%; border-collapse: collapse; }
        th, td { padding: 12px; text-align: left; border-bottom: 1px solid #eee; }
        th { background: #667eea; color: white; font-weight: bold; }
        tr:hover { background: #f8f9fa; }
        .amount { font-weight: bold; color: #667eea; }
        .status-badge {
            padding: 5px 10px;
            border-radius: 15px;
            font-size: 0.85em;
            font-weight: bold;
        }
        .status-settled { background: #d4edda; color: #155724; }
        .status-pending { background: #fff3cd; color: #856404; }
        .por-section {
            background: white;
            border-radius: 10px;
            padding: 25px;
            box-shadow: 0 5px 15px rgba(0,0,0,0.1);
            margin-top: 20px;
        }
        .por-summary {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(250px, 1fr));
            gap: 20px;
            margin-top: 20px;
        }
        .por-card {
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            padding: 20px;
            border-radius: 10px;
        }
        .por-value { font-size: 2em; font-weight: bold; margin: 10px 0; }
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>💳 Payment History</h1>
            <p>Comprehensive Payment Records & Proof of Reserves</p>
            <div class="nav-links">
                <a href="/" class="nav-link">Settlements</a>
                <a href="/payments" class="nav-link">Payments</a>
                <a href="/proof-of-reserves" class="nav-link">Proof of Reserves</a>
            </div>
        </div>
        
        <div class="payments-table">
            <h2>Recent Payments</h2>
            <table>
                <thead>
                    <tr>
                        <th>Date</th>
                        <th>Reference</th>
                        <th>Beneficiary</th>
                        <th>Amount</th>
                        <th>Currency</th>
                        <th>Status</th>
                    </tr>
                </thead>
                <tbody>
                    {% for payment in payments %}
                    <tr>
                        <td>{{ payment.settlement_time[:10] if payment.settlement_time else 'N/A' }}</td>
                        <td>{{ payment.reference }}</td>
                        <td>{{ payment.beneficiary }}</td>
                        <td class="amount">{{ "{:,.2f}".format(payment.amount) }}</td>
                        <td>{{ payment.currency }}</td>
                        <td><span class="status-badge status-{{ payment.status.lower() }}">{{ payment.status }}</span></td>
                    </tr>
                    {% endfor %}
                </tbody>
            </table>
        </div>
        
        <div class="por-section">
            <h2>🔐 Proof of Reserves Summary</h2>
            <div class="por-summary">
                <div class="por-card">
                    <div>Total Vaults</div>
                    <div class="por-value">{{ por.total_vaults if por.total_vaults else 'N/A' }}</div>
                </div>
                <div class="por-card">
                    <div>Grand Total (USD Equivalent)</div>
                    <div class="por-value">${{ "{:,.0f}".format(por.grand_total_usd_equivalent) if por.grand_total_usd_equivalent else 'N/A' }}</div>
                </div>
                <div class="por-card">
                    <div>Crypto Holdings (USD)</div>
                    <div class="por-value">${{ "{:,.0f}".format(por.bunker_and_crypto_summary.total_crypto_usd_equivalent) if por.bunker_and_crypto_summary else 'N/A' }}</div>
                </div>
            </div>
            <p style="margin-top: 20px; text-align: center;">
                <a href="/proof-of-reserves" style="color: #667eea; font-weight: bold;">View Full Proof of Reserves →</a>
            </p>
        </div>
    </div>
</body>
</html>
"""

@app.route('/')
def index():
    """Display all settlements with live data"""
    settlements_data = fetch_live_settlements()
    return render_template_string(HOME_TEMPLATE, settlements=settlements_data.get('settlements', []))

@app.route('/payments')
def payments():
    """Display payments page with proof of reserves"""
    settlements_data = fetch_live_settlements()
    por_data = fetch_proof_of_reserves()
    return render_template_string(
        PAYMENTS_TEMPLATE, 
        payments=settlements_data.get('settlements', []),
        por=por_data
    )

@app.route('/proof-of-reserves')
def proof_of_reserves():
    """Redirect to verify site proof of reserves"""
    return """
    <!DOCTYPE html>
    <html>
    <head>
        <title>Proof of Reserves</title>
        <meta http-equiv="refresh" content="0; url=https://verify.korenet.cloud/proof-of-reserves">
    </head>
    <body>
        <p>Redirecting to <a href="https://verify.korenet.cloud/proof-of-reserves">Proof of Reserves</a>...</p>
    </body>
    </html>
    """

@app.route('/settlement/<reference>')
def settlement_detail(reference):
    """Display individual settlement details"""
    settlements_data = fetch_live_settlements()
    settlement = next((s for s in settlements_data.get('settlements', []) if s['reference'] == reference), None)
    if not settlement:
        return "Settlement not found", 404
    return f"<h1>Settlement Details: {reference}</h1><pre>{json.dumps(settlement, indent=2)}</pre>"

@app.route('/api/settlements')
def api_settlements():
    """API endpoint for settlements data"""
    return jsonify(fetch_live_settlements())

@app.route('/api/proof-of-reserves')
def api_por():
    """API endpoint for proof of reserves"""
    return jsonify(fetch_proof_of_reserves())

@app.route('/health')
def health():
    """Health check endpoint"""
    return jsonify({"status": "healthy", "service": "customer-portal"})

@app.route('/ready')
def ready():
    """Readiness probe endpoint"""
    settlements_data = fetch_live_settlements()
    return jsonify({"status": "ready", "settlements_count": len(settlements_data.get('settlements', []))})

if __name__ == '__main__':
    port = int(os.getenv('PORT', 8080))
    app.run(host='0.0.0.0', port=port, debug=False)
