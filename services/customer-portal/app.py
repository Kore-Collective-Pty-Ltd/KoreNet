#!/usr/bin/env python3
"""
KoreNet Customer Portal - Settlement Display
Simple Flask app to display settlement confirmations with orchestrator integration
"""
from flask import Flask, render_template_string, jsonify, request
import json
import os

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

SETTLEMENTS_DATA = {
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
            "reference": "FINAL-ABSA-STRYDOM-20251022",
            "escrow_contract_id": "ESC-ABSA-STRYDOM-0D99A9C9",
            "amount": 2500000.00,
            "currency": "ZAR",
            "beneficiary": "DR LI STRYDOM",
            "bank": "ABSA Bank Limited",
            "status": "SETTLED",
            "confirmation_code": "CONF-E37B4070121A",
            "settlement_time": "2025-10-23T04:00:00Z",
            "blockchain_anchor": "0x1a2b3c4d5e6f7890abcdef1234567890"
        },
        {
            "reference": "FINAL-BOA-MEDIA-LAW-20251022",
            "escrow_contract_id": "ESC-BOA-0A6479EB",
            "amount": 10000000.00,
            "currency": "USD",
            "beneficiary": "BANK OF AMERICA MEDIA LAW GROUP IOLTA",
            "bank": "Bank of America",
            "status": "SETTLED",
            "confirmation_code": "CONF-75D978A418B2",
            "settlement_time": "2025-10-23T04:00:00Z",
            "blockchain_anchor": "0x2b3c4d5e6f7890abcdef12345678901a"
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
        },
        {
            "reference": "FINAL-BARCLAYS-SUISSE-20251022",
            "escrow_contract_id": "ESC-BARCLAYS-B1ED81D8",
            "amount": 5000000000.00,
            "currency": "USD",
            "beneficiary": "BARCLAYS SUISSE (oneandonlyf)",
            "bank": "Barclays Bank Suisse SA",
            "status": "SETTLED",
            "confirmation_code": "CONF-EB519AF3D47F",
            "settlement_time": "2025-10-23T04:00:00Z",
            "blockchain_anchor": "0x4d5e6f7890abcdef12345678901a2b3c"
        },
        {
            "reference": "FINAL-FIDELITY-BTC-20251022",
            "escrow_contract_id": "ESC-FIDELITY-CF2CB3C9",
            "amount": 2500.00000000,
            "currency": "BTC",
            "btc_equivalent_usd": 100000000.00,
            "beneficiary": "FIDELITY DIGITAL ASSETS LLC",
            "bank": "Fidelity Digital Assets",
            "status": "SETTLED",
            "confirmation_code": "CONF-2AD9298F1A07",
            "settlement_time": "2025-10-23T04:00:00Z",
            "blockchain_anchor": "0xe458cffed9714112b7df0891a3d87e5a"
        }
    ]
}

HOME_TEMPLATE = """
<!DOCTYPE html>
<html>
<head>
    <title>KoreNet Customer Portal</title>
    <style>
        * { margin: 0; padding: 0; box-sizing: border-box; }
        body { 
            font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            min-height: 100vh;
            padding: 20px;
        }
        .container {
            max-width: 1200px;
            margin: 0 auto;
        }
        .header {
            background: white;
            padding: 30px;
            border-radius: 10px;
            box-shadow: 0 10px 30px rgba(0,0,0,0.2);
            margin-bottom: 30px;
            text-align: center;
        }
        .header h1 {
            color: #667eea;
            font-size: 2.5em;
            margin-bottom: 10px;
        }
        .header p {
            color: #666;
            font-size: 1.1em;
        }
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
            cursor: pointer;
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
        .settlement-bank {
            color: #666;
            margin: 5px 0;
        }
        .settlement-details {
            margin-top: 15px;
            padding-top: 15px;
            border-top: 1px solid #eee;
        }
        .detail-row {
            display: flex;
            justify-content: space-between;
            margin: 8px 0;
            font-size: 0.9em;
        }
        .detail-label {
            color: #666;
            font-weight: 600;
        }
        .detail-value {
            color: #333;
            font-family: monospace;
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
            transition: background 0.3s;
        }
        .view-button:hover {
            background: #5568d3;
        }
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>🏦 KoreNet Customer Portal</h1>
            <p>Settlement Confirmations & Transaction Details</p>
        </div>
        
        <div class="settlements-grid">
            {% for settlement in settlements %}
            <div class="settlement-card" onclick="window.location.href='/settlement/{{ settlement.reference }}'">
                <span class="settlement-status">{{ settlement.status }}</span>
                <div class="settlement-amount">
                    {% if settlement.currency == 'BTC' %}
                        {{ "%.8f"|format(settlement.amount) }} {{ settlement.currency }}
                        <div style="font-size: 0.5em; color: #666;">≈ ${{ "{:,.2f}".format(settlement.btc_equivalent_usd) }}</div>
                    {% else %}
                        {{ "{:,.2f}".format(settlement.amount) }} {{ settlement.currency }}
                    {% endif %}
                </div>
                <div class="settlement-beneficiary">{{ settlement.beneficiary }}</div>
                <div class="settlement-bank">{{ settlement.bank }}</div>
                
                <div class="settlement-details">
                    <div class="detail-row">
                        <span class="detail-label">Reference:</span>
                        <span class="detail-value">{{ settlement.reference[:20] }}...</span>
                    </div>
                    <div class="detail-row">
                        <span class="detail-label">Escrow Contract:</span>
                        <span class="detail-value">{{ settlement.escrow_contract_id }}</span>
                    </div>
                    <div class="detail-row">
                        <span class="detail-label">Confirmation:</span>
                        <span class="detail-value">{{ settlement.confirmation_code }}</span>
                    </div>
                </div>
                
                <a href="/settlement/{{ settlement.reference }}" class="view-button">View Details</a>
            </div>
            {% endfor %}
        </div>
    </div>
</body>
</html>
"""

SETTLEMENT_DETAIL_TEMPLATE = """
<!DOCTYPE html>
<html>
<head>
    <title>Settlement Details - {{ settlement.reference }}</title>
    <style>
        * { margin: 0; padding: 0; box-sizing: border-box; }
        body { 
            font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            min-height: 100vh;
            padding: 20px;
        }
        .container {
            max-width: 900px;
            margin: 0 auto;
        }
        .back-button {
            display: inline-block;
            padding: 10px 20px;
            background: white;
            color: #667eea;
            text-decoration: none;
            border-radius: 5px;
            margin-bottom: 20px;
            font-weight: bold;
        }
        .back-button:hover {
            background: #f0f0f0;
        }
        .detail-card {
            background: white;
            border-radius: 10px;
            padding: 40px;
            box-shadow: 0 10px 30px rgba(0,0,0,0.2);
        }
        .status-badge {
            display: inline-block;
            padding: 8px 20px;
            border-radius: 25px;
            background: #10b981;
            color: white;
            font-weight: bold;
            margin-bottom: 20px;
        }
        h1 {
            color: #667eea;
            font-size: 2.5em;
            margin-bottom: 10px;
        }
        .amount-display {
            font-size: 3em;
            font-weight: bold;
            color: #667eea;
            margin: 20px 0;
        }
        .section {
            margin: 30px 0;
            padding: 20px;
            background: #f8f9fa;
            border-radius: 8px;
        }
        .section-title {
            font-size: 1.3em;
            color: #333;
            margin-bottom: 15px;
            font-weight: bold;
        }
        .info-row {
            display: flex;
            justify-content: space-between;
            padding: 12px 0;
            border-bottom: 1px solid #e0e0e0;
        }
        .info-row:last-child {
            border-bottom: none;
        }
        .info-label {
            color: #666;
            font-weight: 600;
        }
        .info-value {
            color: #333;
            font-family: monospace;
            text-align: right;
        }
        .blockchain-link {
            color: #667eea;
            text-decoration: none;
            word-break: break-all;
        }
        .blockchain-link:hover {
            text-decoration: underline;
        }
    </style>
</head>
<body>
    <div class="container">
        <a href="/" class="back-button">← Back to All Settlements</a>
        
        <div class="detail-card">
            <span class="status-badge">{{ settlement.status }}</span>
            <h1>Settlement Details</h1>
            
            <div class="amount-display">
                {% if settlement.currency == 'BTC' %}
                    {{ "%.8f"|format(settlement.amount) }} {{ settlement.currency }}
                    <div style="font-size: 0.4em; color: #666;">≈ ${{ "{:,.2f}".format(settlement.btc_equivalent_usd) }}</div>
                {% else %}
                    {{ "{:,.2f}".format(settlement.amount) }} {{ settlement.currency }}
                {% endif %}
            </div>
            
            <div class="section">
                <div class="section-title">Beneficiary Information</div>
                <div class="info-row">
                    <span class="info-label">Beneficiary:</span>
                    <span class="info-value">{{ settlement.beneficiary }}</span>
                </div>
                <div class="info-row">
                    <span class="info-label">Bank:</span>
                    <span class="info-value">{{ settlement.bank }}</span>
                </div>
            </div>
            
            <div class="section">
                <div class="section-title">Transaction Details</div>
                <div class="info-row">
                    <span class="info-label">Reference:</span>
                    <span class="info-value">{{ settlement.reference }}</span>
                </div>
                <div class="info-row">
                    <span class="info-label">Escrow Contract:</span>
                    <span class="info-value">{{ settlement.escrow_contract_id }}</span>
                </div>
                <div class="info-row">
                    <span class="info-label">Confirmation Code:</span>
                    <span class="info-value">{{ settlement.confirmation_code }}</span>
                </div>
                <div class="info-row">
                    <span class="info-label">Settlement Time:</span>
                    <span class="info-value">{{ settlement.settlement_time }}</span>
                </div>
            </div>
            
            <div class="section">
                <div class="section-title">Blockchain Verification</div>
                <div class="info-row">
                    <span class="info-label">Blockchain Anchor:</span>
                    <span class="info-value">
                        <a href="https://verify.korenet.cloud/tx/{{ settlement.blockchain_anchor }}" 
                           class="blockchain-link" target="_blank">
                            {{ settlement.blockchain_anchor }}
                        </a>
                    </span>
                </div>
                <div class="info-row">
                    <span class="info-label">Verification URL:</span>
                    <span class="info-value">
                        <a href="https://verify.korenet.cloud/settlement/{{ settlement.reference }}" 
                           class="blockchain-link" target="_blank">
                            Verify on KoreChain
                        </a>
                    </span>
                </div>
            </div>
        </div>
    </div>
</body>
</html>
"""

@app.route('/')
def home():
    """Display all settlements"""
    return render_template_string(HOME_TEMPLATE, settlements=SETTLEMENTS_DATA['settlements'])

@app.route('/settlement/<reference>')
def settlement_detail(reference):
    """Display individual settlement details"""
    settlement = next((s for s in SETTLEMENTS_DATA['settlements'] if s['reference'] == reference), None)
    if not settlement:
        return "Settlement not found", 404
    return render_template_string(SETTLEMENT_DETAIL_TEMPLATE, settlement=settlement)

@app.route('/api/settlements')
def api_settlements():
    """API endpoint for settlements data"""
    return jsonify(SETTLEMENTS_DATA)

@app.route('/api/settlement/<reference>')
def api_settlement_detail(reference):
    """API endpoint for individual settlement"""
    settlement = next((s for s in SETTLEMENTS_DATA['settlements'] if s['reference'] == reference), None)
    if not settlement:
        return jsonify({"error": "Settlement not found"}), 404
    return jsonify(settlement)

@app.route('/health')
def health():
    """Health check endpoint"""
    return jsonify({"status": "healthy", "service": "customer-portal"})

@app.route('/ready')
def ready():
    """Readiness probe endpoint"""
    return jsonify({"status": "ready", "settlements_count": len(SETTLEMENTS_DATA['settlements'])})

@app.route('/api/orchestrate/transaction', methods=['POST'])
def orchestrate_transaction():
    """Orchestrate E2E transaction with cross-module integration"""
    if not ORCHESTRATOR_ENABLED:
        return jsonify({
            "success": False,
            "error": "Orchestrator module not available"
        }), 503
    
    try:
        data = request.json
        result = orchestrate_portal_transaction(data)
        return jsonify(result)
    except Exception as e:
        return jsonify({
            "success": False,
            "error": str(e)
        }), 500

@app.route('/api/orchestrate/validate', methods=['POST'])
def orchestrate_validate():
    """Validate transaction across all modules"""
    if not ORCHESTRATOR_ENABLED:
        return jsonify({
            "success": False,
            "error": "Orchestrator module not available"
        }), 503
    
    try:
        data = request.json
        result = validate_portal_transaction(data)
        return jsonify(result)
    except Exception as e:
        return jsonify({
            "success": False,
            "error": str(e)
        }), 500

@app.route('/api/ai/persona/<persona>', methods=['POST'])
def get_persona_insights(persona):
    """Get AI insights from specific persona"""
    if not ORCHESTRATOR_ENABLED:
        return jsonify({
            "success": False,
            "error": "Orchestrator module not available"
        }), 503
    
    try:
        from orchestrator import KoreNetOrchestrator, TransactionContext, PersonaType
        
        data = request.json
        context = TransactionContext(
            reference=data.get("reference", ""),
            amount=data.get("amount", 0.0),
            currency=data.get("currency", "USD"),
            status=data.get("status", "PENDING"),
            koreid=data.get("koreid", ""),
            blockchain_anchor=data.get("blockchain_anchor"),
            escrow_contract=data.get("escrow_contract")
        )
        
        orchestrator = KoreNetOrchestrator()
        persona_type = PersonaType(persona)
        insight = orchestrator.get_ai_insights(context, persona_type)
        
        return jsonify({
            "success": True,
            "persona": insight.persona.value,
            "message": insight.message,
            "confidence": insight.confidence,
            "predictions": insight.predictions,
            "recommendations": insight.recommendations,
            "risk_score": insight.risk_score,
            "timestamp": insight.timestamp
        })
    except Exception as e:
        return jsonify({
            "success": False,
            "error": str(e)
        }), 500

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 8080))
    app.run(host='0.0.0.0', port=port, debug=False)
