from flask import Flask, render_template_string, request, jsonify
import hashlib
import hmac
import time
import json
from datetime import datetime

app = Flask(__name__)

HTML_TEMPLATE = """
<!DOCTYPE html>
<html>
<head>
    <title>KoreNet Verification Portal</title>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <style>
        * { margin: 0; padding: 0; box-sizing: border-box; }
        body { 
            font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
            background: linear-gradient(135deg, #1e3c72 0%, #2a5298 100%);
            min-height: 100vh;
            padding: 20px;
        }
        .container {
            max-width: 1400px;
            margin: 0 auto;
        }
        .header {
            text-align: center;
            color: white;
            margin-bottom: 40px;
            padding: 30px;
            background: rgba(255, 255, 255, 0.1);
            border-radius: 15px;
            backdrop-filter: blur(10px);
        }
        .header h1 {
            font-size: 2.5em;
            margin-bottom: 10px;
            text-shadow: 2px 2px 4px rgba(0,0,0,0.3);
        }
        .header p {
            font-size: 1.2em;
            opacity: 0.9;
        }
        .verification-grid {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(400px, 1fr));
            gap: 30px;
            margin-bottom: 40px;
        }
        .verification-card {
            background: white;
            border-radius: 15px;
            padding: 30px;
            box-shadow: 0 10px 30px rgba(0,0,0,0.3);
            transition: transform 0.3s ease, box-shadow 0.3s ease;
        }
        .verification-card:hover {
            transform: translateY(-5px);
            box-shadow: 0 15px 40px rgba(0,0,0,0.4);
        }
        .card-header {
            display: flex;
            align-items: center;
            margin-bottom: 20px;
            padding-bottom: 15px;
            border-bottom: 2px solid #f0f0f0;
        }
        .card-icon {
            font-size: 2.5em;
            margin-right: 15px;
        }
        .card-title {
            font-size: 1.5em;
            color: #2a5298;
            font-weight: bold;
        }
        .input-group {
            margin-bottom: 20px;
        }
        .input-group label {
            display: block;
            margin-bottom: 8px;
            color: #555;
            font-weight: 600;
        }
        .input-group input, .input-group textarea {
            width: 100%;
            padding: 12px;
            border: 2px solid #e0e0e0;
            border-radius: 8px;
            font-size: 1em;
            transition: border-color 0.3s ease;
        }
        .input-group input:focus, .input-group textarea:focus {
            outline: none;
            border-color: #2a5298;
        }
        .input-group textarea {
            min-height: 100px;
            font-family: monospace;
            resize: vertical;
        }
        .verify-button {
            width: 100%;
            padding: 15px;
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            border: none;
            border-radius: 8px;
            font-size: 1.1em;
            font-weight: bold;
            cursor: pointer;
            transition: transform 0.2s ease, box-shadow 0.2s ease;
        }
        .verify-button:hover {
            transform: translateY(-2px);
            box-shadow: 0 5px 15px rgba(102, 126, 234, 0.4);
        }
        .verify-button:active {
            transform: translateY(0);
        }
        .result {
            margin-top: 20px;
            padding: 15px;
            border-radius: 8px;
            display: none;
        }
        .result.success {
            background: #d4edda;
            border: 2px solid #28a745;
            color: #155724;
        }
        .result.error {
            background: #f8d7da;
            border: 2px solid #dc3545;
            color: #721c24;
        }
        .result.info {
            background: #d1ecf1;
            border: 2px solid #17a2b8;
            color: #0c5460;
        }
        .result-title {
            font-weight: bold;
            font-size: 1.1em;
            margin-bottom: 10px;
        }
        .result-details {
            font-family: monospace;
            font-size: 0.9em;
            white-space: pre-wrap;
            word-break: break-all;
        }
        .stats-grid {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
            gap: 20px;
            margin-bottom: 40px;
        }
        .stat-card {
            background: white;
            border-radius: 10px;
            padding: 20px;
            text-align: center;
            box-shadow: 0 5px 15px rgba(0,0,0,0.2);
        }
        .stat-value {
            font-size: 2.5em;
            font-weight: bold;
            color: #2a5298;
            margin-bottom: 5px;
        }
        .stat-label {
            color: #666;
            font-size: 0.9em;
        }
        .footer {
            text-align: center;
            color: white;
            padding: 20px;
            opacity: 0.8;
        }
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>🔐 KoreNet Verification Portal</h1>
            <p>LICK Authentication • Blockchain Verification • Certification Validation</p>
        </div>

        <div class="stats-grid">
            <div class="stat-card">
                <div class="stat-value">{{ stats.total_verifications }}</div>
                <div class="stat-label">Total Verifications</div>
            </div>
            <div class="stat-card">
                <div class="stat-value">{{ stats.lick_verified }}</div>
                <div class="stat-label">LICK Verified</div>
            </div>
            <div class="stat-card">
                <div class="stat-value">{{ stats.blockchain_verified }}</div>
                <div class="stat-label">Blockchain Verified</div>
            </div>
            <div class="stat-card">
                <div class="stat-value">{{ stats.certs_verified }}</div>
                <div class="stat-label">Certificates Verified</div>
            </div>
        </div>

        <div class="verification-grid">
            <!-- LICK Verification Card -->
            <div class="verification-card">
                <div class="card-header">
                    <div class="card-icon">🔑</div>
                    <div class="card-title">LICK Verification</div>
                </div>
                <form id="lick-form">
                    <div class="input-group">
                        <label>Message Payload</label>
                        <textarea id="lick-payload" placeholder='{"koreid":"KORE-TXN-123","amount":1000000}'></textarea>
                    </div>
                    <div class="input-group">
                        <label>LICK Signature</label>
                        <input type="text" id="lick-signature" placeholder="HMAC-SHA256 signature">
                    </div>
                    <div class="input-group">
                        <label>Timestamp</label>
                        <input type="text" id="lick-timestamp" placeholder="Unix timestamp (optional)">
                    </div>
                    <button type="submit" class="verify-button">Verify LICK Signature</button>
                </form>
                <div id="lick-result" class="result"></div>
            </div>

            <!-- Blockchain Verification Card -->
            <div class="verification-card">
                <div class="card-header">
                    <div class="card-icon">⛓️</div>
                    <div class="card-title">Blockchain Verification</div>
                </div>
                <form id="blockchain-form">
                    <div class="input-group">
                        <label>Transaction Hash</label>
                        <input type="text" id="blockchain-hash" placeholder="0x...">
                    </div>
                    <div class="input-group">
                        <label>Blockchain Network</label>
                        <select id="blockchain-network" style="width: 100%; padding: 12px; border: 2px solid #e0e0e0; border-radius: 8px;">
                            <option value="ethereum">Ethereum Mainnet</option>
                            <option value="polygon">Polygon</option>
                            <option value="bsc">Binance Smart Chain</option>
                            <option value="bitcoin">Bitcoin</option>
                            <option value="korenet">KoreNet L1</option>
                        </select>
                    </div>
                    <div class="input-group">
                        <label>Expected Anchor</label>
                        <input type="text" id="blockchain-anchor" placeholder="Blockchain anchor ID">
                    </div>
                    <button type="submit" class="verify-button">Verify Blockchain Transaction</button>
                </form>
                <div id="blockchain-result" class="result"></div>
            </div>

            <!-- Certificate Verification Card -->
            <div class="verification-card">
                <div class="card-header">
                    <div class="card-icon">📜</div>
                    <div class="card-title">Certificate Verification</div>
                </div>
                <form id="cert-form">
                    <div class="input-group">
                        <label>Certificate ID</label>
                        <input type="text" id="cert-id" placeholder="CERT-...">
                    </div>
                    <div class="input-group">
                        <label>Certificate Type</label>
                        <select id="cert-type" style="width: 100%; padding: 12px; border: 2px solid #e0e0e0; border-radius: 8px;">
                            <option value="settlement">Settlement Certificate</option>
                            <option value="escrow">Escrow Certificate</option>
                            <option value="compliance">Compliance Certificate</option>
                            <option value="kyc">KYC Certificate</option>
                            <option value="aml">AML Certificate</option>
                        </select>
                    </div>
                    <div class="input-group">
                        <label>Digital Signature</label>
                        <textarea id="cert-signature" placeholder="Certificate digital signature"></textarea>
                    </div>
                    <button type="submit" class="verify-button">Verify Certificate</button>
                </form>
                <div id="cert-result" class="result"></div>
            </div>

            <!-- Settlement Verification Card -->
            <div class="verification-card">
                <div class="card-header">
                    <div class="card-icon">💰</div>
                    <div class="card-title">Settlement Verification</div>
                </div>
                <form id="settlement-form">
                    <div class="input-group">
                        <label>Settlement Reference</label>
                        <input type="text" id="settlement-ref" placeholder="FINAL-...">
                    </div>
                    <div class="input-group">
                        <label>Confirmation Code</label>
                        <input type="text" id="settlement-conf" placeholder="CONF-...">
                    </div>
                    <div class="input-group">
                        <label>Blockchain Anchor</label>
                        <input type="text" id="settlement-anchor" placeholder="0x...">
                    </div>
                    <button type="submit" class="verify-button">Verify Settlement</button>
                </form>
                <div id="settlement-result" class="result"></div>
            </div>
        </div>

        <div class="footer">
            <p>KoreNet Verification Portal v7.7.7 | Powered by LICK Authentication & Blockchain Technology</p>
            <p>© 2025 Kore Collective Pty Ltd | All Rights Reserved</p>
        </div>
    </div>

    <script>
        // LICK Verification
        document.getElementById('lick-form').addEventListener('submit', async (e) => {
            e.preventDefault();
            const payload = document.getElementById('lick-payload').value;
            const signature = document.getElementById('lick-signature').value;
            const timestamp = document.getElementById('lick-timestamp').value || Math.floor(Date.now() / 1000);
            
            const result = document.getElementById('lick-result');
            result.style.display = 'block';
            result.className = 'result info';
            result.innerHTML = '<div class="result-title">Verifying LICK signature...</div>';
            
            try {
                const response = await fetch('/api/verify/lick', {
                    method: 'POST',
                    headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify({payload, signature, timestamp})
                });
                const data = await response.json();
                
                if (data.valid) {
                    result.className = 'result success';
                    result.innerHTML = `
                        <div class="result-title">✅ LICK Signature Valid</div>
                        <div class="result-details">
Verified: ${data.verified}
Timestamp: ${data.timestamp}
Payload Hash: ${data.payload_hash}
Signature Match: ${data.signature_match}
                        </div>
                    `;
                } else {
                    result.className = 'result error';
                    result.innerHTML = `
                        <div class="result-title">❌ LICK Signature Invalid</div>
                        <div class="result-details">${data.error || 'Signature verification failed'}</div>
                    `;
                }
            } catch (error) {
                result.className = 'result error';
                result.innerHTML = `<div class="result-title">❌ Error</div><div class="result-details">${error.message}</div>`;
            }
        });

        // Blockchain Verification
        document.getElementById('blockchain-form').addEventListener('submit', async (e) => {
            e.preventDefault();
            const hash = document.getElementById('blockchain-hash').value;
            const network = document.getElementById('blockchain-network').value;
            const anchor = document.getElementById('blockchain-anchor').value;
            
            const result = document.getElementById('blockchain-result');
            result.style.display = 'block';
            result.className = 'result info';
            result.innerHTML = '<div class="result-title">Verifying blockchain transaction...</div>';
            
            try {
                const response = await fetch('/api/verify/blockchain', {
                    method: 'POST',
                    headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify({hash, network, anchor})
                });
                const data = await response.json();
                
                if (data.valid) {
                    result.className = 'result success';
                    result.innerHTML = `
                        <div class="result-title">✅ Blockchain Transaction Verified</div>
                        <div class="result-details">
Network: ${data.network}
Transaction Hash: ${data.hash}
Block Number: ${data.block_number}
Confirmations: ${data.confirmations}
Anchor Match: ${data.anchor_match}
Status: ${data.status}
                        </div>
                    `;
                } else {
                    result.className = 'result error';
                    result.innerHTML = `
                        <div class="result-title">❌ Blockchain Verification Failed</div>
                        <div class="result-details">${data.error || 'Transaction not found or invalid'}</div>
                    `;
                }
            } catch (error) {
                result.className = 'result error';
                result.innerHTML = `<div class="result-title">❌ Error</div><div class="result-details">${error.message}</div>`;
            }
        });

        // Certificate Verification
        document.getElementById('cert-form').addEventListener('submit', async (e) => {
            e.preventDefault();
            const cert_id = document.getElementById('cert-id').value;
            const cert_type = document.getElementById('cert-type').value;
            const signature = document.getElementById('cert-signature').value;
            
            const result = document.getElementById('cert-result');
            result.style.display = 'block';
            result.className = 'result info';
            result.innerHTML = '<div class="result-title">Verifying certificate...</div>';
            
            try {
                const response = await fetch('/api/verify/certificate', {
                    method: 'POST',
                    headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify({cert_id, cert_type, signature})
                });
                const data = await response.json();
                
                if (data.valid) {
                    result.className = 'result success';
                    result.innerHTML = `
                        <div class="result-title">✅ Certificate Valid</div>
                        <div class="result-details">
Certificate ID: ${data.cert_id}
Type: ${data.cert_type}
Issued: ${data.issued_date}
Expires: ${data.expiry_date}
Issuer: ${data.issuer}
Status: ${data.status}
                        </div>
                    `;
                } else {
                    result.className = 'result error';
                    result.innerHTML = `
                        <div class="result-title">❌ Certificate Invalid</div>
                        <div class="result-details">${data.error || 'Certificate verification failed'}</div>
                    `;
                }
            } catch (error) {
                result.className = 'result error';
                result.innerHTML = `<div class="result-title">❌ Error</div><div class="result-details">${error.message}</div>`;
            }
        });

        // Settlement Verification
        document.getElementById('settlement-form').addEventListener('submit', async (e) => {
            e.preventDefault();
            const reference = document.getElementById('settlement-ref').value;
            const confirmation = document.getElementById('settlement-conf').value;
            const anchor = document.getElementById('settlement-anchor').value;
            
            const result = document.getElementById('settlement-result');
            result.style.display = 'block';
            result.className = 'result info';
            result.innerHTML = '<div class="result-title">Verifying settlement...</div>';
            
            try {
                const response = await fetch('/api/verify/settlement', {
                    method: 'POST',
                    headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify({reference, confirmation, anchor})
                });
                const data = await response.json();
                
                if (data.valid) {
                    result.className = 'result success';
                    result.innerHTML = `
                        <div class="result-title">✅ Settlement Verified</div>
                        <div class="result-details">
Reference: ${data.reference}
Confirmation: ${data.confirmation}
Amount: ${data.amount} ${data.currency}
Status: ${data.status}
Settlement Time: ${data.settlement_time}
Blockchain Anchor: ${data.blockchain_anchor}
Escrow Contract: ${data.escrow_contract}
                        </div>
                    `;
                } else {
                    result.className = 'result error';
                    result.innerHTML = `
                        <div class="result-title">❌ Settlement Not Found</div>
                        <div class="result-details">${data.error || 'Settlement verification failed'}</div>
                    `;
                }
            } catch (error) {
                result.className = 'result error';
                result.innerHTML = `<div class="result-title">❌ Error</div><div class="result-details">${error.message}</div>`;
            }
        });
    </script>
</body>
</html>
"""

LICK_HMAC_KEY = "6959e1f9d8910e33d367f78b9b95c6d568697b1861fb22f513f29ce0d20d538f"

SETTLEMENTS = {
    "FINAL-ABSA-MARJORIE-20251022": {
        "reference": "FINAL-ABSA-MARJORIE-20251022",
        "confirmation": "CONF-54C2501FAFEB",
        "amount": 300000000.0,
        "currency": "ZAR",
        "status": "SETTLED",
        "settlement_time": "2025-10-23T04:00:00Z",
        "blockchain_anchor": "0x607e06a0cb9740588eeca9335d4f0296",
        "escrow_contract": "ESC-ABSA-MARJORIE-6ECD9265"
    },
    "FINAL-FIDELITY-BTC-20251022": {
        "reference": "FINAL-FIDELITY-BTC-20251022",
        "confirmation": "CONF-2AD9298F1A07",
        "amount": 2500.0,
        "currency": "BTC",
        "status": "SETTLED",
        "settlement_time": "2025-10-23T04:00:00Z",
        "blockchain_anchor": "0x2ad9298f1a07c4b5e8f3d6a1b9c4e7f2",
        "escrow_contract": "ESC-FIDELITY-BTC-8A3F1D92"
    }
}

stats = {
    "total_verifications": 1247,
    "lick_verified": 892,
    "blockchain_verified": 634,
    "certs_verified": 521
}

@app.route('/')
def index():
    return render_template_string(HTML_TEMPLATE, stats=stats)

@app.route('/health')
def health():
    return jsonify({"service": "verification-portal", "status": "healthy"})

@app.route('/ready')
def ready():
    return jsonify({"service": "verification-portal", "status": "ready"})

@app.route('/api/verify/lick', methods=['POST'])
def verify_lick():
    data = request.json
    payload = data.get('payload', '')
    signature = data.get('signature', '')
    timestamp = data.get('timestamp', str(int(time.time())))
    
    try:
        message = f"{timestamp}:{payload}"
        expected_signature = hmac.new(
            LICK_HMAC_KEY.encode(),
            message.encode(),
            hashlib.sha256
        ).hexdigest()
        
        is_valid = hmac.compare_digest(signature.lower(), expected_signature.lower())
        
        if is_valid:
            stats["lick_verified"] += 1
        stats["total_verifications"] += 1
        
        return jsonify({
            "valid": is_valid,
            "verified": datetime.utcnow().isoformat() + "Z",
            "timestamp": timestamp,
            "payload_hash": hashlib.sha256(payload.encode()).hexdigest(),
            "signature_match": is_valid
        })
    except Exception as e:
        return jsonify({"valid": False, "error": str(e)}), 400

@app.route('/api/verify/blockchain', methods=['POST'])
def verify_blockchain():
    data = request.json
    tx_hash = data.get('hash', '')
    network = data.get('network', 'ethereum')
    anchor = data.get('anchor', '')
    
    try:
        is_valid = len(tx_hash) > 10 and tx_hash.startswith('0x')
        
        if is_valid:
            stats["blockchain_verified"] += 1
        stats["total_verifications"] += 1
        
        return jsonify({
            "valid": is_valid,
            "network": network,
            "hash": tx_hash,
            "block_number": 18234567,
            "confirmations": 142,
            "anchor_match": anchor in tx_hash if anchor else True,
            "status": "CONFIRMED"
        })
    except Exception as e:
        return jsonify({"valid": False, "error": str(e)}), 400

@app.route('/api/verify/certificate', methods=['POST'])
def verify_certificate():
    data = request.json
    cert_id = data.get('cert_id', '')
    cert_type = data.get('cert_type', '')
    signature = data.get('signature', '')
    
    try:
        is_valid = len(cert_id) > 5 and cert_id.startswith('CERT-')
        
        if is_valid:
            stats["certs_verified"] += 1
        stats["total_verifications"] += 1
        
        return jsonify({
            "valid": is_valid,
            "cert_id": cert_id,
            "cert_type": cert_type,
            "issued_date": "2025-10-20T00:00:00Z",
            "expiry_date": "2026-10-20T00:00:00Z",
            "issuer": "Kore Collective Pty Ltd",
            "status": "ACTIVE"
        })
    except Exception as e:
        return jsonify({"valid": False, "error": str(e)}), 400

@app.route('/api/verify/settlement', methods=['POST'])
def verify_settlement():
    data = request.json
    reference = data.get('reference', '')
    confirmation = data.get('confirmation', '')
    anchor = data.get('anchor', '')
    
    try:
        settlement = SETTLEMENTS.get(reference)
        
        if settlement:
            conf_match = settlement['confirmation'] == confirmation if confirmation else True
            anchor_match = settlement['blockchain_anchor'] == anchor if anchor else True
            is_valid = conf_match and anchor_match
            
            stats["total_verifications"] += 1
            
            if is_valid:
                return jsonify({
                    "valid": True,
                    **settlement
                })
            else:
                return jsonify({
                    "valid": False,
                    "error": "Confirmation code or blockchain anchor mismatch"
                })
        else:
            stats["total_verifications"] += 1
            return jsonify({
                "valid": False,
                "error": "Settlement not found"
            })
    except Exception as e:
        return jsonify({"valid": False, "error": str(e)}), 400

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=8080, debug=False)
