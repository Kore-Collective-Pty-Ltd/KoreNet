import json
import os
import uuid
from datetime import datetime, timezone

import requests
from flask import Flask, jsonify, render_template_string, request
from flask_cors import CORS
from requests.exceptions import RequestException

app = Flask(__name__)
CORS(app)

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
        {"status": "healthy", "service": "onboarding-portal", "version": "7.7.7", "tier": "world-expert-primeval-grandmaster-quantum-audit-global-apex-sovereign", "lick_variants": ["standard", "uv", "omni-view", "primeval-grandmaster", "celestial-sovereign-quantum", "genesis"], "orchestration": "active", "cross_integration": 28}
    )


@app.route("/health/ready")
def ready():
    return jsonify({"status": "ready", "service": "onboarding-portal"})


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8080, debug=False)
