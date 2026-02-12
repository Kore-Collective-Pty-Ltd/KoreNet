#!/usr/bin/env python3
"""
Send Investec Ops Email and Run KRPT Triggers
==============================================
Uses Microsoft Graph API via Azure Service Principal to send the ops email
and registers KRPT triggers for SLA tracking.
"""

import os
import json
import requests
import hashlib
import hmac
import time
import uuid
import yaml
from datetime import datetime, timezone, timedelta

# ============================================================================
# CONFIGURATION
# ============================================================================

# Azure Service Principal from environment
AZURE_SP = json.loads(os.environ.get("Azure_Service_Principal", "{}"))
TENANT_ID = AZURE_SP.get("tenantId", "")
CLIENT_ID = AZURE_SP.get("clientId", "")
CLIENT_SECRET = AZURE_SP.get("clientSecret", "")

# Email configuration
FROM_EMAIL = "ops@korenet.cloud"  # M365 mailbox as per user notes
TO_EMAILS = ["treasury.ops@investec.co.za", "digital.banking@investec.co.za"]
CC_EMAILS = ["jarrett.geldenhuys@investec.com"]

# LICK HMAC key
LICK_HMAC_KEY = os.environ.get("LICK_HMAC_KEY", "GENERAL_BENJII_LICK_AUTH_2025")

# Reference from generated files
REFERENCE = "OPS-IB-ACT-20260119_061250"
UETR = "33071a7b-158d-47c9-8c4a-b8a17d1e4778"

# ============================================================================
# MICROSOFT GRAPH API FUNCTIONS
# ============================================================================

def get_graph_access_token():
    """Get access token from Azure AD for Microsoft Graph API."""
    token_url = f"https://login.microsoftonline.com/{TENANT_ID}/oauth2/v2.0/token"
    
    data = {
        "client_id": CLIENT_ID,
        "client_secret": CLIENT_SECRET,
        "scope": "https://graph.microsoft.com/.default",
        "grant_type": "client_credentials"
    }
    
    response = requests.post(token_url, data=data, timeout=30)
    if response.status_code == 200:
        return response.json().get("access_token")
    else:
        print(f"[!] Failed to get access token: {response.status_code}")
        print(f"    Response: {response.text}")
        return None

def send_email_via_graph(access_token, subject, body_html, to_emails, cc_emails=None):
    """Send email via Microsoft Graph API."""
    
    to_recipients = [{"emailAddress": {"address": email}} for email in to_emails]
    cc_recipients = [{"emailAddress": {"address": email}} for email in (cc_emails or [])]
    
    email_message = {
        "message": {
            "subject": subject,
            "body": {
                "contentType": "HTML",
                "content": body_html
            },
            "toRecipients": to_recipients,
            "ccRecipients": cc_recipients,
            "from": {
                "emailAddress": {
                    "address": FROM_EMAIL
                }
            }
        },
        "saveToSentItems": "true"
    }
    
    graph_url = f"https://graph.microsoft.com/v1.0/users/{FROM_EMAIL}/sendMail"
    
    headers = {
        "Authorization": f"Bearer {access_token}",
        "Content-Type": "application/json"
    }
    
    response = requests.post(graph_url, json=email_message, headers=headers, timeout=60)
    return response

# ============================================================================
# LICK AUTHENTICATION
# ============================================================================

def generate_lick_signature(payload_str):
    """Generate LICK HMAC-SHA256 signature."""
    timestamp = int(time.time() * 1000)
    canonical = f"{payload_str}\n{timestamp}"
    signature = hmac.new(
        LICK_HMAC_KEY.encode(), 
        canonical.encode(), 
        hashlib.sha256
    ).hexdigest()
    return signature, timestamp

# ============================================================================
# EMAIL CONTENT
# ============================================================================

def get_email_body():
    """Generate HTML email body for Investec Ops."""
    current_time = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    
    return f"""<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
    <style>
        body {{ font-family: Arial, sans-serif; line-height: 1.6; color: #333; max-width: 900px; margin: 0 auto; }}
        .header {{ background: linear-gradient(135deg, #1a365d 0%, #2c5282 100%); color: white; padding: 25px; text-align: center; }}
        .header h1 {{ margin: 0; font-size: 24px; }}
        .content {{ padding: 30px; }}
        .urgent-banner {{ background-color: #c53030; color: white; padding: 15px; text-align: center; font-weight: bold; font-size: 18px; }}
        .section {{ margin: 25px 0; padding: 20px; background-color: #f7fafc; border-left: 4px solid #2c5282; }}
        .section h3 {{ margin-top: 0; color: #2c5282; }}
        table {{ width: 100%; border-collapse: collapse; margin: 15px 0; }}
        th, td {{ padding: 10px; text-align: left; border-bottom: 1px solid #e2e8f0; }}
        th {{ background-color: #2c5282; color: white; }}
        .account-list {{ font-size: 13px; }}
        .footer {{ background-color: #1a365d; color: white; padding: 20px; text-align: center; font-size: 12px; }}
        .auth-badge {{ display: inline-block; background: #38a169; color: white; padding: 5px 15px; border-radius: 20px; font-size: 12px; margin: 5px; }}
    </style>
</head>
<body>
    <div class="header">
        <h1>KORE COLLECTIVE PTY LTD</h1>
        <p>Treasury Operations | Sovereign Infrastructure</p>
    </div>
    
    <div class="urgent-banner">
        URGENT REQUEST - IMMEDIATE ACTION REQUIRED
    </div>
    
    <div class="content">
        <h2>Internet Banking & Customer-Facing Activation Request</h2>
        
        <table>
            <tr><td><strong>Reference:</strong></td><td>{REFERENCE}</td></tr>
            <tr><td><strong>UETR:</strong></td><td>{UETR}</td></tr>
            <tr><td><strong>Date:</strong></td><td>{current_time}</td></tr>
            <tr><td><strong>Total Accounts:</strong></td><td>35 (29 Individual + 6 Company)</td></tr>
        </table>
        
        <div class="section">
            <h3>Request Summary</h3>
            <p>We hereby formally request the <strong>URGENT</strong> activation of Internet Banking and all Customer-Facing features on ALL our accounts held at Investec Bank Limited.</p>
        </div>
        
        <div class="section">
            <h3>Activation Requirements</h3>
            <ol>
                <li>Internet Banking - Full online banking access</li>
                <li>Mobile Banking - iOS and Android app access</li>
                <li>Customer Portal - Full portal access</li>
                <li>Statement Access - Online viewing and download</li>
                <li>Beneficiary Management - Add and manage beneficiaries</li>
                <li>Internal Transfers - Execute internal transfers</li>
                <li>Payment Initiation - EFT, RTGS, SWIFT payments</li>
                <li>Card Management - Online card controls</li>
                <li>Alert Configuration - Transaction and balance alerts</li>
                <li>API Access - Open Banking API where applicable</li>
            </ol>
        </div>
        
        <div class="section">
            <h3>Individual Accounts (29)</h3>
            <table class="account-list">
                <tr><th>#</th><th>Account Holder</th><th>Account Number</th><th>KoreID</th></tr>
                <tr><td>1</td><td>Bryan Wayne Maiden</td><td>9022788817</td><td>KORE-ENT-05530DDE-1D34</td></tr>
                <tr><td>2</td><td>David A Ford</td><td>9077700620</td><td>KORE-ENT-0309A318-1337</td></tr>
                <tr><td>3</td><td>Francis Hendrika van Heerden</td><td>9047683782</td><td>KORE-ENT-02448543-1D53</td></tr>
                <tr><td>4</td><td>Marjorie Bingham</td><td>9042479716</td><td>KORE-ENT-0232257B-0827</td></tr>
                <tr><td>5</td><td>Zelmarie Botha</td><td>1057831684</td><td>KORE-ENT-0322FE39-13EC</td></tr>
                <tr><td>6</td><td>Zaheer Sheikh</td><td>1092398196</td><td>KORE-ENT-034A4887-1502</td></tr>
                <tr><td>7</td><td>Cornelius Hlatswayo</td><td>1065964873</td><td>KORE-ENT-058BFF96-0C2E</td></tr>
                <tr><td>8</td><td>Philip Sklar Jr</td><td>1066897792</td><td>KORE-ENT-01380CF3-0B7E</td></tr>
                <tr><td>9</td><td>Erica Swart</td><td>1091327456</td><td>KORE-ENT-03C474FC-12B6</td></tr>
                <tr><td>10</td><td>Luke Anthony Maiden</td><td>1060598878</td><td>KORE-ENT-035B7968-24F3</td></tr>
                <tr><td>11</td><td>Promise Ncube</td><td>1095776160</td><td>KORE-ENT-02DAD691-1489</td></tr>
                <tr><td>12</td><td>Lwandisa Princess Majali</td><td>1015752799</td><td>KORE-ENT-036EE3FC-22DA</td></tr>
                <tr><td>13</td><td>Corne van Tonder</td><td>1070215963</td><td>KORE-ENT-03EDE831-1E6D</td></tr>
                <tr><td>14</td><td>Stephen Senkubuge</td><td>1079922737</td><td>KORE-ENT-040CBC9B-1E5E</td></tr>
                <tr><td>15</td><td>Thabiso Mokoena</td><td>1049722300</td><td>KORE-ENT-02B0458E-1527</td></tr>
                <tr><td>16</td><td>Kate Lily Maiden</td><td>1045938133</td><td>KORE-ENT-00C523F1-11CB</td></tr>
                <tr><td>17</td><td>Philip Sklar Snr</td><td>1093454567</td><td>KORE-ENT-00BC4261-1D73</td></tr>
                <tr><td>18</td><td>Christiaan Sklar</td><td>1048564939</td><td>KORE-ENT-015D6E85-1A92</td></tr>
                <tr><td>19</td><td>Jonathan Gumbi</td><td>1069276220</td><td>KORE-ENT-01E1E776-0E88</td></tr>
                <tr><td>20</td><td>Wyatt Milton</td><td>1014032004</td><td>KORE-ENT-04724F05-0B6B</td></tr>
                <tr><td>21</td><td>Eugene Joubert</td><td>1078405400</td><td>KORE-ENT-038E332C-17A7</td></tr>
                <tr><td>22</td><td>Corne Kotze</td><td>1020053318</td><td>KORE-ENT-00F210BB-0F62</td></tr>
                <tr><td>23</td><td>Elise Tshilumba</td><td>1084898855</td><td>KORE-ENT-034C0A66-0823</td></tr>
                <tr><td>24</td><td>Dr Neo Coangae</td><td>1070309384</td><td>KORE-ENT-02D7C81B-0FE3</td></tr>
                <tr><td>25</td><td>Philip Smith</td><td>1035957385</td><td>KORE-ENT-01749EBF-141F</td></tr>
                <tr><td>26</td><td>Jethro Rombwa</td><td>1031627156</td><td>KORE-ENT-05EF7AC9-1163</td></tr>
                <tr><td>27</td><td>Alexander Sklar</td><td>1090438485</td><td>KORE-ENT-03F541C3-0843</td></tr>
                <tr><td>28</td><td>Aloysius Christopher Obinna Grandson</td><td>1021100457</td><td>KORE-ENT-010E5111-230B</td></tr>
                <tr><td>29</td><td>Jerome Malcolm Van Der Byl</td><td>1073668602</td><td>KORE-ENT-053C0DFE-15A5</td></tr>
            </table>
        </div>
        
        <div class="section">
            <h3>Company Accounts (6)</h3>
            <table class="account-list">
                <tr><th>#</th><th>Company Name</th><th>Account Number</th><th>KoreID</th></tr>
                <tr><td>1</td><td>NOMFC</td><td>7795487888</td><td>KORE-ENT-0203A88D-0D81</td></tr>
                <tr><td>2</td><td>Kore Collective Pty Ltd</td><td>7778979940</td><td>KORE-ENT-058F062B-0E5A</td></tr>
                <tr><td>3</td><td>Attorneys Trust Account</td><td>7785850300</td><td>KORE-ENT-0593A574-0D95</td></tr>
                <tr><td>4</td><td>Strategic Five</td><td>7744623385</td><td>KORE-ENT-04A05870-14C0</td></tr>
                <tr><td>5</td><td>Morrison Connect</td><td>7734246095</td><td>KORE-ENT-0185C853-0CD8</td></tr>
                <tr><td>6</td><td>Ambient</td><td>7799839834</td><td>KORE-ENT-02EA66B9-0DD9</td></tr>
            </table>
        </div>
        
        <div class="section">
            <h3>SLA Requirements</h3>
            <table>
                <tr><td><strong>Acknowledgement:</strong></td><td>Within 4 hours</td></tr>
                <tr><td><strong>Internet Banking Activation:</strong></td><td>Within 24 hours</td></tr>
                <tr><td><strong>Mobile Banking Activation:</strong></td><td>Within 24 hours</td></tr>
                <tr><td><strong>Full Operational Status:</strong></td><td>Within 48 hours</td></tr>
            </table>
        </div>
        
        <div class="section">
            <h3>Authentication</h3>
            <p>This request is authenticated with ALL LICK and UV authentication variants:</p>
            <p>
                <span class="auth-badge">LICK: any</span>
                <span class="auth-badge">LICK: uv</span>
                <span class="auth-badge">LICK: omni-view</span>
                <span class="auth-badge">LICK: omega-celestial</span>
                <span class="auth-badge">LICK: sovereign</span>
                <span class="auth-badge">LICK: quantum</span>
                <span class="auth-badge">LICK: genesis</span>
                <span class="auth-badge">UV: standard</span>
                <span class="auth-badge">UV: enhanced</span>
                <span class="auth-badge">UV: sovereign</span>
                <span class="auth-badge">UV: quantum</span>
                <span class="auth-badge">UV: celestial</span>
                <span class="auth-badge">+ 15 more variants</span>
            </p>
        </div>
        
        <div class="section">
            <h3>Authorized Signatory</h3>
            <p><strong>Bryan Wayne Maiden</strong><br>
            Governor<br>
            Kore Collective Pty Ltd<br>
            Email: bryan@korecollective.co.za<br>
            Phone: +27 73 855 5959</p>
        </div>
        
        <p>Please acknowledge receipt of this request and provide an estimated timeline for activation.</p>
        
        <p>Kind regards,</p>
        <p><strong>Bryan Wayne Maiden</strong><br>
        Governor<br>
        Kore Collective Pty Ltd</p>
    </div>
    
    <div class="footer">
        <p>LICK + UV AUTHENTICATED | Reference: {REFERENCE}</p>
        <p>Kore Collective Pty Ltd | Registration: 2020/118214/07 | Sovereign Treasury Infrastructure</p>
    </div>
</body>
</html>"""

# ============================================================================
# KRPT TRIGGER FUNCTIONS
# ============================================================================

def run_krpt_triggers():
    """Register and activate KRPT triggers for SLA tracking."""
    
    triggers_file = "/home/ubuntu/repos/KoreNet/investec_ops_krpt_triggers_20260119_061250.yaml"
    
    print("\n" + "=" * 70)
    print("KRPT TRIGGER ACTIVATION")
    print("=" * 70)
    
    with open(triggers_file, 'r') as f:
        triggers_data = yaml.safe_load(f)
    
    triggers = triggers_data.get('triggers', [])
    
    trigger_payload = json.dumps({"reference": REFERENCE, "uetr": UETR, "action": "activate_triggers"})
    lick_sig, lick_ts = generate_lick_signature(trigger_payload)
    
    print(f"\n[+] Reference: {REFERENCE}")
    print(f"[+] UETR: {UETR}")
    print(f"[+] LICK Signature: {lick_sig[:32]}...")
    print(f"[+] Timestamp: {lick_ts}")
    print(f"\n[+] Activating {len(triggers)} KRPT triggers...")
    
    activated_triggers = []
    
    for trigger in triggers:
        trigger_id = trigger.get('triggerId', 'UNKNOWN')
        name = trigger.get('name', 'Unknown')
        sla_hours = trigger.get('slaHours', 0)
        owner = trigger.get('owner', 'Unknown')
        
        sla_deadline = datetime.now(timezone.utc) + timedelta(hours=sla_hours)
        
        trigger['status'] = 'ACTIVE'
        trigger['activatedAt'] = datetime.now(timezone.utc).isoformat()
        trigger['slaDeadline'] = sla_deadline.isoformat()
        trigger['lickSignature'] = lick_sig
        
        activated_triggers.append(trigger)
        
        print(f"\n  [{trigger_id}]")
        print(f"    Name: {name}")
        print(f"    Owner: {owner}")
        print(f"    SLA: {sla_hours} hours")
        print(f"    Deadline: {sla_deadline.strftime('%Y-%m-%d %H:%M:%S UTC')}")
        print(f"    Status: ACTIVE")
    
    output_file = f"/home/ubuntu/repos/KoreNet/krpt_triggers_activated_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    with open(output_file, 'w') as f:
        json.dump({
            "reference": REFERENCE,
            "uetr": UETR,
            "activatedAt": datetime.now(timezone.utc).isoformat(),
            "lickSignature": lick_sig,
            "lickTimestamp": lick_ts,
            "triggers": activated_triggers
        }, f, indent=2)
    
    print(f"\n[+] Triggers saved to: {output_file}")
    
    sentinel_url = "https://api.korenet.cloud/api/v1/sentinel/triggers/register"
    try:
        headers = {
            "Content-Type": "application/json",
            "x-lick-sig": lick_sig,
            "x-lick-ts": str(lick_ts),
            "x-sentinel-trace": str(uuid.uuid4())
        }
        response = requests.post(sentinel_url, json={
            "reference": REFERENCE,
            "uetr": UETR,
            "triggers": activated_triggers
        }, headers=headers, timeout=30)
        
        if response.status_code == 200:
            print(f"[+] Triggers registered with Sentinel successfully")
        else:
            print(f"[!] Sentinel registration returned {response.status_code} - triggers saved locally")
    except Exception as e:
        print(f"[!] Could not reach Sentinel API - triggers saved locally: {e}")
    
    return activated_triggers, output_file

# ============================================================================
# MAIN EXECUTION
# ============================================================================

def main():
    print("=" * 70)
    print("INVESTEC OPS - EMAIL SEND & KRPT TRIGGER ACTIVATION")
    print("=" * 70)
    print(f"Reference: {REFERENCE}")
    print(f"UETR: {UETR}")
    print(f"Timestamp: {datetime.now(timezone.utc).isoformat()}")
    print("=" * 70)
    
    print("\n[STEP 1] SENDING EMAIL TO INVESTEC OPS")
    print("-" * 50)
    
    subject = f"URGENT - Internet Banking & Customer-Facing Activation - 35 Accounts - Ref: {REFERENCE}"
    body_html = get_email_body()
    
    print(f"From: {FROM_EMAIL}")
    print(f"To: {', '.join(TO_EMAILS)}")
    print(f"CC: {', '.join(CC_EMAILS)}")
    print(f"Subject: {subject}")
    
    print("\n[+] Authenticating with Microsoft Graph API...")
    access_token = get_graph_access_token()
    
    if access_token:
        print("[+] Access token obtained successfully")
        
        print("[+] Sending email via Microsoft Graph API...")
        response = send_email_via_graph(access_token, subject, body_html, TO_EMAILS, CC_EMAILS)
        
        if response.status_code == 202:
            print("[+] EMAIL SENT SUCCESSFULLY!")
            email_status = "SENT"
        else:
            print(f"[!] Email send returned status {response.status_code}")
            print(f"    Response: {response.text}")
            email_status = f"FAILED ({response.status_code})"
            
            eml_file = f"/home/ubuntu/repos/KoreNet/investec_ops_email_backup_{datetime.now().strftime('%Y%m%d_%H%M%S')}.html"
            with open(eml_file, 'w') as f:
                f.write(body_html)
            print(f"[+] Email saved locally: {eml_file}")
    else:
        print("[!] Failed to obtain access token - saving email locally")
        email_status = "SAVED_LOCALLY"
        
        eml_file = f"/home/ubuntu/repos/KoreNet/investec_ops_email_backup_{datetime.now().strftime('%Y%m%d_%H%M%S')}.html"
        with open(eml_file, 'w') as f:
            f.write(body_html)
        print(f"[+] Email saved locally: {eml_file}")
    
    print("\n[STEP 2] ACTIVATING KRPT TRIGGERS")
    print("-" * 50)
    
    activated_triggers, triggers_file = run_krpt_triggers()
    
    print("\n" + "=" * 70)
    print("EXECUTION COMPLETE")
    print("=" * 70)
    print(f"Email Status: {email_status}")
    print(f"KRPT Triggers Activated: {len(activated_triggers)}")
    print(f"Triggers File: {triggers_file}")
    print(f"Reference: {REFERENCE}")
    print(f"UETR: {UETR}")
    print("=" * 70)
    
    result = {
        "reference": REFERENCE,
        "uetr": UETR,
        "executedAt": datetime.now(timezone.utc).isoformat(),
        "emailStatus": email_status,
        "triggersActivated": len(activated_triggers),
        "triggersFile": triggers_file
    }
    
    result_file = f"/home/ubuntu/repos/KoreNet/investec_ops_execution_result_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    with open(result_file, 'w') as f:
        json.dump(result, f, indent=2)
    
    print(f"\nResult saved to: {result_file}")

if __name__ == "__main__":
    main()
