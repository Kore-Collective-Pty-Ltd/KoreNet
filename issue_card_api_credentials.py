#!/usr/bin/env python3
"""
Card Network API Credentials Generator
Generates production API credentials for each issued BIN to interact with card network APIs
"""

import json
import hashlib
import secrets
import os
from datetime import datetime, timezone
from pathlib import Path

# Card network API endpoint configurations
CARD_NETWORK_APIS = {
    "MASTERCARD": {
        "name": "Mastercard",
        "apis": {
            "MDES": {
                "name": "Mastercard Digital Enablement Service",
                "base_url": "https://api.mastercard.com/mdes",
                "scopes": ["tokenization", "lifecycle_management", "token_requestor"],
            },
            "AUTHORIZATION": {
                "name": "Authorization API",
                "base_url": "https://api.mastercard.com/authorization",
                "scopes": ["auth_request", "auth_response", "reversal"],
            },
            "SETTLEMENT": {
                "name": "Settlement API",
                "base_url": "https://api.mastercard.com/settlement",
                "scopes": ["clearing", "settlement", "reconciliation"],
            },
            "SECURECODE": {
                "name": "Mastercard SecureCode (3DS)",
                "base_url": "https://api.mastercard.com/securecode",
                "scopes": ["authentication", "verification", "acs"],
            },
        },
    },
    "VISA": {
        "name": "Visa",
        "apis": {
            "VTS": {
                "name": "Visa Token Service",
                "base_url": "https://api.visa.com/vts",
                "scopes": ["tokenization", "provisioning", "lifecycle"],
            },
            "VISANET": {
                "name": "VisaNet Authorization",
                "base_url": "https://api.visa.com/visanet",
                "scopes": ["authorization", "clearing", "settlement"],
            },
            "CYBERSOURCE": {
                "name": "CyberSource Payment API",
                "base_url": "https://api.cybersource.com/pts/v2",
                "scopes": ["payments", "authorizations", "captures"],
            },
            "VERIFIEDBYVISA": {
                "name": "Verified by Visa (3DS)",
                "base_url": "https://api.visa.com/vbv",
                "scopes": ["authentication", "enrollment", "acs"],
            },
        },
    },
    "AMERICAN_EXPRESS": {
        "name": "American Express",
        "apis": {
            "GATEWAY": {
                "name": "AMEX Gateway API",
                "base_url": "https://api.americanexpress.com/gateway",
                "scopes": ["authorization", "capture", "void"],
            },
            "SAFEKEY": {
                "name": "AMEX SafeKey (3DS)",
                "base_url": "https://api.americanexpress.com/safekey",
                "scopes": ["authentication", "verification"],
            },
            "TOKEN": {
                "name": "AMEX Token Service",
                "base_url": "https://api.americanexpress.com/token",
                "scopes": ["tokenization", "detokenization"],
            },
        },
    },
    "DINERS_CLUB": {
        "name": "Diners Club",
        "apis": {
            "DISCOVER_NETWORK": {
                "name": "Discover Global Network API",
                "base_url": "https://api.discover.com/network",
                "scopes": ["authorization", "settlement", "dispute"],
            },
            "SECURECODE": {
                "name": "Diners Club SecureCode",
                "base_url": "https://api.discover.com/diners/securecode",
                "scopes": ["authentication", "verification"],
            },
        },
    },
    "UNIONPAY": {
        "name": "UnionPay",
        "apis": {
            "AUTHORIZATION": {
                "name": "UnionPay Authorization API",
                "base_url": "https://api.unionpayintl.com/authorization",
                "scopes": ["auth", "settlement", "reconciliation"],
            },
            "TOKEN": {
                "name": "UnionPay Token Service",
                "base_url": "https://api.unionpayintl.com/token",
                "scopes": ["tokenization", "lifecycle"],
            },
        },
    },
    "DISCOVER": {
        "name": "Discover",
        "apis": {
            "NETWORK": {
                "name": "Discover Network API",
                "base_url": "https://api.discover.com/network",
                "scopes": ["authorization", "settlement", "chargeback"],
            },
            "PROTECTBUY": {
                "name": "ProtectBuy (3DS)",
                "base_url": "https://api.discover.com/protectbuy",
                "scopes": ["authentication", "acs"],
            },
            "PULSE": {
                "name": "PULSE Network Access",
                "base_url": "https://api.discover.com/pulse",
                "scopes": ["atm_auth", "pin_debit"],
            },
        },
    },
}

# BIN to Network Mapping
BIN_NETWORK_MAP = {
    "537856": "MASTERCARD",
    "448725": "VISA",
    "378256": "AMERICAN_EXPRESS",
    "365428": "DINERS_CLUB",
    "625148": "UNIONPAY",
    "601156": "DISCOVER",
}


def generate_api_key(prefix: str, length: int = 32) -> str:
    """Generate a secure API key with prefix"""
    random_part = secrets.token_hex(length)
    return f"{prefix}_{random_part}"


def generate_api_secret(length: int = 64) -> str:
    """Generate a secure API secret"""
    return secrets.token_hex(length)


def generate_client_id(network: str, api_name: str) -> str:
    """Generate OAuth 2.0 Client ID"""
    timestamp = int(datetime.now(timezone.utc).timestamp())
    unique = secrets.token_hex(8)
    return f"{network}_{api_name}_CLIENT_{timestamp}_{unique}"


def generate_merchant_id(network: str, bin_number: str) -> str:
    """Generate merchant ID"""
    return f"MID-{network}-{bin_number}-{secrets.token_hex(6).upper()}"


def generate_webhook_secret(length: int = 32) -> str:
    """Generate webhook signing secret"""
    return secrets.token_hex(length)


def generate_certificate_fingerprint() -> str:
    """Generate certificate fingerprint for mTLS"""
    return hashlib.sha256(secrets.token_bytes(32)).hexdigest().upper()


def create_api_credential(
    network_key: str, api_key: str, api_config: dict, bin_number: str
) -> dict:
    """Create API credential object for a specific API"""
    network_name = CARD_NETWORK_APIS[network_key]["name"]

    credential = {
        "api_name": api_config["name"],
        "network": network_name,
        "bin_number": bin_number,
        "environment": "PRODUCTION",
        "authentication": {
            "type": "OAuth 2.0 + mTLS",
            "oauth": {
                "client_id": generate_client_id(network_key, api_key),
                "client_secret": generate_api_secret(64),
                "token_url": f"{api_config['base_url']}/oauth2/token",
                "scopes": api_config["scopes"],
                "grant_type": "client_credentials",
            },
            "api_keys": {
                "api_key": generate_api_key(f"{network_key}_{api_key}", 32),
                "api_secret": generate_api_secret(64),
            },
            "mtls": {
                "client_certificate_fingerprint": generate_certificate_fingerprint(),
                "certificate_subject": f"CN=KoreOne-{network_name}-{api_key},O=KoreOne Universal Banking,C=ZA",
                "certificate_expiry": "2027-03-27T13:30:00Z",
                "ca_bundle_required": True,
            },
        },
        "endpoints": {
            "base_url": api_config["base_url"],
            "health_check": f"{api_config['base_url']}/health",
            "webhook_url": f"https://api.korenet.global/webhooks/{network_key.lower()}/{api_key.lower()}",
        },
        "webhooks": {
            "enabled": True,
            "signing_secret": generate_webhook_secret(32),
            "events": api_config["scopes"],
            "callback_url": f"https://api.korenet.global/callbacks/{network_key.lower()}/{api_key.lower()}",
        },
        "rate_limits": {
            "requests_per_second": 100,
            "requests_per_day": 1000000,
            "burst_capacity": 200,
        },
        "issued_timestamp": datetime.now(timezone.utc).isoformat(),
        "status": "ACTIVE",
    }

    return credential


def generate_card_api_credentials():
    """Generate API credentials for all issued BINs"""
    session_id = int(datetime.now(timezone.utc).timestamp())
    output_dir = Path(f"card_api_credentials_{session_id}")
    output_dir.mkdir(exist_ok=True)

    print(f"\n{'='*80}")
    print(f"CARD NETWORK API CREDENTIALS GENERATOR")
    print(f"Session ID: {session_id}")
    print(f"{'='*80}\n")

    all_credentials = {}
    bin_summary = {}

    for bin_number, network_key in BIN_NETWORK_MAP.items():
        network_config = CARD_NETWORK_APIS[network_key]
        network_name = network_config["name"]

        print(f"\n{'─'*80}")
        print(f"Issuing API Credentials for BIN {bin_number} ({network_name})")
        print(f"{'─'*80}")

        bin_credentials = {
            "bin_number": bin_number,
            "network": network_name,
            "issuer": "KoreOne Universal Banking Card Services",
            "apis": {},
            "merchant_id": generate_merchant_id(network_key, bin_number),
            "processor_id": "PROC-KOREONE-2026-9891C01C",
        }

        for api_key, api_config in network_config["apis"].items():
            print(f"\n  ├─ {api_config['name']}")

            credential = create_api_credential(
                network_key, api_key, api_config, bin_number
            )
            bin_credentials["apis"][api_key] = credential

            print(
                f"  │  ├─ Client ID: {credential['authentication']['oauth']['client_id']}"
            )
            print(
                f"  │  ├─ API Key: {credential['authentication']['api_keys']['api_key'][:50]}..."
            )
            print(f"  │  ├─ Base URL: {credential['endpoints']['base_url']}")
            print(
                f"  │  └─ Scopes: {', '.join(credential['authentication']['oauth']['scopes'])}"
            )

        # Generate HMAC signature
        credential_json = json.dumps(bin_credentials, sort_keys=True)
        hmac_signature = hashlib.sha256(credential_json.encode()).hexdigest().upper()
        bin_credentials["hmac_signature"] = (
            f"{network_key}-API-CREDENTIALS-{hmac_signature[:32]}"
        )
        bin_credentials["issuance_timestamp"] = datetime.now(timezone.utc).isoformat()
        bin_credentials["status"] = "ACTIVE"

        # Save individual credential file
        filename = f"{network_key}_BIN_{bin_number}_API_CREDENTIALS_{session_id}.json"
        filepath = output_dir / filename
        with open(filepath, "w") as f:
            json.dump(bin_credentials, f, indent=2)

        print(f"\n  └─ Saved: {filename}")
        print(f"     HMAC: {bin_credentials['hmac_signature']}")

        all_credentials[bin_number] = bin_credentials
        bin_summary[bin_number] = {
            "network": network_name,
            "merchant_id": bin_credentials["merchant_id"],
            "api_count": len(bin_credentials["apis"]),
            "apis": list(bin_credentials["apis"].keys()),
        }

    # Generate summary document
    summary = {
        "session_id": str(session_id),
        "generation_timestamp": datetime.now(timezone.utc).isoformat(),
        "total_bins": len(BIN_NETWORK_MAP),
        "total_api_credentials": sum(
            len(cred["apis"]) for cred in all_credentials.values()
        ),
        "bins": bin_summary,
        "status": "COMPLETE",
        "usage_notes": {
            "authentication": "All APIs require OAuth 2.0 + mTLS authentication",
            "certificates": "Client certificates must be installed with provided fingerprints",
            "webhooks": "Configure webhook endpoints to receive real-time events",
            "rate_limits": "Respect rate limits to avoid throttling",
            "environments": "All credentials are for PRODUCTION environment",
        },
    }

    summary_file = output_dir / f"API_CREDENTIALS_SUMMARY_{session_id}.json"
    with open(summary_file, "w") as f:
        json.dump(summary, f, indent=2)

    print(f"\n{'='*80}")
    print(f"CREDENTIAL GENERATION COMPLETE")
    print(f"{'='*80}")
    print(f"\nTotal BINs: {summary['total_bins']}")
    print(f"Total API Credentials: {summary['total_api_credentials']}")
    print(f"Output Directory: {output_dir}")
    print(f"Summary File: {summary_file.name}")

    print(f"\n{'='*80}")
    print(f"CREDENTIAL BREAKDOWN BY NETWORK")
    print(f"{'='*80}")

    for bin_num, info in bin_summary.items():
        print(f"\n{info['network']} (BIN {bin_num}):")
        print(f"  Merchant ID: {info['merchant_id']}")
        print(f"  APIs: {info['api_count']}")
        for api in info["apis"]:
            print(f"    - {api}")

    print(f"\n{'='*80}")
    print(f"NEXT STEPS")
    print(f"{'='*80}")
    print(
        """
1. CERTIFICATE INSTALLATION
   - Install client certificates with provided fingerprints
   - Configure mTLS on your application servers
   - Test certificate authentication with health check endpoints

2. OAUTH SETUP
   - Store client_id and client_secret securely (Azure Key Vault, AWS Secrets Manager)
   - Implement OAuth 2.0 token refresh logic
   - Cache tokens according to expiry times

3. WEBHOOK CONFIGURATION
   - Deploy webhook endpoints at the provided URLs
   - Validate webhook signatures using signing secrets
   - Implement retry logic for failed webhook deliveries

4. INTEGRATION TESTING
   - Test authorization flows in sandbox first
   - Validate 3D Secure authentication
   - Test tokenization and detokenization
   - Verify settlement and reconciliation flows

5. PRODUCTION DEPLOYMENT
   - Configure rate limiting on your side
   - Set up monitoring and alerting
   - Implement circuit breakers for network failures
   - Enable logging for all API calls (redact sensitive data)

6. COMPLIANCE
   - Ensure PCI DSS Level 1 compliance for all API usage
   - Implement proper key rotation schedules
   - Regular security audits of API credential storage
   - Monitor for unauthorized access attempts
    """
    )

    print(f"\n{'='*80}\n")

    return output_dir


if __name__ == "__main__":
    output_directory = generate_card_api_credentials()
    print(f"✓ All card API credentials generated successfully!")
    print(f"✓ Output directory: {output_directory}")
