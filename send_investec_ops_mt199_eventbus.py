#!/usr/bin/env python3
"""
Send Investec Ops Request via MT199 and Event Bus
==================================================
Sends the internet banking activation request via:
1. MT199 SWIFT free-format message to Investec
2. Event bus (RabbitMQ -> Redis -> gRPC failover chain)
"""

import os
import json
import uuid
import hashlib
import hmac
import time
import requests
from datetime import datetime, timezone, timedelta
from requests.exceptions import RequestException

# ============================================================================
# CONFIGURATION
# ============================================================================

REFERENCE = "OPS-IB-ACT-20260119_061250"
UETR = "33071a7b-158d-47c9-8c4a-b8a17d1e4778"

# API Configuration
API_BASE = os.getenv("KORENET_API_BASE", "https://api.korenet.cloud")
TOKEN = os.getenv("KORENET_PROD_TOKEN") or os.getenv("JWT_BEARER", "")

# LICK HMAC key
LICK_HMAC_KEY = os.getenv("LICK_HMAC_KEY", "GENERAL_BENJII_LICK_AUTH_2025")

# Investec SWIFT BIC
INVESTEC_SWIFT = "ABORJJJX"  # Investec Bank Limited South Africa

# RabbitMQ Configuration (from .env)
RABBITMQ_HOST = os.getenv("RABBITMQ_HOST", "localhost")
RABBITMQ_PORT = int(os.getenv("RABBITMQ_PORT", "5672"))
RABBITMQ_USER = os.getenv("RABBITMQ_USERNAME", "guest")
RABBITMQ_PASS = os.getenv("RABBITMQ_PASSWORD", "guest")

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
# API HELPERS
# ============================================================================

def get_headers():
    """Get API headers with authentication."""
    lick_sig, lick_ts = generate_lick_signature(REFERENCE)
    headers = {
        "Content-Type": "application/json",
        "x-lick-sig": lick_sig,
        "x-lick-ts": str(lick_ts),
        "x-korenet-ref": REFERENCE,
        "x-uetr": UETR,
    }
    if TOKEN:
        headers["Authorization"] = f"Bearer {TOKEN}"
    return headers

def try_post(path, payload, verify_tls=True):
    """Try to POST to an API endpoint."""
    try:
        r = requests.post(
            f"{API_BASE}{path}",
            headers=get_headers(),
            json=payload,
            timeout=60,
            verify=verify_tls,
        )
        if r.status_code == 404:
            return None, 404, "not_found"
        return r.json() if "application/json" in r.headers.get("content-type", "").lower() else {"text": r.text}, r.status_code, "ok" if r.status_code < 400 else "error"
    except RequestException as e:
        return {"error": str(e)}, 0, "error"

# ============================================================================
# MT199 MESSAGE BUILDER
# ============================================================================

def build_mt199_ops_request():
    """Build MT199 free-format message for Investec Ops request."""
    
    transaction_ref = f"INVESTEC-OPS-{datetime.now().strftime('%Y%m%d%H%M%S')}"
    date_ymd = datetime.now().strftime("%y%m%d")
    
    # MT199 is a free-format message - Field 79 contains the narrative
    narrative = f"""URGENT REQUEST - INTERNET BANKING ACTIVATION

Reference: {REFERENCE}
UETR: {UETR}
Date: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')}

REQUEST SUMMARY:
We hereby formally request the URGENT activation of Internet 
Banking and all Customer-Facing features on ALL accounts held 
at Investec Bank Limited for Kore Collective Pty Ltd.

TOTAL ACCOUNTS: 35 (29 Individual + 6 Company)

ACTIVATION REQUIREMENTS:
1. Internet Banking - Full online banking access
2. Mobile Banking - iOS and Android app access
3. Customer Portal - Full portal access
4. Statement Access - Online viewing and download
5. Beneficiary Management - Add and manage beneficiaries
6. Internal Transfers - Execute internal transfers
7. Payment Initiation - EFT, RTGS, SWIFT payments
8. Card Management - Online card controls
9. Alert Configuration - Transaction and balance alerts
10. API Access - Open Banking API where applicable

INDIVIDUAL ACCOUNTS (29):
1. Bryan Wayne Maiden - 9022788817 - KORE-ENT-05530DDE-1D34
2. David A Ford - 9077700620 - KORE-ENT-0309A318-1337
3. Francis Hendrika van Heerden - 9047683782 - KORE-ENT-02448543-1D53
4. Marjorie Bingham - 9042479716 - KORE-ENT-0232257B-0827
5. Zelmarie Botha - 1057831684 - KORE-ENT-0322FE39-13EC
6. Zaheer Sheikh - 1092398196 - KORE-ENT-034A4887-1502
7. Cornelius Hlatswayo - 1065964873 - KORE-ENT-058BFF96-0C2E
8. Philip Sklar Jr - 1066897792 - KORE-ENT-01380CF3-0B7E
9. Erica Swart - 1091327456 - KORE-ENT-03C474FC-12B6
10. Luke Anthony Maiden - 1060598878 - KORE-ENT-035B7968-24F3
11. Promise Ncube - 1095776160 - KORE-ENT-02DAD691-1489
12. Lwandisa Princess Majali - 1015752799 - KORE-ENT-036EE3FC-22DA
13. Corne van Tonder - 1070215963 - KORE-ENT-03EDE831-1E6D
14. Stephen Senkubuge - 1079922737 - KORE-ENT-040CBC9B-1E5E
15. Thabiso Mokoena - 1049722300 - KORE-ENT-02B0458E-1527
16. Kate Lily Maiden - 1045938133 - KORE-ENT-00C523F1-11CB
17. Philip Sklar Snr - 1093454567 - KORE-ENT-00BC4261-1D73
18. Christiaan Sklar - 1048564939 - KORE-ENT-015D6E85-1A92
19. Jonathan Gumbi - 1069276220 - KORE-ENT-01E1E776-0E88
20. Wyatt Milton - 1014032004 - KORE-ENT-04724F05-0B6B
21. Eugene Joubert - 1078405400 - KORE-ENT-038E332C-17A7
22. Corne Kotze - 1020053318 - KORE-ENT-00F210BB-0F62
23. Elise Tshilumba - 1084898855 - KORE-ENT-034C0A66-0823
24. Dr Neo Coangae - 1070309384 - KORE-ENT-02D7C81B-0FE3
25. Philip Smith - 1035957385 - KORE-ENT-01749EBF-141F
26. Jethro Rombwa - 1031627156 - KORE-ENT-05EF7AC9-1163
27. Alexander Sklar - 1090438485 - KORE-ENT-03F541C3-0843
28. Aloysius Christopher Obinna Grandson - 1021100457 - KORE-ENT-010E5111-230B
29. Jerome Malcolm Van Der Byl - 1073668602 - KORE-ENT-053C0DFE-15A5

COMPANY ACCOUNTS (6):
1. NOMFC - 7795487888 - KORE-ENT-0203A88D-0D81
2. Kore Collective Pty Ltd - 7778979940 - KORE-ENT-058F062B-0E5A
3. Attorneys Trust Account - 7785850300 - KORE-ENT-0593A574-0D95
4. Strategic Five - 7744623385 - KORE-ENT-04A05870-14C0
5. Morrison Connect - 7734246095 - KORE-ENT-0185C853-0CD8
6. Ambient - 7799839834 - KORE-ENT-02EA66B9-0DD9

SLA REQUIREMENTS:
- Acknowledgement: Within 4 hours
- Internet Banking Activation: Within 24 hours
- Mobile Banking Activation: Within 24 hours
- Full Operational Status: Within 48 hours

AUTHORIZED SIGNATORY:
Bryan Wayne Maiden
Governor
Kore Collective Pty Ltd
Registration: 2020/118214/07

LICK + UV AUTHENTICATED
/ACK/REQUEST ACKNOWLEDGMENT"""

    msg = {
        "messageType": "MT199",
        "messageHeader": {
            "applicationHeader": {
                "messageType": "199",
                "destinationAddress": INVESTEC_SWIFT,
                "priority": "U",
                "deliveryMonitoring": "3",
                "obsolescencePeriod": "020",
            },
            "userHeader": {
                "serviceIdentifier": "01",
                "bankingPriority": "U",
                "messageUserReference": f"MUR{datetime.now().strftime('%y%m%d%H%M%S')}",
                "validationFlag": "STP",
            },
        },
        "messageText": {
            "field20": transaction_ref,
            "field21": REFERENCE,
            "field79": narrative,
            "field72": "/ACK/REQUEST ACKNOWLEDGMENT",
        },
        "messageTrailer": {
            "checksumTrailer": {"checksum": "000000"},
            "systemTrailer": {
                "delayedMessage": "N",
                "messageReference": f"{datetime.now().strftime('%y%m%d%H%M')}{uuid.uuid4().hex[:6].upper()}",
                "timestamp": datetime.now(timezone.utc).strftime("%y%m%d%H%M"),
            },
        },
        "opsRequest": {
            "requestType": "INTERNET_BANKING_ACTIVATION",
            "priority": "URGENT",
            "totalAccounts": 35,
            "individualAccounts": 29,
            "companyAccounts": 6,
            "slaAcknowledgement": "4_HOURS",
            "slaActivation": "24_HOURS",
            "slaFullOperational": "48_HOURS",
        },
        "meta": {
            "uetr": UETR,
            "reference": REFERENCE,
            "transaction_ref": transaction_ref,
            "bank": "Investec Bank Limited",
            "swift": INVESTEC_SWIFT,
            "country": "ZA",
            "requestor": "Kore Collective Pty Ltd",
            "authorizedSignatory": "Bryan Wayne Maiden",
        },
    }
    return msg

# ============================================================================
# EVENT BUS MESSAGE BUILDER
# ============================================================================

def build_event_bus_message():
    """Build event bus message for ops request."""
    
    lick_sig, lick_ts = generate_lick_signature(REFERENCE)
    
    return {
        "eventType": "OPS_REQUEST_CREATED",
        "eventId": str(uuid.uuid4()),
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "source": "korenet.ops.investec",
        "correlationId": UETR,
        "payload": {
            "reference": REFERENCE,
            "uetr": UETR,
            "requestType": "INTERNET_BANKING_ACTIVATION",
            "bank": "Investec Bank Limited",
            "bankSwift": INVESTEC_SWIFT,
            "priority": "URGENT",
            "totalAccounts": 35,
            "individualAccounts": 29,
            "companyAccounts": 6,
            "requestor": {
                "name": "Kore Collective Pty Ltd",
                "registration": "2020/118214/07",
                "authorizedSignatory": "Bryan Wayne Maiden",
                "role": "Governor",
            },
            "sla": {
                "acknowledgement": {"hours": 4, "deadline": (datetime.now(timezone.utc) + timedelta(hours=4)).isoformat()},
                "activation": {"hours": 24, "deadline": (datetime.now(timezone.utc) + timedelta(hours=24)).isoformat()},
                "fullOperational": {"hours": 48, "deadline": (datetime.now(timezone.utc) + timedelta(hours=48)).isoformat()},
            },
            "activationRequirements": [
                "Internet Banking",
                "Mobile Banking",
                "Customer Portal",
                "Statement Access",
                "Beneficiary Management",
                "Internal Transfers",
                "Payment Initiation",
                "Card Management",
                "Alert Configuration",
                "API Access",
            ],
        },
        "authentication": {
            "lickSignature": lick_sig,
            "lickTimestamp": lick_ts,
            "lickVariants": ["any", "uv", "omni-view", "omega-celestial", "sovereign", "quantum", "genesis"],
            "uvVariants": ["standard", "enhanced", "sovereign", "quantum", "celestial"],
        },
        "routing": {
            "exchange": "korenet.ops",
            "routingKey": "ops.request.investec.internet_banking",
            "queue": "korenet.ops.investec.requests",
        },
    }

# ============================================================================
# SEND FUNCTIONS
# ============================================================================

def send_mt199():
    """Send MT199 message via KoreNet API."""
    print("\n" + "=" * 70)
    print("MT199 SWIFT MESSAGE TRANSMISSION")
    print("=" * 70)
    
    mt199_msg = build_mt199_ops_request()
    payload = {"mt199Message": mt199_msg, "meta": mt199_msg.get("meta", {})}
    
    print(f"\n[+] Reference: {REFERENCE}")
    print(f"[+] UETR: {UETR}")
    print(f"[+] Destination: {INVESTEC_SWIFT}")
    print(f"[+] Transaction Ref: {mt199_msg['messageText']['field20']}")
    
    responses = []
    
    # Try primary endpoint
    print("\n[+] Sending to /api/swift/mt199-nudge...")
    data, code, status = try_post("/api/swift/mt199-nudge", payload, verify_tls=False)
    responses.append({"endpoint": "/api/swift/mt199-nudge", "code": code, "status": status, "data": data})
    
    if status != "ok":
        # Try fallback endpoint
        print(f"[!] Primary endpoint returned {code} - trying fallback...")
        data2, code2, status2 = try_post("/api/KoreVaultMaster/swift/mt199", payload, verify_tls=False)
        responses.append({"endpoint": "/api/KoreVaultMaster/swift/mt199", "code": code2, "status": status2, "data": data2})
        
        if status2 != "ok":
            # Try third endpoint
            print(f"[!] Fallback returned {code2} - trying /api/v1/swift/mt199...")
            data3, code3, status3 = try_post("/api/v1/swift/mt199", payload, verify_tls=False)
            responses.append({"endpoint": "/api/v1/swift/mt199", "code": code3, "status": status3, "data": data3})
    
    mode = "online" if any(r["status"] == "ok" for r in responses) else "offline"
    
    if mode == "offline":
        print("[!] All API endpoints unavailable - saving MT199 locally")
    else:
        print("[+] MT199 transmitted successfully")
    
    return {"mode": mode, "message": mt199_msg, "responses": responses}

def send_event_bus():
    """Send event to event bus (RabbitMQ -> Redis -> gRPC failover)."""
    print("\n" + "=" * 70)
    print("EVENT BUS TRANSMISSION")
    print("=" * 70)
    
    event_msg = build_event_bus_message()
    
    print(f"\n[+] Event Type: {event_msg['eventType']}")
    print(f"[+] Event ID: {event_msg['eventId']}")
    print(f"[+] Correlation ID: {event_msg['correlationId']}")
    
    results = {"rabbitmq": None, "redis": None, "grpc": None}
    
    # Tier 1: Try RabbitMQ
    print("\n[+] Tier 1: Attempting RabbitMQ...")
    try:
        import pika
        credentials = pika.PlainCredentials(RABBITMQ_USER, RABBITMQ_PASS)
        connection = pika.BlockingConnection(
            pika.ConnectionParameters(host=RABBITMQ_HOST, port=RABBITMQ_PORT, credentials=credentials)
        )
        channel = connection.channel()
        channel.exchange_declare(exchange='korenet.ops', exchange_type='topic', durable=True)
        channel.basic_publish(
            exchange='korenet.ops',
            routing_key='ops.request.investec.internet_banking',
            body=json.dumps(event_msg),
            properties=pika.BasicProperties(delivery_mode=2)
        )
        connection.close()
        results["rabbitmq"] = {"status": "ok", "message": "Event published to RabbitMQ"}
        print("[+] RabbitMQ: SUCCESS")
    except Exception as e:
        results["rabbitmq"] = {"status": "error", "error": str(e)}
        print(f"[!] RabbitMQ: FAILED - {e}")
    
    # Tier 2: Try Redis (if RabbitMQ failed)
    if results["rabbitmq"]["status"] != "ok":
        print("\n[+] Tier 2: Attempting Redis...")
        try:
            import redis
            r = redis.Redis(host=os.getenv("REDIS_HOST", "localhost"), port=int(os.getenv("REDIS_PORT", "6379")))
            r.publish("korenet.ops.investec.requests", json.dumps(event_msg))
            r.lpush("korenet:ops:queue", json.dumps(event_msg))
            results["redis"] = {"status": "ok", "message": "Event published to Redis"}
            print("[+] Redis: SUCCESS")
        except Exception as e:
            results["redis"] = {"status": "error", "error": str(e)}
            print(f"[!] Redis: FAILED - {e}")
    
    # Tier 3: Try gRPC API (if both failed)
    if results["rabbitmq"]["status"] != "ok" and (results["redis"] is None or results["redis"]["status"] != "ok"):
        print("\n[+] Tier 3: Attempting gRPC/API fallback...")
        data, code, status = try_post("/api/v1/events/publish", event_msg, verify_tls=False)
        results["grpc"] = {"status": status, "code": code, "data": data}
        if status == "ok":
            print("[+] gRPC/API: SUCCESS")
        else:
            print(f"[!] gRPC/API: FAILED - {code}")
    
    # Determine overall mode
    mode = "online" if any(r and r.get("status") == "ok" for r in results.values()) else "offline"
    
    if mode == "offline":
        print("[!] All event bus tiers unavailable - saving event locally")
    
    return {"mode": mode, "event": event_msg, "results": results}

# ============================================================================
# MAIN EXECUTION
# ============================================================================

def main():
    print("=" * 70)
    print("INVESTEC OPS - MT199 & EVENT BUS TRANSMISSION")
    print("=" * 70)
    print(f"Reference: {REFERENCE}")
    print(f"UETR: {UETR}")
    print(f"Timestamp: {datetime.now(timezone.utc).isoformat()}")
    print("=" * 70)
    
    # Send MT199
    mt199_result = send_mt199()
    
    # Send Event Bus
    eventbus_result = send_event_bus()
    
    # Summary
    print("\n" + "=" * 70)
    print("EXECUTION SUMMARY")
    print("=" * 70)
    print(f"MT199 Status: {mt199_result['mode'].upper()}")
    print(f"Event Bus Status: {eventbus_result['mode'].upper()}")
    print(f"Reference: {REFERENCE}")
    print(f"UETR: {UETR}")
    print("=" * 70)
    
    # Save results
    result = {
        "reference": REFERENCE,
        "uetr": UETR,
        "executedAt": datetime.now(timezone.utc).isoformat(),
        "mt199": mt199_result,
        "eventBus": eventbus_result,
    }
    
    output_file = f"/home/ubuntu/repos/KoreNet/investec_ops_mt199_eventbus_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    with open(output_file, 'w') as f:
        json.dump(result, f, indent=2, default=str)
    
    print(f"\nResults saved to: {output_file}")
    
    # Also save MT199 message as text file
    mt199_txt_file = f"/home/ubuntu/repos/KoreNet/MT199_Investec_Ops_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"
    with open(mt199_txt_file, 'w') as f:
        f.write(f"SWIFT MT199 - FREE FORMAT MESSAGE\n")
        f.write(f"{'=' * 70}\n")
        f.write(f"Message Type: MT199\n")
        f.write(f"Destination: {INVESTEC_SWIFT}\n")
        f.write(f"Reference: {REFERENCE}\n")
        f.write(f"UETR: {UETR}\n")
        f.write(f"Date: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')}\n")
        f.write(f"{'=' * 70}\n\n")
        f.write(f":20:{mt199_result['message']['messageText']['field20']}\n")
        f.write(f":21:{mt199_result['message']['messageText']['field21']}\n")
        f.write(f":79:{mt199_result['message']['messageText']['field79']}\n")
        f.write(f":72:{mt199_result['message']['messageText']['field72']}\n")
    
    print(f"MT199 text saved to: {mt199_txt_file}")

if __name__ == "__main__":
    main()
