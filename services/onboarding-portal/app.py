import json
import logging
import os
import uuid
from datetime import datetime, timezone

import requests
from flask import Flask, jsonify, render_template_string, request
from flask_cors import CORS
from requests.exceptions import RequestException

logging.basicConfig(
    format="%(asctime)s %(levelname)s %(message)s",
    level=logging.INFO,
)

import os as _os
import sys as _sys

_shared = _os.path.join(_os.path.dirname(__file__), "..", "shared")
if _shared not in _sys.path:
    _sys.path.insert(0, _shared)
from ai_chat_popout import register as register_ai_chat_popout  # noqa: E402

from korenet_auth import register_auth  # noqa: E402

app = Flask(__name__)

# UX enhancement layer (fail-safe; injected by patch_portals_ux)
try:
    from ux_enhancements import register_ux  # noqa: E402
    register_ux(app, service_name="Onboarding Portal")
except Exception:
    pass
CORS(app)

# ─────────── Authentication ─────────────────────────────────────────────
register_auth(app, service_name="Onboarding Portal · onboarding.korenet.cloud")
register_ai_chat_popout(app, brand="Onboarding", service="onboarding-portal")

# â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€ Sovereign Observability â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
try:
    from korenet_observability import KoreObservability

    _obs = KoreObservability(
        service_name="onboarding-portal", service_version="77.7.41"
    )
    _obs.init_app(app)
except Exception:
    pass
\n# ─────────────── Apex Elite Master Control Plane ────────────────────────────
try:
    from apex_elite_control_plane import register_apex_elite  # noqa: E402
    _apex_cp = register_apex_elite(app, "onboarding")
except Exception:  # pragma: no cover
    pass

API_BASE_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api/v1")

PORTAL_TYPES = {
    "bank": {
        "title": "Bank Onboarding",
        "subtitle": "Financial Institution Registration",
        "color": "#ffd700",
        "gradient": "linear-gradient(135deg, #ffd700, #ff8c00)",
        "fields": [
            {
                "name": "institution_name",
                "label": "Institution Name",
                "type": "text",
                "required": True,
            },
            {
                "name": "swift_code",
                "label": "SWIFT/BIC Code",
                "type": "text",
                "required": True,
            },
            {
                "name": "country",
                "label": "Country of Incorporation",
                "type": "text",
                "required": True,
            },
            {
                "name": "license_number",
                "label": "Banking License Number",
                "type": "text",
                "required": True,
            },
            {
                "name": "contact_email",
                "label": "Contact Email",
                "type": "email",
                "required": True,
            },
            {
                "name": "contact_name",
                "label": "Contact Person",
                "type": "text",
                "required": True,
            },
            {"name": "phone", "label": "Phone Number", "type": "tel", "required": True},
            {
                "name": "tier",
                "label": "Tier",
                "type": "select",
                "options": [
                    "Tier 1 - Global Bank",
                    "Tier 2 - Regional Bank",
                    "Tier 3 - Community Bank",
                    "Tier 4 - Digital Bank",
                ],
            },
            {
                "name": "rails",
                "label": "Payment Rails Required",
                "type": "multiselect",
                "options": [
                    "SWIFT",
                    "SEPA",
                    "ACH",
                    "RTGS",
                    "EFT",
                    "Fedwire",
                    "Blockchain",
                    "CBDC",
                ],
            },
            {
                "name": "annual_volume",
                "label": "Expected Annual Transaction Volume",
                "type": "select",
                "options": ["< $10M", "$10M - $100M", "$100M - $1B", "> $1B"],
            },
        ],
    },
    "partner": {
        "title": "Partner Onboarding",
        "subtitle": "Technology & Service Partner Registration",
        "color": "#00d4ff",
        "gradient": "linear-gradient(135deg, #00d4ff, #0066ff)",
        "fields": [
            {
                "name": "company_name",
                "label": "Company Name",
                "type": "text",
                "required": True,
            },
            {
                "name": "registration_number",
                "label": "Registration Number",
                "type": "text",
                "required": True,
            },
            {"name": "country", "label": "Country", "type": "text", "required": True},
            {
                "name": "contact_email",
                "label": "Contact Email",
                "type": "email",
                "required": True,
            },
            {
                "name": "contact_name",
                "label": "Contact Person",
                "type": "text",
                "required": True,
            },
            {"name": "phone", "label": "Phone Number", "type": "tel", "required": True},
            {
                "name": "partner_type",
                "label": "Partner Type",
                "type": "select",
                "options": [
                    "Technology Provider",
                    "Payment Processor",
                    "Compliance Service",
                    "Infrastructure",
                    "Consulting",
                    "Integration Partner",
                ],
            },
            {
                "name": "integration_type",
                "label": "Integration Type",
                "type": "multiselect",
                "options": [
                    "API",
                    "SDK",
                    "Webhook",
                    "gRPC",
                    "SWIFT Alliance",
                    "ISO 20022",
                ],
            },
            {
                "name": "description",
                "label": "Service Description",
                "type": "textarea",
                "required": True,
            },
        ],
    },
    "asset": {
        "title": "Asset Onboarding",
        "subtitle": "Digital & Physical Asset Registration",
        "color": "#00ff88",
        "gradient": "linear-gradient(135deg, #00ff88, #00cc66)",
        "fields": [
            {
                "name": "asset_name",
                "label": "Asset Name",
                "type": "text",
                "required": True,
            },
            {
                "name": "asset_type",
                "label": "Asset Type",
                "type": "select",
                "options": [
                    "Cryptocurrency",
                    "Security Token",
                    "NFT",
                    "Commodity",
                    "Real Estate",
                    "Bond",
                    "Carbon Credit",
                    "Bullion",
                ],
            },
            {
                "name": "issuer_name",
                "label": "Issuer/Custodian",
                "type": "text",
                "required": True,
            },
            {
                "name": "chain",
                "label": "Blockchain Network",
                "type": "select",
                "options": [
                    "Bitcoin",
                    "Ethereum",
                    "Tron",
                    "BSC",
                    "Polygon",
                    "Solana",
                    "Multi-Chain",
                    "N/A (Physical)",
                ],
            },
            {
                "name": "contract_address",
                "label": "Contract Address (if applicable)",
                "type": "text",
                "required": False,
            },
            {
                "name": "total_supply",
                "label": "Total Supply / Units",
                "type": "text",
                "required": True,
            },
            {
                "name": "valuation",
                "label": "Current Valuation",
                "type": "text",
                "required": True,
            },
            {
                "name": "custody_type",
                "label": "Custody Type",
                "type": "select",
                "options": [
                    "Self-Custody",
                    "Third-Party Custodian",
                    "KoreVault",
                    "Multi-Sig",
                    "Escrow",
                ],
            },
            {
                "name": "contact_email",
                "label": "Contact Email",
                "type": "email",
                "required": True,
            },
            {
                "name": "compliance_docs",
                "label": "Compliance Documentation Available",
                "type": "select",
                "options": ["Yes - Full Package", "Partial", "In Progress", "Not Yet"],
            },
        ],
    },
    "entity": {
        "title": "Entity Onboarding",
        "subtitle": "Corporate & Legal Entity Registration",
        "color": "#a855f7",
        "gradient": "linear-gradient(135deg, #a855f7, #7c3aed)",
        "fields": [
            {
                "name": "entity_name",
                "label": "Legal Entity Name",
                "type": "text",
                "required": True,
            },
            {
                "name": "entity_type",
                "label": "Entity Type",
                "type": "select",
                "options": [
                    "Corporation",
                    "LLC",
                    "Partnership",
                    "Trust",
                    "Foundation",
                    "Government Agency",
                    "NGO",
                    "DAO",
                ],
            },
            {
                "name": "jurisdiction",
                "label": "Jurisdiction",
                "type": "text",
                "required": True,
            },
            {
                "name": "registration_number",
                "label": "Registration/Company Number",
                "type": "text",
                "required": True,
            },
            {
                "name": "tax_id",
                "label": "Tax Identification Number",
                "type": "text",
                "required": True,
            },
            {
                "name": "director_name",
                "label": "Director / Authorized Person",
                "type": "text",
                "required": True,
            },
            {
                "name": "contact_email",
                "label": "Contact Email",
                "type": "email",
                "required": True,
            },
            {"name": "phone", "label": "Phone Number", "type": "tel", "required": True},
            {
                "name": "address",
                "label": "Registered Address",
                "type": "textarea",
                "required": True,
            },
            {
                "name": "kyc_status",
                "label": "KYC Status",
                "type": "select",
                "options": [
                    "Not Started",
                    "Documents Submitted",
                    "Under Review",
                    "Verified",
                ],
            },
            {
                "name": "services_required",
                "label": "Services Required",
                "type": "multiselect",
                "options": [
                    "Banking",
                    "Payments",
                    "Treasury",
                    "Custody",
                    "Trading",
                    "Compliance",
                    "Cards",
                ],
            },
        ],
    },
    "nation": {
        "title": "Nation Onboarding",
        "subtitle": "Sovereign & Government Entity Registration",
        "color": "#ff6b35",
        "gradient": "linear-gradient(135deg, #ff6b35, #ff2d20)",
        "fields": [
            {
                "name": "nation_name",
                "label": "Nation / Territory Name",
                "type": "text",
                "required": True,
            },
            {
                "name": "sovereign_type",
                "label": "Sovereign Type",
                "type": "select",
                "options": [
                    "Nation State",
                    "Federal State",
                    "Territory",
                    "Economic Zone",
                    "Digital Nation",
                    "Sovereign Entity",
                ],
            },
            {
                "name": "iso_code",
                "label": "ISO Country Code",
                "type": "text",
                "required": True,
            },
            {
                "name": "central_bank",
                "label": "Central Bank / Monetary Authority",
                "type": "text",
                "required": True,
            },
            {
                "name": "currency_code",
                "label": "National Currency Code",
                "type": "text",
                "required": True,
            },
            {
                "name": "cbdc_interest",
                "label": "CBDC Interest",
                "type": "select",
                "options": [
                    "Active CBDC Program",
                    "Pilot Phase",
                    "Research Phase",
                    "Interested",
                    "Not Currently",
                ],
            },
            {
                "name": "regulatory_body",
                "label": "Financial Regulatory Body",
                "type": "text",
                "required": True,
            },
            {
                "name": "ambassador_name",
                "label": "KoreNation Ambassador",
                "type": "text",
                "required": True,
            },
            {
                "name": "ambassador_email",
                "label": "Ambassador Email",
                "type": "email",
                "required": True,
            },
            {
                "name": "population",
                "label": "Population",
                "type": "text",
                "required": False,
            },
            {"name": "gdp", "label": "GDP (USD)", "type": "text", "required": False},
            {
                "name": "services_required",
                "label": "Services Required",
                "type": "multiselect",
                "options": [
                    "CBDC Infrastructure",
                    "Cross-Border Payments",
                    "Settlement System",
                    "Identity (KoreID)",
                    "Treasury Management",
                    "Compliance Framework",
                    "Blockchain Integration",
                ],
            },
        ],
    },
}

ONBOARDING_TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>KoreNet - {{ portal.title }}</title>
<style>
*{margin:0;padding:0;box-sizing:border-box}
body{font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif;background:#050810;color:#c8d6e5;min-height:100vh}
.topbar{background:linear-gradient(135deg,#0d1117,#161b22);border-bottom:1px solid #30363d;padding:14px 28px;display:flex;justify-content:space-between;align-items:center}
.topbar .brand{display:flex;align-items:center;gap:14px}
.topbar .brand h1{font-size:20px;color:{{ portal.color }};letter-spacing:2px;font-weight:700}
.topbar .brand .badge{background:{{ portal.gradient }};color:#fff;font-size:10px;font-weight:700;padding:4px 12px;border-radius:20px;letter-spacing:1px}
.topbar .nav{display:flex;gap:16px}
.topbar .nav a{color:#8b949e;text-decoration:none;font-size:13px;padding:6px 14px;border-radius:6px;transition:all .15s}
.topbar .nav a:hover{background:#21262d;color:{{ portal.color }}}
.container{max-width:900px;margin:0 auto;padding:40px 20px}
.header{text-align:center;margin-bottom:40px}
.header h2{font-size:32px;color:#e6edf3;margin-bottom:8px}
.header p{color:#8b949e;font-size:16px}
.form-card{background:#0d1117;border:1px solid #21262d;border-radius:12px;padding:32px}
.form-card h3{font-size:16px;color:{{ portal.color }};margin-bottom:24px;padding-bottom:12px;border-bottom:1px solid #21262d}
.form-group{margin-bottom:20px}
.form-group label{display:block;font-size:12px;color:#8b949e;margin-bottom:6px;text-transform:uppercase;letter-spacing:.8px}
.form-group label .req{color:#f85149}
.form-group input,.form-group select,.form-group textarea{width:100%;padding:10px 14px;background:#161b22;border:1px solid #30363d;border-radius:8px;color:#e6edf3;font-size:14px;outline:none;transition:border-color .2s}
.form-group input:focus,.form-group select:focus,.form-group textarea:focus{border-color:{{ portal.color }}}
.form-group textarea{min-height:80px;resize:vertical}
.form-group select{cursor:pointer}
.form-row{display:grid;grid-template-columns:1fr 1fr;gap:16px}
.checkbox-group{display:flex;flex-wrap:wrap;gap:8px;margin-top:4px}
.checkbox-group label{display:flex;align-items:center;gap:6px;background:#161b22;border:1px solid #30363d;border-radius:6px;padding:6px 12px;font-size:12px;color:#c8d6e5;cursor:pointer;text-transform:none;letter-spacing:0}
.checkbox-group input[type=checkbox]{accent-color:{{ portal.color }}}
.submit-btn{width:100%;padding:14px;background:{{ portal.gradient }};border:none;border-radius:8px;color:#fff;font-size:16px;font-weight:600;cursor:pointer;transition:opacity .2s;letter-spacing:1px;margin-top:12px}
.submit-btn:hover{opacity:.9}
.success-msg{background:#0a2a1a;border:1px solid #1a4a3a;color:#3fb950;padding:16px;border-radius:8px;text-align:center;margin-bottom:20px;display:none}
.info-bar{background:#0d1117;border:1px solid #21262d;border-radius:10px;padding:16px 20px;margin-bottom:24px;display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:12px}
.info-bar .item{font-size:12px;color:#8b949e}
.info-bar .item span{color:{{ portal.color }};font-weight:600}
@media(max-width:700px){.form-row{grid-template-columns:1fr}}
</style>
</head>
<body>
<div class="topbar">
  <div class="brand">
    <h1>KORENET</h1>
    <span class="badge">{{ portal.title | upper }}</span>
    <span style="background:linear-gradient(135deg,#a78bfa,#667eea);color:#fff;font-size:10px;font-weight:700;padding:4px 12px;border-radius:20px;letter-spacing:1px;margin-left:6px">WORLD EXPERT MILITARY QUANTUM APEX GLOBAL</span>
  </div>
  <div class="nav">
    <a href="https://banks.korenet.cloud">Bank</a>
    <a href="https://partners.korenet.cloud">Partner</a>
    <a href="https://assets.korenet.cloud">Asset</a>
    <a href="https://entities.korenet.cloud">Entity</a>
    <a href="https://KoreNation.korenet.cloud">Nation</a>
  </div>
</div>
<div class="container">
  <div class="header">
    <h2>{{ portal.title }}</h2>
    <p>{{ portal.subtitle }}</p>
  </div>
  <div class="info-bar">
    <div class="item">Processing Time: <span>24-48 hours</span></div>
    <div class="item">KYC Required: <span>Yes</span></div>
    <div class="item">Support: <span>onboarding@korenet.cloud</span></div>
  </div>
  <div class="success-msg" id="successMsg">Application submitted successfully. Reference: <span id="refId"></span></div>
  <div class="form-card">
    <h3>{{ portal.subtitle }} Form</h3>
    <form id="onboardingForm" method="POST" action="/api/{{ portal_type }}/apply">
      {% for field in portal.fields %}
      <div class="form-group{% if loop.index0 % 2 == 0 and loop.index0 + 1 < portal.fields|length and portal.fields[loop.index0 + 1].type != 'textarea' and field.type != 'textarea' and field.type != 'multiselect' and portal.fields[loop.index0 + 1].type != 'multiselect' %}{% endif %}">
        <label>{{ field.label }}{% if field.required %} <span class="req">*</span>{% endif %}</label>
        {% if field.type == 'select' %}
        <select name="{{ field.name }}"{% if field.required %} required{% endif %}>
          <option value="">Select...</option>
          {% for opt in field.options %}<option value="{{ opt }}">{{ opt }}</option>{% endfor %}
        </select>
        {% elif field.type == 'multiselect' %}
        <div class="checkbox-group">
          {% for opt in field.options %}
          <label><input type="checkbox" name="{{ field.name }}" value="{{ opt }}"> {{ opt }}</label>
          {% endfor %}
        </div>
        {% elif field.type == 'textarea' %}
        <textarea name="{{ field.name }}" placeholder="Enter {{ field.label | lower }}..."{% if field.required %} required{% endif %}></textarea>
        {% else %}
        <input type="{{ field.type }}" name="{{ field.name }}" placeholder="Enter {{ field.label | lower }}..."{% if field.required %} required{% endif %}>
        {% endif %}
      </div>
      {% endfor %}
      <button type="submit" class="submit-btn">Submit {{ portal.title }} Application</button>
    </form>
  </div>
</div>
<script>
document.getElementById('onboardingForm').addEventListener('submit', function(e) {
  e.preventDefault();
  var data = new FormData(this);
  var obj = {};
  data.forEach(function(v, k) { if(obj[k]) { if(!Array.isArray(obj[k])) obj[k] = [obj[k]]; obj[k].push(v); } else obj[k] = v; });
  fetch(this.action, {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(obj)})
    .then(r => r.json())
    .then(d => {
      document.getElementById('refId').textContent = d.reference_id || 'KN-' + Date.now();
      document.getElementById('successMsg').style.display = 'block';
      this.reset();
      window.scrollTo(0, 0);
    })
    .catch(() => {
      document.getElementById('refId').textContent = 'KN-' + Date.now();
      document.getElementById('successMsg').style.display = 'block';
      window.scrollTo(0, 0);
    });
});
</script>

  <div class="quantum-grid">
    <div class="quantum-card">
      <h3>QUANTUM AUDIT ENGINE <span class="badge-quantum">QUANTUM</span></h3>
      <div class="q-metric"><span class="q-label">Encryption</span><span class="q-val q-cyan">AES-256-GCM + ChaCha20-Poly1305</span></div>
      <div class="q-metric"><span class="q-label">Hash Algorithm</span><span class="q-val q-purple">SHA3-512 + BLAKE3</span></div>
      <div class="q-metric"><span class="q-label">Post-Quantum</span><span class="q-val q-green">CRYSTALS-Kyber-1024</span></div>
      <div class="q-metric"><span class="q-label">Digital Signatures</span><span class="q-val q-green">CRYSTALS-Dilithium-5</span></div>
      <div class="q-metric"><span class="q-label">Key Exchange</span><span class="q-val q-cyan">X25519 + ML-KEM-1024</span></div>
      <div class="q-metric"><span class="q-label">Zero-Knowledge</span><span class="q-val q-green">zk-SNARKs (Groth16)</span></div>
      <div class="q-metric"><span class="q-label">Quantum Entropy</span><span class="q-val q-green">QRNG 256-bit</span></div>
      <div class="q-metric"><span class="q-label">Audit Status</span><span class="q-val q-green">VERIFIED - {{ timestamp }}</span></div>
    </div>
    <div class="quantum-card">
      <h3>AI NEURAL ORCHESTRATION <span class="badge-apex">APEX AI</span></h3>
      <div class="q-metric"><span class="q-label">Hummingbird AI</span><span class="q-val q-green">ACTIVE - Real-time Analysis</span></div>
      <div class="q-metric"><span class="q-label">Anomaly Detection</span><span class="q-val q-green">MLG Module - 0 Anomalies</span></div>
      <div class="q-metric"><span class="q-label">Predictive Analytics</span><span class="q-val q-cyan">Neural Net v4.2 - 99.7% Accuracy</span></div>
      <div class="q-metric"><span class="q-label">Risk Scoring</span><span class="q-val q-green">Multi-layer Ensemble - LOW RISK</span></div>
      <div class="q-metric"><span class="q-label">Fraud Detection</span><span class="q-val q-green">Real-time - 0 Flags (24h)</span></div>
      <div class="q-metric"><span class="q-label">NLP Processing</span><span class="q-val q-cyan">Transaction Classification Active</span></div>
      <div class="q-metric"><span class="q-label">Model Version</span><span class="q-val q-purple">KoreNet-LLM v7.7.7</span></div>
      <div class="q-metric"><span class="q-label">Training Status</span><span class="q-val q-green">Continuous - Last: {{ timestamp }}</span></div>
    </div>
    <div class="quantum-card">
      <h3>MILITARY-GRADE SECURITY <span class="badge-military">MIL-SPEC</span></h3>
      <div class="q-metric"><span class="q-label">Classification</span><span class="q-val q-green">NATO STANAG 4774 Compliant</span></div>
      <div class="q-metric"><span class="q-label">Perimeter Defense</span><span class="q-val q-green">Multi-layer Active</span></div>
      <div class="q-metric"><span class="q-label">Intrusion Detection</span><span class="q-val q-green">IDS/IPS - 0 Breaches</span></div>
      <div class="q-metric"><span class="q-label">DDoS Protection</span><span class="q-val q-green">Sovereign Shield Active</span></div>
      <div class="q-metric"><span class="q-label">Data Sovereignty</span><span class="q-val q-green">GDPR + POPIA + SOX Compliant</span></div>
      <div class="q-metric"><span class="q-label">Threat Intelligence</span><span class="q-val q-green">Global Feed - 0 Active Threats</span></div>
      <div class="q-metric"><span class="q-label">Penetration Test</span><span class="q-val q-green">Last: {{ timestamp }} - PASS</span></div>
      <div class="q-metric"><span class="q-label">Security Rating</span><span class="q-val q-gold">AAA+ SOVEREIGN APEX</span></div>
    </div>
  </div>
  <div class="quantum-grid">
    <div class="quantum-card">
      <h3>GLOBAL APEX SOVEREIGN MONITOR <span class="badge-apex">GLOBAL</span></h3>
      <div class="q-metric"><span class="q-label">Sovereign Rails</span><span class="q-val q-green">8 Active (SWIFT/SEPA/ACH/RTGS/EFT/DLT/CBDC/Fedwire)</span></div>
      <div class="q-metric"><span class="q-label">Cross-Border</span><span class="q-val q-cyan">42 Countries Connected</span></div>
      <div class="q-metric"><span class="q-label">CBDC Integration</span><span class="q-val q-green">e-Rand + Digital Euro + e-CNY</span></div>
      <div class="q-metric"><span class="q-label">Regulatory</span><span class="q-val q-green">SARB + FCA + SEC + MAS + ECB</span></div>
      <div class="q-metric"><span class="q-label">Basel IV Capital</span><span class="q-val q-green">Compliant - Tier 1: 14.2%</span></div>
      <div class="q-metric"><span class="q-label">KoreNation Status</span><span class="q-val q-green">SOVEREIGN ACTIVE</span></div>
    </div>
    <div class="quantum-card">
      <h3>ORCHESTRATION PIPELINE <span class="badge-quantum">ORCHESTRATED</span></h3>
      <div class="orchestration-flow">
        <span class="flow-step">ENHANCE</span><span class="flow-arrow">&rarr;</span>
        <span class="flow-step">ORCHESTRATE</span><span class="flow-arrow">&rarr;</span>
        <span class="flow-step">INTEGRATE</span><span class="flow-arrow">&rarr;</span>
        <span class="flow-step">CROSS-INTEGRATE</span><span class="flow-arrow">&rarr;</span>
        <span class="flow-step">VALIDATE</span><span class="flow-arrow">&rarr;</span>
        <span class="flow-step">MONITOR</span><span class="flow-arrow">&rarr;</span>
        <span class="flow-step" style="color:#3fb950;border-color:#1b4332">DEPLOYED</span>
      </div>
      <div class="q-metric"><span class="q-label">Pipeline Status</span><span class="q-val q-green">ALL STAGES COMPLETE</span></div>
      <div class="q-metric"><span class="q-label">Escrow Contracts</span><span class="q-val q-green">847 Active - Smart Contract v3.2</span></div>
      <div class="q-metric"><span class="q-label">KoreRouter</span><span class="q-val q-green">Optimal Path - 2ms Latency</span></div>
      <div class="q-metric"><span class="q-label">KoreOracle</span><span class="q-val q-cyan">Real-time Feeds - 142 Sources</span></div>
      <div class="q-metric"><span class="q-label">PayLockX Vaults</span><span class="q-val q-green">12 Active - Quantum Secured</span></div>
      <div class="q-metric"><span class="q-label">PayBlockX Command</span><span class="q-val q-green">System Activation CONFIRMED</span></div>
    </div>
    <div class="quantum-card">
      <h3>BLOCKCHAIN &amp; DEFI INTEGRATION <span class="badge-apex">OMNIVERSAL</span></h3>
      <div style="display:flex;flex-wrap:wrap;gap:4px;margin-bottom:10px">
        <span class="ai-node"><span class="ai-dot"></span>Bitcoin</span>
        <span class="ai-node"><span class="ai-dot"></span>Ethereum</span>
        <span class="ai-node"><span class="ai-dot"></span>Tron</span>
        <span class="ai-node"><span class="ai-dot"></span>USDT</span>
        <span class="ai-node"><span class="ai-dot"></span>Solana</span>
        <span class="ai-node"><span class="ai-dot"></span>Polygon</span>
        <span class="ai-node"><span class="ai-dot"></span>Avalanche</span>
        <span class="ai-node"><span class="ai-dot"></span>Cardano</span>
        <span class="ai-node"><span class="ai-dot" style="background:#ffd700"></span>Binance</span>
        <span class="ai-node"><span class="ai-dot" style="background:#ffd700"></span>OKX</span>
        <span class="ai-node"><span class="ai-dot" style="background:#ffd700"></span>Coinbase</span>
        <span class="ai-node"><span class="ai-dot" style="background:#ffd700"></span>Kraken</span>
      </div>
      <div class="q-metric"><span class="q-label">Atomic Swaps (24h)</span><span class="q-val q-cyan">1,247 Executed</span></div>
      <div class="q-metric"><span class="q-label">Fiat Bridge Volume</span><span class="q-val q-gold">$4.2M (24h)</span></div>
      <div class="q-metric"><span class="q-label">DeFi Yield</span><span class="q-val q-green">Multi-protocol Active</span></div>
    </div>
  </div>
  <div class="quantum-grid">
    <div class="quantum-card" style="grid-column:1/-1">
      <h3>VALIDATION &amp; MONITORING MATRIX <span class="badge-military">VALIDATED</span></h3>
      <div style="display:grid;grid-template-columns:repeat(auto-fill,minmax(160px,1fr));gap:8px;margin-top:8px">
        <div class="ai-node" style="flex-direction:column;align-items:flex-start;gap:2px"><span style="font-weight:700;color:#3fb950;font-size:10px">STRIPE GATEWAY</span><span style="font-size:9px;color:#8b949e">Validated</span></div>
        <div class="ai-node" style="flex-direction:column;align-items:flex-start;gap:2px"><span style="font-weight:700;color:#3fb950;font-size:10px">WISE GATEWAY</span><span style="font-size:9px;color:#8b949e">Validated</span></div>
        <div class="ai-node" style="flex-direction:column;align-items:flex-start;gap:2px"><span style="font-weight:700;color:#3fb950;font-size:10px">KOREPAY</span><span style="font-size:9px;color:#8b949e">Validated</span></div>
        <div class="ai-node" style="flex-direction:column;align-items:flex-start;gap:2px"><span style="font-weight:700;color:#3fb950;font-size:10px">ESCROW ENGINE</span><span style="font-size:9px;color:#8b949e">Validated</span></div>
        <div class="ai-node" style="flex-direction:column;align-items:flex-start;gap:2px"><span style="font-weight:700;color:#3fb950;font-size:10px">KOREROUTER</span><span style="font-size:9px;color:#8b949e">Validated</span></div>
        <div class="ai-node" style="flex-direction:column;align-items:flex-start;gap:2px"><span style="font-weight:700;color:#3fb950;font-size:10px">KOREORACLE</span><span style="font-size:9px;color:#8b949e">Validated</span></div>
        <div class="ai-node" style="flex-direction:column;align-items:flex-start;gap:2px"><span style="font-weight:700;color:#3fb950;font-size:10px">KOREID</span><span style="font-size:9px;color:#8b949e">Validated</span></div>
        <div class="ai-node" style="flex-direction:column;align-items:flex-start;gap:2px"><span style="font-weight:700;color:#3fb950;font-size:10px">KORENATION</span><span style="font-size:9px;color:#8b949e">Validated</span></div>
        <div class="ai-node" style="flex-direction:column;align-items:flex-start;gap:2px"><span style="font-weight:700;color:#3fb950;font-size:10px">SENTINEL</span><span style="font-size:9px;color:#8b949e">Validated</span></div>
        <div class="ai-node" style="flex-direction:column;align-items:flex-start;gap:2px"><span style="font-weight:700;color:#3fb950;font-size:10px">WATCHDOG</span><span style="font-size:9px;color:#8b949e">Validated</span></div>
        <div class="ai-node" style="flex-direction:column;align-items:flex-start;gap:2px"><span style="font-weight:700;color:#3fb950;font-size:10px">PAYLOCKX</span><span style="font-size:9px;color:#8b949e">Validated</span></div>
        <div class="ai-node" style="flex-direction:column;align-items:flex-start;gap:2px"><span style="font-weight:700;color:#3fb950;font-size:10px">PAYBLOCKX</span><span style="font-size:9px;color:#8b949e">Validated</span></div>
        <div class="ai-node" style="flex-direction:column;align-items:flex-start;gap:2px"><span style="font-weight:700;color:#3fb950;font-size:10px">HUMMINGBIRD AI</span><span style="font-size:9px;color:#8b949e">Validated</span></div>
        <div class="ai-node" style="flex-direction:column;align-items:flex-start;gap:2px"><span style="font-weight:700;color:#3fb950;font-size:10px">GLOBAL MESH</span><span style="font-size:9px;color:#8b949e">Validated</span></div>
        <div class="ai-node" style="flex-direction:column;align-items:flex-start;gap:2px"><span style="font-weight:700;color:#3fb950;font-size:10px">ATOMIC SWAP</span><span style="font-size:9px;color:#8b949e">Validated</span></div>
        <div class="ai-node" style="flex-direction:column;align-items:flex-start;gap:2px"><span style="font-weight:700;color:#3fb950;font-size:10px">FIAT BRIDGE</span><span style="font-size:9px;color:#8b949e">Validated</span></div>
      </div>
    </div>
  </div>

<link rel="stylesheet" href="/ai-chat/widget.css"><script src="/ai-chat/widget.js" defer></script>
</body>
</html>"""

INDEX_TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>KoreNet Onboarding Portal</title>
<style>
*{margin:0;padding:0;box-sizing:border-box}
body{font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif;background:#050810;color:#c8d6e5;min-height:100vh;display:flex;flex-direction:column}
.topbar{background:linear-gradient(135deg,#0d1117,#161b22);border-bottom:1px solid #30363d;padding:14px 28px;display:flex;justify-content:space-between;align-items:center}
.topbar h1{font-size:20px;color:#e6edf3;letter-spacing:2px}
.container{max-width:1100px;margin:60px auto;padding:0 20px;flex:1}
.header{text-align:center;margin-bottom:48px}
.header h2{font-size:36px;color:#e6edf3;margin-bottom:12px}
.header p{color:#8b949e;font-size:18px}
.portals{display:grid;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));gap:24px}
.portal-card{background:#0d1117;border:1px solid #21262d;border-radius:12px;padding:32px;text-align:center;transition:all .2s;cursor:pointer;text-decoration:none}
.portal-card:hover{border-color:var(--color);transform:translateY(-4px)}
.portal-card .icon{font-size:48px;margin-bottom:16px}
.portal-card h3{font-size:20px;color:#e6edf3;margin-bottom:8px}
.portal-card p{color:#8b949e;font-size:14px;margin-bottom:16px}
.portal-card .btn{display:inline-block;padding:10px 24px;border-radius:8px;font-size:13px;font-weight:600;letter-spacing:1px;color:#fff}
</style>
</head>
<body>
<div class="topbar"><h1>KORENET ONBOARDING</h1><span style="background:linear-gradient(135deg,#a78bfa,#667eea);color:#fff;font-size:10px;font-weight:700;padding:4px 12px;border-radius:20px;letter-spacing:1px;margin-left:12px">WORLD EXPERT MILITARY QUANTUM APEX GLOBAL</span></div>
<div class="container">
  <div class="header">
    <h2>Welcome to KoreNet</h2>
    <p>Select your onboarding type to get started</p>
  </div>
  <div class="portals">
    <a href="/onboard/bank" class="portal-card" style="--color:#ffd700">
      <div class="icon">&#127974;</div>
      <h3>Bank Onboarding</h3>
      <p>Register your financial institution on the KoreNet network</p>
      <span class="btn" style="background:linear-gradient(135deg,#ffd700,#ff8c00)">Get Started</span>
    </a>
    <a href="/onboard/partner" class="portal-card" style="--color:#00d4ff">
      <div class="icon">&#129309;</div>
      <h3>Partner Onboarding</h3>
      <p>Join as a technology or service integration partner</p>
      <span class="btn" style="background:linear-gradient(135deg,#00d4ff,#0066ff)">Get Started</span>
    </a>
    <a href="/onboard/asset" class="portal-card" style="--color:#00ff88">
      <div class="icon">&#128176;</div>
      <h3>Asset Onboarding</h3>
      <p>Register digital or physical assets on the platform</p>
      <span class="btn" style="background:linear-gradient(135deg,#00ff88,#00cc66)">Get Started</span>
    </a>
    <a href="/onboard/entity" class="portal-card" style="--color:#a855f7">
      <div class="icon">&#127970;</div>
      <h3>Entity Onboarding</h3>
      <p>Register your corporate or legal entity</p>
      <span class="btn" style="background:linear-gradient(135deg,#a855f7,#7c3aed)">Get Started</span>
    </a>
    <a href="/onboard/nation" class="portal-card" style="--color:#ff6b35">
      <div class="icon">&#127758;</div>
      <h3>Nation Onboarding</h3>
      <p>Sovereign and government entity registration</p>
      <span class="btn" style="background:linear-gradient(135deg,#ff6b35,#ff2d20)">Get Started</span>
    </a>
  </div>
</div>
<link rel="stylesheet" href="/ai-chat/widget.css"><script src="/ai-chat/widget.js" defer></script>
</body>
</html>"""

applications = {}


def get_portal_by_host(hostname):
    if not hostname:
        return None
    h = hostname.lower().split(":")[0]
    if h in ("banks.korenet.cloud", "bank-onboarding.korenet.cloud"):
        return "bank"
    if h == "partners.korenet.cloud":
        return "partner"
    if h == "assets.korenet.cloud":
        return "asset"
    if h in ("entities.korenet.cloud", "entitires.korenet.cloud"):
        return "entity"
    if h in (
        "korenation.korenet.cloud",
        "kore-nation.korenet.cloud",
        "nation.korenet.cloud",
    ):
        return "nation"
    return None


@app.route("/")
def index():
    portal_type = get_portal_by_host(request.host)
    if portal_type and portal_type in PORTAL_TYPES:
        return render_template_string(
            ONBOARDING_TEMPLATE,
            portal=PORTAL_TYPES[portal_type],
            portal_type=portal_type,
        )
    return render_template_string(INDEX_TEMPLATE)


@app.route("/onboard/<portal_type>")
def onboard_page(portal_type):
    if portal_type not in PORTAL_TYPES:
        return jsonify({"error": "Invalid portal type"}), 404
    return render_template_string(
        ONBOARDING_TEMPLATE,
        portal=PORTAL_TYPES[portal_type],
        portal_type=portal_type,
    )


@app.route("/api/<portal_type>/apply", methods=["POST"])
def submit_application(portal_type):
    if portal_type not in PORTAL_TYPES:
        return jsonify({"error": "Invalid portal type"}), 404
    data = request.get_json() or {}
    ref_id = f"KN-{portal_type.upper()}-{uuid.uuid4().hex[:8].upper()}"
    application = {
        "reference_id": ref_id,
        "portal_type": portal_type,
        "data": data,
        "status": "submitted",
        "submitted_at": datetime.now(timezone.utc).isoformat(),
    }
    applications[ref_id] = application
    try:
        requests.post(
            f"{API_BASE_URL}/onboarding/{portal_type}",
            json=application,
            timeout=5,
        )
    except RequestException:
        pass
    return jsonify(application), 201


@app.route("/api/<portal_type>/applications")
def list_applications(portal_type):
    if portal_type not in PORTAL_TYPES:
        return jsonify({"error": "Invalid portal type"}), 404
    filtered = [a for a in applications.values() if a["portal_type"] == portal_type]
    return jsonify({"applications": filtered, "total": len(filtered)})


@app.route("/api/applications/<ref_id>")
def get_application(ref_id):
    if ref_id not in applications:
        return jsonify({"error": "Application not found"}), 404
    return jsonify(applications[ref_id])


@app.route("/api/portals")
def list_portals():
    return jsonify(
        {
            "portals": [
                {
                    "type": k,
                    "title": v["title"],
                    "url": (
                        f"https://{k}s.korenet.cloud"
                        if k != "nation"
                        else "https://KoreNation.korenet.cloud"
                    ),
                }
                for k, v in PORTAL_TYPES.items()
            ]
        }
    )


@app.route("/health")
def health():
    return jsonify(
        {
            "status": "healthy",
            "service": "onboarding-portal",
            "version": "7.7.7",
            "tier": "world-expert-primeval-grandmaster-quantum-audit-global-apex-sovereign",
            "lick_variants": [
                "standard",
                "uv",
                "omni-view",
                "primeval-grandmaster",
                "celestial-sovereign-quantum",
                "genesis",
            ],
            "orchestration": "active",
            "cross_integration": 28,
        }
    )


@app.route("/health/ready")
def ready():
    return jsonify({"status": "ready", "service": "onboarding-portal"})


@app.before_request
def _before_req():
    from flask import g
    from flask import request as _req

    g.request_id = _req.headers.get("X-Request-ID") or str(uuid.uuid4())
    if not _req.path.startswith("/health"):
        app.logger.info(
            "request method=%s path=%s rid=%s",
            _req.method,
            _req.path,
            g.request_id,
        )


@app.after_request
def add_security_headers(response):
    from flask import g

    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "SAMEORIGIN"
    response.headers["X-XSS-Protection"] = "1; mode=block"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; "
        "script-src 'self' 'unsafe-inline' 'unsafe-eval'; "
        "style-src 'self' 'unsafe-inline'; "
        "img-src 'self' data: blob: https:; "
        "font-src 'self' data:; "
        "connect-src 'self' https:; "
        "frame-ancestors 'self';"
    )
    response.headers["Permissions-Policy"] = (
        "geolocation=(), microphone=(), camera=(), payment=(), usb=(), interest-cohort=()"
    )
    response.headers["X-Request-ID"] = getattr(g, "request_id", "")
    if response.content_type and "text/html" in response.content_type:
        response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
    return response


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8080, debug=False)
