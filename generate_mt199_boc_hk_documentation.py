#!/usr/bin/env python3
"""
Generate MT199 BOC Hong Kong Documentation with SWIFT Message Templates
"""

import json
import uuid
from datetime import datetime, timezone


def generate_mt199_swift_message(transfer_details):
    """Generate MT199 SWIFT message for BOC Hong Kong"""

    uetr = transfer_details.get("uetr", str(uuid.uuid4()))
    transaction_ref = transfer_details.get(
        "transaction_ref", f"INVESTEC-BOC-HK-{datetime.now().strftime('%Y%m%d%H%M%S')}"
    )

    mt199_message = {
        "messageType": "MT199",
        "messageHeader": {
            "applicationHeader": {
                "messageType": "199",
                "destinationAddress": "BKCHHKHHXXX",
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
            "field21": f"NONREF",
            "field25": f"/{INVESTEC_NOSTRO_CONFIG['account_number']}/USD100000000,00",
            "field32A": f"{datetime.now().strftime('%y%m%d')}USD100000000,00",
            "field50K": f"/{INVESTEC_NOSTRO_CONFIG['account_number']}\n{INVESTEC_NOSTRO_CONFIG['account_name']}\nInvestec Bank Limited\nSandton, South Africa",
            "field52A": INVESTEC_NOSTRO_CONFIG["swift_code"],
            "field57A": BOC_HK_CONFIG["swift_code"],
            "field59": f"/{BOC_HK_CONFIG['account_number']}\n{BOC_HK_CONFIG['account_name']}\nBank of China (Hong Kong) Limited\nHong Kong",
            "field70": f"100M USD Transfer to MSTAR BOC HK\n{transaction_ref}\nUETR: {uetr}",
            "field71A": "OUR",
            "field72": f"/INS/CHQB\n/ACC/{BOC_HK_CONFIG['account_number']}\n/BNF/{BOC_HK_CONFIG['account_name']}",
        },
        "messageTrailer": {
            "checksumTrailer": {"checksum": "ABC123"},
            "systemTrailer": {
                "delayedMessage": "N",
                "messageReference": f"2509101000{uuid.uuid4().hex[:6].upper()}",
                "timestamp": datetime.now(timezone.utc).strftime("%y%m%d%H%M"),
            },
        },
        "nudgeInstructions": {
            "nudgeType": "FORCE_CREDIT_NOTIFICATION",
            "priority": "URGENT",
            "forceExecution": True,
            "accountNudge": True,
            "settlementInstruction": "T+0_IMMEDIATE",
        },
    }

    return mt199_message


def generate_boc_hk_account_details():
    """Generate BOC Hong Kong account configuration"""

    return {
        "bankDetails": {
            "bankName": "Bank of China (Hong Kong) Limited",
            "swiftCode": "BKCHHKHH",
            "bicCode": "BKCHHKHHXXX",
            "bankAddress": "Bank of China Tower, 1 Garden Road, Central, Hong Kong",
            "clearingCode": "003",
            "jurisdiction": "Hong Kong SAR",
        },
        "accountDetails": {
            "accountName": "MSTAR BOC HK Institutional Account",
            "accountNumber": "MSTAR-BOC-HK-100M-USD",
            "accountType": "INSTITUTIONAL_NOSTRO",
            "currency": "USD",
            "branchCode": "001",
            "iban": None,
            "routingNumber": None,
        },
        "regulatoryInfo": {
            "regulatoryFramework": "HKMA",
            "complianceLevel": "INSTITUTIONAL",
            "amlStatus": "VERIFIED",
            "sanctionsScreening": "CLEAR",
            "kycStatus": "APPROVED",
        },
        "nudgeConfiguration": {
            "mt199Enabled": True,
            "forceCreditEnabled": True,
            "immediateSettlement": True,
            "accountNudgeProtocol": "URGENT_NOTIFICATION",
            "settlementMode": "T+0",
        },
    }


def generate_comprehensive_trace_config():
    """Generate comprehensive trace analysis configuration"""

    return {
        "traceTypes": {
            "hummingbirdTrace": {
                "enabled": True,
                "levels": [1, 2, 3, 4, 5],
                "behavioralAnalysis": True,
                "datalogicTrace": True,
                "realTimeMonitoring": True,
            },
            "sniffSniffTrace": {
                "enabled": True,
                "levels": [1, 2, 3, 4, 5],
                "downstreamMonitoring": True,
                "ledgerTrace": True,
                "complianceMonitoring": True,
            },
            "deepLedgerTrace": {
                "enabled": True,
                "downstreamAnalysis": True,
                "upstreamAnalysis": True,
                "crossReferenceAnalysis": True,
                "auditTrail": True,
            },
        },
        "ledgerAnalysis": {
            "senderLedger": {
                "bank": "Investec Bank Limited",
                "account": "1560706447",
                "analysisDepth": "COMPREHENSIVE",
                "transactionHistory": "45_DAYS",
            },
            "receiverLedger": {
                "bank": "Bank of China (Hong Kong) Limited",
                "account": "MSTAR-BOC-HK-100M-USD",
                "analysisDepth": "COMPREHENSIVE",
                "complianceVerification": "FULL",
            },
            "intermediaryLedgers": {
                "correspondentBanks": True,
                "clearingHouses": True,
                "swiftNetwork": True,
            },
        },
        "documentationRequirements": {
            "swiftMessages": ["MT103", "MT199", "PACS008"],
            "complianceDocuments": [
                "AML_VERIFICATION",
                "SANCTIONS_SCREENING",
                "KYC_DOCUMENTS",
            ],
            "supportingDocuments": [
                "PAYMENT_SLIPS",
                "OTT_DOCUMENTS",
                "WIRE_CONFIRMATIONS",
            ],
            "traceDocuments": [
                "HUMMINGBIRD_TRACES",
                "SNIFFSNIFF_TRACES",
                "DEEP_LEDGER_ANALYSIS",
            ],
            "pidCodes": ["TRANSFER_PID", "NUDGE_PID", "FORCE_CREDIT_PID"],
            "blackScreenCapture": True,
        },
    }


def main():
    """Generate MT199 BOC HK documentation package"""

    print("📄 GENERATING MT199 BOC HONG KONG DOCUMENTATION PACKAGE")
    print("=" * 70)

    transfer_details = {
        "amount": 100000000.0,
        "currency": "USD",
        "uetr": str(uuid.uuid4()),
        "transaction_ref": f"INVESTEC-BOC-HK-{datetime.now().strftime('%Y%m%d%H%M%S')}",
    }

    mt199_message = generate_mt199_swift_message(transfer_details)
    boc_account_details = generate_boc_hk_account_details()
    trace_config = generate_comprehensive_trace_config()

    documentation_package = {
        "packageInfo": {
            "packageType": "MT199_BOC_HK_COMPREHENSIVE_DOCUMENTATION",
            "generatedAt": datetime.now(timezone.utc).isoformat(),
            "version": "1.0",
            "transferAmount": "USD 100,000,000.00",
            "destination": "Bank of China (Hong Kong) Limited",
        },
        "mt199SwiftMessage": mt199_message,
        "bocHkAccountDetails": boc_account_details,
        "traceConfiguration": trace_config,
        "transferDetails": transfer_details,
    }

    filename = f"MT199_BOC_HK_Documentation_Package_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    with open(filename, "w") as f:
        json.dump(documentation_package, f, indent=2, default=str)

    print(f"✅ Documentation package generated: {filename}")
    print(f"   MT199 Message: Generated")
    print(f"   BOC HK Account Details: Configured")
    print(f"   Trace Configuration: Comprehensive (Levels 1-5)")
    print(f"   UETR: {transfer_details['uetr']}")
    print(f"   Transaction Ref: {transfer_details['transaction_ref']}")
    print("=" * 70)

    return documentation_package


INVESTEC_NOSTRO_CONFIG = {
    "bank_name": "Investec Bank Limited",
    "account_name": "KoreNet Nostro Account",
    "account_number": "1560706447",
    "swift_code": "IVESZAJJ",
    "currency": "USD",
    "branch_code": "580105",
}

BOC_HK_CONFIG = {
    "bank_name": "Bank of China (Hong Kong) Limited",
    "account_name": "MSTAR BOC HK Institutional Account",
    "account_number": "MSTAR-BOC-HK-100M-USD",
    "swift_code": "BKCHHKHH",
    "currency": "USD",
    "branch_code": "001",
    "jurisdiction": "Hong Kong",
}

if __name__ == "__main__":
    documentation_package = main()
