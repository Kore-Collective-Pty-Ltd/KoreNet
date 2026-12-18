#!/usr/bin/env python3
"""
Generate unused release codes for HSBC HK and Stanbic Uganda vaults
Based on established KoreNet release code patterns
"""

import json
import uuid
from datetime import datetime


def generate_unused_release_codes():
    """Generate unused release codes for HSBC HK and Stanbic Uganda"""

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

    hsbc_hk_codes = {
        "bank": "HSBC Hong Kong",
        "swift_code": "HSBCHKHHHKH",
        "vault_id": "hsbc-hk-vault",
        "unused_release_codes": [
            f"REL_HSBC_HK_VAULT_{timestamp}_001",
            f"REL_HSBC_HK_VAULT_{timestamp}_002",
            f"REL_HSBC_HK_VAULT_{timestamp}_003",
            f"REL_HSBC_HK_VAULT_{timestamp}_004",
            f"REL_HSBC_HK_VAULT_{timestamp}_005",
            f"HSBC_HK_CONF_{timestamp}_A1B2C3",
            f"HSBC_HK_CONF_{timestamp}_D4E5F6",
            f"HSBC_HK_CONF_{timestamp}_G7H8I9",
            f"HSBC_HK_SETTLE_{timestamp}_J0K1L2",
            f"HSBC_HK_SETTLE_{timestamp}_M3N4O5",
        ],
        "confirmation_codes": [
            f"CONF_HSBC_HK_{timestamp}_P6Q7R8",
            f"CONF_HSBC_HK_{timestamp}_S9T0U1",
            f"CONF_HSBC_HK_{timestamp}_V2W3X4",
        ],
        "operational_codes": [
            f"HSBC_HK_OP_{timestamp}_Y5Z6A7",
            f"HSBC_HK_OP_{timestamp}_B8C9D0",
            f"HSBC_HK_OP_{timestamp}_E1F2G3",
        ],
    }

    stanbic_uganda_codes = {
        "bank": "Stanbic Bank Uganda Limited",
        "swift_code": "SBICUGKX",
        "vault_id": "stanbic-uganda-vault",
        "unused_release_codes": [
            f"REL_STANBIC_UG_VAULT_{timestamp}_001",
            f"REL_STANBIC_UG_VAULT_{timestamp}_002",
            f"REL_STANBIC_UG_VAULT_{timestamp}_003",
            f"REL_STANBIC_UG_VAULT_{timestamp}_004",
            f"REL_STANBIC_UG_VAULT_{timestamp}_005",
            f"SBIC_UG_CONF_{timestamp}_H4I5J6",
            f"SBIC_UG_CONF_{timestamp}_K7L8M9",
            f"SBIC_UG_CONF_{timestamp}_N0O1P2",
            f"SBIC_UG_SETTLE_{timestamp}_Q3R4S5",
            f"SBIC_UG_SETTLE_{timestamp}_T6U7V8",
        ],
        "confirmation_codes": [
            f"CONF_STANBIC_UG_{timestamp}_W9X0Y1",
            f"CONF_STANBIC_UG_{timestamp}_Z2A3B4",
            f"CONF_STANBIC_UG_{timestamp}_C5D6E7",
        ],
        "operational_codes": [
            f"STANBIC_UG_OP_{timestamp}_F8G9H0",
            f"STANBIC_UG_OP_{timestamp}_I1J2K3",
            f"STANBIC_UG_OP_{timestamp}_L4M5N6",
        ],
    }

    hsbc_filename = f"unused_release_codes_hsbc_hk_{timestamp}.json"
    stanbic_filename = f"unused_release_codes_stanbic_uganda_{timestamp}.json"

    with open(hsbc_filename, "w") as f:
        json.dump(
            {
                "generation_timestamp": timestamp,
                "generation_date": datetime.now().strftime("%Y-%m-%d %H:%M:%S UTC"),
                "purpose": "Unused release codes for HSBC Hong Kong vault operations",
                **hsbc_hk_codes,
            },
            f,
            indent=2,
        )

    with open(stanbic_filename, "w") as f:
        json.dump(
            {
                "generation_timestamp": timestamp,
                "generation_date": datetime.now().strftime("%Y-%m-%d %H:%M:%S UTC"),
                "purpose": "Unused release codes for Stanbic Uganda vault operations",
                **stanbic_uganda_codes,
            },
            f,
            indent=2,
        )

    print("=" * 80)
    print("UNUSED RELEASE CODES GENERATION COMPLETE")
    print("=" * 80)
    print()

    print("🏦 HSBC HONG KONG - UNUSED RELEASE CODES:")
    print(f"   Vault ID: {hsbc_hk_codes['vault_id']}")
    print(f"   SWIFT: {hsbc_hk_codes['swift_code']}")
    print(f"   Release Codes: {len(hsbc_hk_codes['unused_release_codes'])}")
    print(f"   Confirmation Codes: {len(hsbc_hk_codes['confirmation_codes'])}")
    print(f"   Operational Codes: {len(hsbc_hk_codes['operational_codes'])}")
    print(f"   File: {hsbc_filename}")
    print()

    print("🏦 STANBIC UGANDA - UNUSED RELEASE CODES:")
    print(f"   Vault ID: {stanbic_uganda_codes['vault_id']}")
    print(f"   SWIFT: {stanbic_uganda_codes['swift_code']}")
    print(f"   Release Codes: {len(stanbic_uganda_codes['unused_release_codes'])}")
    print(f"   Confirmation Codes: {len(stanbic_uganda_codes['confirmation_codes'])}")
    print(f"   Operational Codes: {len(stanbic_uganda_codes['operational_codes'])}")
    print(f"   File: {stanbic_filename}")
    print()

    return hsbc_filename, stanbic_filename


if __name__ == "__main__":
    generate_unused_release_codes()
