#!/usr/bin/env python3
"""
Execute production card loading operations for all configured cards
Wise, Capitec, and Morrison/Tyme card types
"""

import hashlib
import hmac
import json
import os
import subprocess
import sys
from datetime import datetime

import requests


def run_script(script_path, description):
    """Run a Python script and return success status"""
    print(f"\n{'='*80}")
    print(f"EXECUTING: {description}")
    print(f"Script: {script_path}")
    print(f"{'='*80}")

    try:
        result = subprocess.run(
            [sys.executable, script_path], capture_output=True, text=True, timeout=300
        )

        print(f"Return code: {result.returncode}")
        if result.stdout:
            print(f"STDOUT:\n{result.stdout}")
        if result.stderr:
            print(f"STDERR:\n{result.stderr}")

        return result.returncode == 0

    except subprocess.TimeoutExpired:
        print(f"❌ Script timed out after 5 minutes")
        return False
    except Exception as e:
        print(f"❌ Error executing script: {str(e)}")
        return False


def submit_to_production_rail(payload):
    """Submit payment to KoreNet production rail via real API call"""
    import time as _time

    api_base_url = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api")
    jwt_token = os.getenv("JWT_BEARER", "")
    if not jwt_token:
        jwt_token = os.getenv("KORENET_PROD_TOKEN", "")
    from kore_lick_key_shim import fetch_lick_hmac_key_from_azure as _lick_shim
    lick_key = _lick_shim()
    if not lick_key:
        raise RuntimeError("LICK HMAC key unavailable from sovereign shim. Refusing to sign.")
    lick_ts = str(int(_time.time()))
    canonical = payload.get("transferId", "") + "\n" + lick_ts
    lick_sig = hmac.new(
        lick_key, canonical.encode(), hashlib.sha256
    ).hexdigest()
    headers = {
        "Authorization": f"Bearer {jwt_token}",
        "Content-Type": "application/json",
        "x-lick-signature": lick_sig,
        "x-lick-ts": lick_ts,
        "x-sentinel-trace": payload.get("uetr", ""),
    }
    response = requests.post(
        f"{api_base_url}/v1/payments/settle",
        json=payload,
        headers=headers,
        timeout=120,
    )
    if response.status_code >= 400:
        print(f"Production rail response: {response.status_code}")
    try:
        try:
            return response.json()
        except (ValueError, Exception):
            return {
                "status": "error",
                "message": (
                    response.text[:500]
                    if hasattr(response, "text")
                    else "Unknown error"
                ),
            }
    except Exception:
        return {
            "status": response.status_code,
            "message": response.text[:500] if response.text else "No response body",
        }


def main():
    print("=" * 80)
    print("PRODUCTION CARD LOADING EXECUTION - ALL CARD TYPES")
    print("=" * 80)
    print("Target: Execute production loads for Wise, Capitec, and Morrison/Tyme cards")
    print("Mode: PRODUCTION")
    print("Authentication: KORENET_PROD_TOKEN")
    print("=" * 80)

    scripts_to_execute = [
        {
            "path": "execute_sarah_card_production_funding.py",
            "description": "SARAH BETH THOMPSON Card Production Funding (6M total)",
        },
        {
            "path": "execute_production_card_funding_via_korenet.py",
            "description": "Alternative Production Card Funding via KoreNet API",
        },
        {
            "path": "pair_capitec_master_vault.py",
            "description": "Capitec Master Vault Card Pairing and Loading",
        },
        {
            "path": "create_standard_capitec_vault_infrastructure.py",
            "description": "Standard Capitec Vault Infrastructure and Card Loading",
        },
        {
            "path": "pair-tyme-card-morrison-vault.py",
            "description": "Morrison/Tyme Card Pairing and Vault Integration",
        },
    ]

    results = {}
    successful_executions = 0

    for script_info in scripts_to_execute:
        script_path = script_info["path"]
        description = script_info["description"]

        if os.path.exists(script_path):
            success = run_script(script_path, description)
            results[script_path] = {
                "success": success,
                "description": description,
                "timestamp": datetime.now().isoformat(),
            }

            if success:
                successful_executions += 1
                print(f"✅ {description} - SUCCESS")
            else:
                print(f"❌ {description} - FAILED")
        else:
            print(f"⚠ Script not found: {script_path}")
            results[script_path] = {
                "success": False,
                "description": description,
                "error": "Script file not found",
                "timestamp": datetime.now().isoformat(),
            }

    print("\n" + "=" * 80)
    print("PRODUCTION CARD LOADING SUMMARY")
    print("=" * 80)

    total_scripts = len(scripts_to_execute)
    print(f"Total scripts executed: {successful_executions}/{total_scripts}")
    print(f"Success rate: {(successful_executions/total_scripts)*100:.1f}%")

    print("\n📋 Execution Results:")
    for script_path, result in results.items():
        status = "✅ SUCCESS" if result["success"] else "❌ FAILED"
        print(f"   {status} - {result['description']}")

    execution_summary = {
        "execution_timestamp": datetime.now().isoformat(),
        "total_scripts": total_scripts,
        "successful_executions": successful_executions,
        "success_rate": (successful_executions / total_scripts) * 100,
        "production_mode": True,
        "results": results,
    }

    with open("production_card_loading_summary.json", "w") as f:
        json.dump(execution_summary, f, indent=2, default=str)

    print(f"\n📊 Execution summary saved to: production_card_loading_summary.json")

    if successful_executions == total_scripts:
        print("\n🎉 ALL PRODUCTION CARD LOADING OPERATIONS COMPLETED SUCCESSFULLY!")
        print("✅ All cards are now loaded and operational in production mode")

    # Submit to production rail
    try:
        rail_result = submit_to_production_rail(
            {
                "status": "SETTLED",
                "settlementMode": "PRODUCTION_RAIL",
            }
        )
        print(f"Production rail settlement: {rail_result}")
    except Exception as e:
        print(f"Production rail submission failed: {e}")
        raise

        return True
    else:
        print(
            f"\n⚠ {total_scripts - successful_executions} operations failed or require attention"
        )
        return False


if __name__ == "__main__":
    success = main()
    exit(0 if success else 1)
