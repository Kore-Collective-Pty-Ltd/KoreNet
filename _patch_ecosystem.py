"""
KoreNet Ecosystem Mega-Enhancement Patch Script
Adds:
  1. Ecosystem section to _sidebar() in all standard dashboard services
  2. Floating quick-launch grid overlay to PAGE_TEMPLATE in all services
Run from repo root: python _patch_ecosystem.py
"""
import os

SERVICES_DIR = "services"

# Exact SIDEBAR_OLD pattern to find (what's currently in _sidebar())
SIDEBAR_OLD = """    for section, items in links:
        html += f'<div class="section">{section}</div>'
        for label, href in items:
            cls = ' class="active"' if href == active else ""
            html += f'<a href="{href}"{cls}>{label}</a>'
    return html"""

# Updated version with ecosystem appended
SIDEBAR_NEW = """    for section, items in links:
        html += f'<div class="section">{section}</div>'
        for label, href in items:
            cls = ' class="active"' if href == active else ""
            html += f'<a href="{href}"{cls}>{label}</a>'
    html += '<div class="section" style="border-top:1px solid #1a3a6a;margin-top:10px;padding-top:4px">Ecosystem</div>'
    for _lbl, _url in [
        ('SuperAdmin', 'https://superadmin.korenet.cloud'),
        ('Command', 'https://command-dashboard.korenet.cloud'),
        ('Payments', 'https://payments.korenet.cloud'),
        ('Settlements', 'https://settlements.korenet.cloud'),
        ('Treasury', 'https://treasury.korenet.cloud'),
        ('Ledger', 'https://ledger.korenet.cloud'),
        ('Exchange', 'https://exchange.korenet.cloud'),
        ('DEX', 'https://dex.korenet.cloud'),
        ('SWIFT', 'https://swift.korenet.cloud'),
        ('GBCC', 'https://gbcc-dashboard.korenet.cloud'),
        ('Sentinel', 'https://sentinel.korenet.cloud'),
        ('Compliance', 'https://compliance-dashboard.korenet.cloud'),
        ('Governance', 'https://governance-dashboard.korenet.cloud'),
        ('Bank Rails', 'https://bank.korenet.cloud'),
        ('LICK', 'https://lick.korenet.cloud'),
        ('CRM', 'https://crm.korenet.cloud'),
        ('NCD', 'https://ncd.korenet.cloud'),
        ('Benjii AI', 'https://benjii.korenet.cloud'),
        ('KoreOne', 'https://one.korenet.cloud'),
        ('Auth', 'https://auth-dashboard.korenet.cloud'),
        ('IRR', 'https://irr.korenet.cloud'),
        ('Vault', 'https://vault.korenet.cloud'),
        ('Portal', 'https://portal.korenet.cloud'),
        ('KIP', 'https://kip.korenet.cloud'),
        ('AILE', 'https://aile.korenet.cloud'),
        ('Elite Bank', 'https://elite.korenet.cloud'),
        ('Overdraft', 'https://overdraft.korenet.cloud'),
    ]:
        html += f'<a href="{_url}" target="_blank" style="font-size:11px;padding:5px 20px;color:#5a7a9e">{_lbl}</a>'
    return html"""

# Floating grid HTML to inject before </body></html>""" in PAGE_TEMPLATE
FLOATING_GRID = """<style>
.kore-fab{position:fixed;bottom:24px;right:24px;z-index:9999;background:linear-gradient(135deg,#0a1628,#0d1f3c);border:1px solid #00d4ff50;border-radius:50%;width:44px;height:44px;display:flex;align-items:center;justify-content:center;cursor:pointer;box-shadow:0 4px 20px #00d4ff15;transition:all .2s;color:#00d4ff;font-size:18px;text-decoration:none;font-weight:700}
.kore-fab:hover{transform:scale(1.12);box-shadow:0 6px 28px #00d4ff35;border-color:#00d4ff}
.kore-eo{display:none;position:fixed;inset:0;z-index:10000;background:#060a10ee;backdrop-filter:blur(6px);overflow-y:auto;padding:28px}
.kore-eo.open{display:block}
.kore-eo-hd{display:flex;align-items:center;justify-content:space-between;margin-bottom:20px;padding-bottom:16px;border-bottom:1px solid #1a3a6a}
.kore-eo-hd h2{font-size:18px;font-weight:700;color:#00d4ff;letter-spacing:2px;margin:0}
.kore-eo-x{background:none;border:1px solid #1a3a6a;color:#8b949e;padding:5px 14px;cursor:pointer;border-radius:4px;font-size:13px}
.kore-eo-x:hover{color:#fff;border-color:#00d4ff}
.kore-eo-sec{color:#2a4a6a;font-size:10px;font-weight:700;letter-spacing:2px;text-transform:uppercase;margin:18px 0 8px;grid-column:1/-1}
.kore-eo-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:10px}
.kore-eo-card{background:#0a1628;border:1px solid #1a3a6a;border-radius:8px;padding:12px 14px;text-decoration:none;display:flex;flex-direction:column;gap:4px;transition:all .15s}
.kore-eo-card:hover{background:#0d1f3c;border-color:#00d4ff60;transform:translateY(-2px)}
.kore-eo-card b{color:#c8d6e5;font-size:13px;font-weight:600}
.kore-eo-card span{color:#5a7a9e;font-size:11px}
</style>
<button class="kore-fab" onclick="document.getElementById('koreEo').classList.toggle('open')" title="KoreNet Ecosystem Grid">&#9783;</button>
<div class="kore-eo" id="koreEo">
<div class="kore-eo-hd"><h2>&#11042; KORENET ECOSYSTEM</h2><button class="kore-eo-x" onclick="document.getElementById('koreEo').classList.remove('open')">X Close</button></div>
<div class="kore-eo-grid">
<div class="kore-eo-sec">Command &amp; Control</div>
<a class="kore-eo-card" href="https://superadmin.korenet.cloud" target="_blank"><b>SuperAdmin</b><span>Platform admin</span></a>
<a class="kore-eo-card" href="https://command-dashboard.korenet.cloud" target="_blank"><b>Command</b><span>Ops command center</span></a>
<a class="kore-eo-card" href="https://auth-dashboard.korenet.cloud" target="_blank"><b>Auth</b><span>Identity &amp; access</span></a>
<a class="kore-eo-card" href="https://benjii.korenet.cloud" target="_blank"><b>Benjii AI</b><span>AI orchestration</span></a>
<div class="kore-eo-sec">Finance &amp; Payments</div>
<a class="kore-eo-card" href="https://payments.korenet.cloud" target="_blank"><b>Payments</b><span>Payment execution</span></a>
<a class="kore-eo-card" href="https://settlements.korenet.cloud" target="_blank"><b>Settlements</b><span>Settlement processing</span></a>
<a class="kore-eo-card" href="https://treasury.korenet.cloud" target="_blank"><b>Treasury</b><span>Treasury management</span></a>
<a class="kore-eo-card" href="https://ledger.korenet.cloud" target="_blank"><b>Ledger</b><span>General ledger</span></a>
<a class="kore-eo-card" href="https://bank.korenet.cloud" target="_blank"><b>Bank Rails</b><span>Banking infrastructure</span></a>
<a class="kore-eo-card" href="https://swift.korenet.cloud" target="_blank"><b>SWIFT</b><span>SWIFT messaging</span></a>
<a class="kore-eo-card" href="https://gbcc-dashboard.korenet.cloud" target="_blank"><b>GBCC</b><span>Global banking clearing</span></a>
<a class="kore-eo-card" href="https://overdraft.korenet.cloud" target="_blank"><b>Overdraft</b><span>Overdraft facility</span></a>
<div class="kore-eo-sec">Trading &amp; Markets</div>
<a class="kore-eo-card" href="https://exchange.korenet.cloud" target="_blank"><b>Exchange</b><span>FX &amp; asset exchange</span></a>
<a class="kore-eo-card" href="https://dex.korenet.cloud" target="_blank"><b>DEX</b><span>Decentralised exchange</span></a>
<a class="kore-eo-card" href="https://irr.korenet.cloud" target="_blank"><b>IRR</b><span>Interest rate risk</span></a>
<a class="kore-eo-card" href="https://kip.korenet.cloud" target="_blank"><b>KIP</b><span>KoreNet index protocol</span></a>
<div class="kore-eo-sec">Security &amp; Compliance</div>
<a class="kore-eo-card" href="https://sentinel.korenet.cloud" target="_blank"><b>Sentinel</b><span>Security monitoring</span></a>
<a class="kore-eo-card" href="https://compliance-dashboard.korenet.cloud" target="_blank"><b>Compliance</b><span>AML / KYC / Sanctions</span></a>
<a class="kore-eo-card" href="https://governance-dashboard.korenet.cloud" target="_blank"><b>Governance</b><span>DAO governance</span></a>
<a class="kore-eo-card" href="https://lick.korenet.cloud" target="_blank"><b>LICK</b><span>Ledger integrity kernel</span></a>
<div class="kore-eo-sec">Products &amp; Portals</div>
<a class="kore-eo-card" href="https://crm.korenet.cloud" target="_blank"><b>CRM</b><span>Employee &amp; customer CRM</span></a>
<a class="kore-eo-card" href="https://ncd.korenet.cloud" target="_blank"><b>NCD</b><span>Negotiable credit instruments</span></a>
<a class="kore-eo-card" href="https://portal.korenet.cloud" target="_blank"><b>Customer Portal</b><span>Self-service portal</span></a>
<a class="kore-eo-card" href="https://elite.korenet.cloud" target="_blank"><b>Elite Bank</b><span>Premium banking</span></a>
<a class="kore-eo-card" href="https://vault.korenet.cloud" target="_blank"><b>Vault</b><span>Sovereign vault</span></a>
<a class="kore-eo-card" href="https://aile.korenet.cloud" target="_blank"><b>AILE</b><span>African intelligence engine</span></a>
<a class="kore-eo-card" href="https://bank-onboarding.korenet.cloud" target="_blank"><b>Onboarding</b><span>Bank onboarding</span></a>
<a class="kore-eo-card" href="https://one.korenet.cloud" target="_blank"><b>KoreOne</b><span>Platform hub</span></a>
</div>
</div>"""

PAGE_TEMPLATE_END = '</body></html>"""'
PAGE_TEMPLATE_REPLACEMENT = FLOATING_GRID + '</body></html>"""'

patched = []
skipped = []

for svc in sorted(os.listdir(SERVICES_DIR)):
    app_path = os.path.join(SERVICES_DIR, svc, 'app.py')
    if not os.path.exists(app_path):
        continue

    with open(app_path, 'r', encoding='utf-8') as f:
        content = f.read()

    changed = False
    reasons = []

    # 1. Patch _sidebar() - add ecosystem links
    if SIDEBAR_OLD in content and 'kore-fab' not in content:
        content = content.replace(SIDEBAR_OLD, SIDEBAR_NEW, 1)
        changed = True
        reasons.append('sidebar-eco')

    # 2. Patch PAGE_TEMPLATE - add floating grid
    if PAGE_TEMPLATE_END in content and 'kore-fab' not in content:
        content = content.replace(PAGE_TEMPLATE_END, PAGE_TEMPLATE_REPLACEMENT, 1)
        changed = True
        reasons.append('floating-grid')

    if changed:
        with open(app_path, 'w', encoding='utf-8') as f:
            f.write(content)
        patched.append(f'{svc} [{", ".join(reasons)}]')
        print(f'  PATCHED  {svc} [{", ".join(reasons)}]')
    else:
        skipped.append(svc)
        print(f'  skipped  {svc}')

print()
print(f'Patched {len(patched)} services:')
for p in patched:
    print(f'  - {p}')
print(f'Skipped {len(skipped)} services (no match or already patched)')
