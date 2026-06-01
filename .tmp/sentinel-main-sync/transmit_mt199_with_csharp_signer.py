#!/usr/bin/env python3
"""
MT199 Transmission Script with C# LICK Signer Integration
Uses the C# KoreNet.Tools.LickSigner to generate LICK signatures with exact server-side canonicalization
"""

import os
import sys
import json
import requests
import subprocess
import tempfile
from datetime import datetime, timezone
from typing import Dict, Any, Tuple

# Configuration
API_URL = "https://api.korenet.cloud/api/swift/mt199"
CSHARP_SIGNER_PATH = "/home/ubuntu/repos/KoreNet/KoreNet.Tools.LickSigner/bin/Release/net9.0/KoreNet.Tools.LickSigner.dll"

def load_jwt_token() -> str:
    """Load JWT Bearer token from environment"""
    token = os.getenv("KORENET_PROD_TOKEN") or os.getenv("JWT_BEARER")
    if not token:
        raise ValueError("JWT token not found. Set KORENET_PROD_TOKEN or JWT_BEARER environment variable")
    return token

def generate_lick_signature_with_csharp(payload: Dict[str, Any], signer_id: str = "credit-facility-orchestrator") -> Tuple[str, str]:
    """
    Generate LICK signature using C# tool
    Returns: (timestamp, signature)
    """
    # Write payload to temp file
    with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
        json.dump(payload, f, separators=(',', ':'), ensure_ascii=False)
        temp_file = f.name
    
    try:
        # Call C# LICK signer
        result = subprocess.run(
            ["dotnet", CSHARP_SIGNER_PATH, "--file", temp_file, "--signer", signer_id],
            capture_output=True,
            text=True,
            check=True,
            timeout=30
        )
        
        # Parse output
        output_lines = result.stdout.strip().split('\n')
        ts = None
        sig = None
        
        for line in output_lines:
            if line.startswith('ts='):
                ts = line.split('=', 1)[1]
            elif line.startswith('sig='):
                sig = line.split('=', 1)[1]
        
        if not ts or not sig:
            raise ValueError(f"Failed to parse C# signer output: {result.stdout}")
        
        return ts, sig
        
    finally:
        # Clean up temp file
        try:
            os.unlink(temp_file)
        except:
            pass

def transmit_mt199():
    """Transmit MT199 with C# LICK signer"""
    print("=" * 80)
    print("MT199 TRANSMISSION WITH C# LICK SIGNER")
    print("=" * 80)
    
    # Load JWT token
    try:
        jwt_token = load_jwt_token()
        print(f"✅ JWT token loaded ({len(jwt_token)} chars)")
    except Exception as e:
        print(f"❌ Failed to load JWT token: {e}")
        return False
    
    # Build MT199 payload
    payload = {
        "MessageId": f"MT199-{datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S')}",
        "SenderBic": "CITIUS33XXX",
        "ReceiverBic": "IVESZAJJXXX",
        "Narrative": [
            "PROOF OF FUNDS NOTIFICATION",
            "FROM: KORE COLLECTIVE PTY LTD",
            "CITIBANK NA BRONX BRANCH",
            "CREDIT FACILITY: USD 1,000,000,000,000.00",
            "",
            "TO: HOMESTEADHARBOR INVESTMENT (PTY) LTD",
            "ACCOUNT: 10013767685",
            "INVESTEC BANK LIMITED",
            "SWIFT: IVESZAJJXXX",
            "",
            "AVAILABLE FUNDS: USD 20,000,000,000.00",
            "PURPOSE: PROOF OF FUNDS FOR OPERATIONS",
            "",
            "BANK OFFICER: MANUELA ORTIZ BURGOS",
            "CITIBANK BRONX: +1-718-328-2672",
            "EMAIL: MANUELA.ORTIZBURGOS@CITI.COM",
            "",
            "BENEFICIARY OFFICER: SABELO MLOTSHWA",
            "INVESTEC: +27 82 863 7249",
            "EMAIL: SABELO.MLOTSHWA@INVESTEC.COM",
            "",
            "ACKNOWLEDGEMENT REQUESTED"
        ],
        "AuthorizedOfficers": [
            "Manuela Ortiz Burgos - Citibank Bronx",
            "Sabelo Mlotshwa - Investec Bank"
        ]
    }
    
    print(f"\n📄 MT199 Message ID: {payload['MessageId']}")
    print(f"   Sender: {payload['SenderBic']}")
    print(f"   Receiver: {payload['ReceiverBic']}")
    
    # Generate LICK signature using C# tool
    print("\n🔐 Generating LICK signature with C# tool...")
    try:
        timestamp, signature = generate_lick_signature_with_csharp(payload, "credit-facility-orchestrator")
        print(f"✅ LICK signature generated")
        print(f"   Timestamp: {timestamp}")
        print(f"   Signature: {signature[:64]}...")
    except Exception as e:
        print(f"❌ Failed to generate LICK signature: {e}")
        return False
    
    # Prepare request headers
    headers = {
        "Authorization": f"Bearer {jwt_token}",
        "Content-Type": "application/json",
        "x-lick-ts": timestamp,
        "x-lick-sig": signature,
        "x-sentinel-trace": f"MT199-TRACE-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}",
        "x-krpt-route": "citibank-investec-mt199",
        "idempotency-key": f"MT199-IDEM-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}"
    }
    
    # Transmit MT199
    print(f"\n📡 Transmitting MT199 to {API_URL}...")
    try:
        response = requests.post(
            API_URL,
            json=payload,
            headers=headers,
            timeout=30
        )
        
        print(f"\n📊 Response Status: {response.status_code}")
        
        if response.status_code == 200:
            print("✅ MT199 TRANSMISSION SUCCESSFUL!")
            try:
                response_data = response.json()
                print(f"\n📄 Response Data:")
                print(json.dumps(response_data, indent=2))
            except:
                print(f"\n📄 Response Text: {response.text}")
            return True
        else:
            print(f"❌ MT199 TRANSMISSION FAILED")
            print(f"   Status: {response.status_code}")
            print(f"   Response: {response.text}")
            return False
            
    except Exception as e:
        print(f"❌ Transmission error: {e}")
        return False

def main():
    success = transmit_mt199()
    return 0 if success else 1

if __name__ == "__main__":
    sys.exit(main())
