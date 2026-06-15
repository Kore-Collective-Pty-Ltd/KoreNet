#!/usr/bin/env python3
"""
Test script for 20B fund release operations
"""

import sys
import os


def test_script_imports():
    """Test that the main script imports successfully"""
    try:
        from execute_20b_fund_release_operations import (
            identify_20b_vaults_with_holds,
            is_excluded_escrow_vault,
            has_fund_holds,
            get_auth_headers,
        )

        print("✅ Script imports successfully")
        print("✅ All required functions available")
        return True
    except ImportError as e:
        print(f"❌ Import error: {e}")
        return False


def test_exclusion_logic():
    """Test the exclusion logic for Investec and BOC escrow"""
    from execute_20b_fund_release_operations import is_excluded_escrow_vault

    investec_vault = {
        "vaultId": "investec-nostro-marjorie-20b",
        "vaultName": "Investec Escrow Account",
        "accountNumber": "INVESTEC-NOSTRO-MARJORIE-20B",
        "ownerId": "marjorie.bingham@korenet.vip",
    }

    boc_vault = {
        "vaultId": "boc-escrow-20b-usd",
        "vaultName": "Bank of China Escrow",
        "accountNumber": "BOC-ESCROW-20B-USD",
        "ownerId": "korenet-escrow@bkchcnbj.com",
    }

    regular_vault = {
        "vaultId": "20b-fnb-regular-vault",
        "vaultName": "20B FNB Regular Vault",
        "accountNumber": "FNB-20B-REGULAR",
        "ownerId": "fnb-operations@korenet.vip",
    }

    investec_excluded = is_excluded_escrow_vault(investec_vault)
    boc_excluded = is_excluded_escrow_vault(boc_vault)
    regular_excluded = is_excluded_escrow_vault(regular_vault)

    print(f"✅ Investec vault exclusion: {investec_excluded} (should be True)")
    print(f"✅ BOC vault exclusion: {boc_excluded} (should be True)")
    print(f"✅ Regular vault exclusion: {regular_excluded} (should be False)")

    return investec_excluded and boc_excluded and not regular_excluded


if __name__ == "__main__":
    print("🧪 TESTING 20B FUND RELEASE SCRIPT")
    print("=" * 50)

    import_success = test_script_imports()

    if import_success:
        exclusion_success = test_exclusion_logic()

        if exclusion_success:
            print("\n✅ ALL TESTS PASSED")
            print("🚀 Script is ready for execution")
        else:
            print("\n❌ EXCLUSION LOGIC TESTS FAILED")
            sys.exit(1)
    else:
        print("\n❌ IMPORT TESTS FAILED")
        sys.exit(1)
