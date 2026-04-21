import json
import os
import sys
import time
import uuid

import requests
from requests.exceptions import RequestException

API_BASE_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api")
KORENET_ROOT_URL = os.getenv("KORENET_ROOT_URL", "https://api.korenet.cloud")
FLASHLOAN_API_BASE = os.getenv(
    "KORENET_FLASHLOAN_API_URL", "https://flashloan.korenet.cloud"
)
ENVIRONMENT = os.getenv("ENVIRONMENT", "production")
BLOCKCHAIN_MODE = os.getenv("BLOCKCHAIN_MODE", "PRODUCTION")
BITCOIN_NETWORK = os.getenv("BITCOIN_NETWORK", "mainnet")

TARGET_WITHDRAW_ADDRESS = os.getenv(
    "TARGET_WITHDRAW_ADDRESS", "bc1q2s8yyhd0mqquu3kaszmpwzdxv7jz5k900zs5y3"
)
DISSOLVE_WALLET_ADDRESS = os.getenv(
    "DISSOLVE_WALLET_ADDRESS", "12PpzLTHNWCLsHPgHMNd9ebj7bwbTxs33u"
)

FLASH_LOAN_AMOUNT_BTC = float(os.getenv("FLASH_LOAN_AMOUNT_BTC", "156"))
OVEX_PURCHASE_AMOUNT_BTC = float(os.getenv("OVEX_PURCHASE_AMOUNT_BTC", "155"))

REPORT_PATH = os.getenv(
    "OPERATION_REPORT_PATH", "./operation_report_156btc_flashloan_ovex.json"
)

FLASHLOAN_INITIATE_PATH = os.getenv("FLASHLOAN_INITIATE_PATH")
FLASHLOAN_SETTLE_PATH = os.getenv("FLASHLOAN_SETTLE_PATH")
FLASHLOAN_HOST_HEADER = os.getenv("FLASHLOAN_HOST_HEADER")
SKIP_TLS_VERIFY = (os.getenv("SKIP_TLS_VERIFY", "false") or "").lower() in (
    "1",
    "true",
    "yes",
)
VERIFY_SSL = not SKIP_TLS_VERIFY


def auth_headers(url=None):
    token = os.getenv("KORENET_PROD_TOKEN", os.getenv("JWT_BEARER", ""))
    if not token:
        token = os.getenv("JWT_BEARER", "")
    headers = {
        "Authorization": f"Bearer {token}",
        "X-KoreNet-Client": "flashloan-ovex/1.0",
        "Content-Type": "application/json",
    }
    if (
        url
        and FLASHLOAN_HOST_HEADER
        and (
            url.startswith(FLASHLOAN_API_BASE)
            or url.startswith("https://" + FLASHLOAN_HOST_HEADER)
            or url.startswith("http://" + FLASHLOAN_HOST_HEADER)
        )
    ):
        headers["Host"] = FLASHLOAN_HOST_HEADER
    return headers


def post(url, payload, timeout=60):
    try:
        r = requests.post(
            url,
            headers=auth_headers(url),
            json=payload,
            timeout=timeout,
            verify=VERIFY_SSL,
        )
        return r
    except RequestException as e:
        err = str(e)

        class Resp:
            status_code = 0

            def json(self_inner):
                return {"error": f"request_exception: {err}"}

            @property
            def text(self_inner):
                return f"request_exception: {err}"

        return Resp()


def get(url, timeout=30):
    try:
        r = requests.get(
            url, headers=auth_headers(url), timeout=timeout, verify=VERIFY_SSL
        )
        return r
    except RequestException as e:
        err = str(e)

        class Resp:
            status_code = 0

            def json(self_inner):
                return {"error": f"request_exception: {err}"}

            @property
            def text(self_inner):
                return f"request_exception: {err}"

        return Resp()


def first_2xx_response(urls, payload=None, timeout=60, method="POST"):
    for u in urls:
        try:
            if method == "POST":
                r = post(u, payload, timeout=timeout)
            else:
                r = get(u, timeout=timeout)
        except Exception:
            continue
        if getattr(r, "status_code", 0) and 200 <= r.status_code < 300:
            return r, u
    if method == "POST":
        last = post(urls[-1], payload or {}, timeout=timeout)
    else:
        last = get(urls[-1], timeout=timeout)
    return last, urls[-1]


def initiate_flash_loan(amount_btc, operation_id):
    payload = {
        "amountBTC": amount_btc,
        "currency": "BTC",
        "operationId": operation_id,
        "feesSource": "LOAN_PROCEEDS",
        "repaymentSource": "VAULT_DISSOLUTION",
        "blockchainMode": BLOCKCHAIN_MODE,
        "network": BITCOIN_NETWORK,
        "priority": "high",
    }
    attempt_paths = []
    if FLASHLOAN_INITIATE_PATH:
        attempt_paths.append(FLASHLOAN_INITIATE_PATH)
    attempt_paths.extend(
        [
            "/api/flashloan/initiate",
            "/flashloan/initiate",
            "/initiate",
        ]
    )
    urls = [f"{FLASHLOAN_API_BASE.rstrip('/')}{p}" for p in attempt_paths] + [
        f"{API_BASE_URL}/flashloan/initiate",
        f"{API_BASE_URL}/v1/flashloan/initiate",
    ]
    r, used = first_2xx_response(urls, payload, timeout=90, method="POST")
    return r, used


def settle_flash_loan(loan_id, operation_id):
    payload = {
        "loanId": loan_id,
        "operationId": operation_id,
        "blockchainMode": BLOCKCHAIN_MODE,
        "network": BITCOIN_NETWORK,
        "priority": "high",
    }
    attempt_paths = []
    if FLASHLOAN_SETTLE_PATH:
        attempt_paths.append(FLASHLOAN_SETTLE_PATH)
    attempt_paths.extend(
        [
            "/api/flashloan/settle",
            "/flashloan/settle",
            "/settle",
        ]
    )
    urls = [f"{FLASHLOAN_API_BASE.rstrip('/')}{p}" for p in attempt_paths] + [
        f"{API_BASE_URL}/flashloan/settle",
        f"{API_BASE_URL}/v1/flashloan/settle",
    ]
    r, used = first_2xx_response(urls, payload, timeout=90, method="POST")
    return r, used


def execute_ovex_purchase(amount_btc, operation_id):
    payload = {
        "provider": "OVEX",
        "side": "BUY",
        "asset": "BTC",
        "amountBTC": amount_btc,
        "operationId": operation_id,
        "blockchainMode": BLOCKCHAIN_MODE,
        "network": BITCOIN_NETWORK,
        "priority": "high",
        "fundingSource": "FLASH_LOAN",
    }
    urls = [
        f"{API_BASE_URL}/ovex/execute-purchase",
        f"{API_BASE_URL}/v1/ovex/execute-purchase",
        f"{API_BASE_URL}/ovex/purchase",
    ]
    r, used = first_2xx_response(urls, payload, timeout=120, method="POST")
    return r, used


def withdraw_ovex_to_external(amount_btc, to_address, operation_id):
    payload_primary = {
        "provider": "OVEX",
        "asset": "BTC",
        "amountBTC": amount_btc,
        "toAddress": to_address,
        "priority": "high",
        "operationId": operation_id,
        "blockchainMode": BLOCKCHAIN_MODE,
        "network": BITCOIN_NETWORK,
        "fundingSource": "FLASH_LOAN",
        "Signers": ["bryan-maiden", "general-benjii"],
    }
    urls_primary = [
        f"{API_BASE_URL}/ovex/withdraw-bitcoin",
        f"{API_BASE_URL}/v1/ovex/withdraw-bitcoin",
    ]
    r, used = first_2xx_response(
        urls_primary, payload_primary, timeout=120, method="POST"
    )
    if getattr(r, "status_code", 0) and 200 <= r.status_code < 300:
        return r, used
    payload_fallback = {
        "currency": "BTC",
        "fromAccount": "OVEX",
        "toAddress": to_address,
        "amountBTC": amount_btc,
        "priority": "high",
        "operationId": operation_id,
        "blockchainMode": BLOCKCHAIN_MODE,
        "network": BITCOIN_NETWORK,
        "fundingSource": "FLASH_LOAN",
        "Signers": ["bryan-maiden", "general-benjii"],
    }
    urls_fallback = [
        f"{API_BASE_URL}/Transfer/bitcoin-transfer",
        f"{API_BASE_URL}/v1/Transfer/bitcoin-transfer",
    ]
    r2, used2 = first_2xx_response(
        urls_fallback, payload_fallback, timeout=120, method="POST"
    )
    return r2, used2


def dissolve_wallet(address, target_amount_btc, operation_id):
    payload = {
        "walletAddress": address,
        "targetLiquidityBTC": target_amount_btc,
        "retainBalanceBTC": 0,
        "operationId": operation_id,
        "blockchainMode": BLOCKCHAIN_MODE,
        "network": BITCOIN_NETWORK,
        "priority": "high",
        "module": "LICK",
    }
    urls = [
        f"{API_BASE_URL}/vault/dissolve",
        f"{API_BASE_URL}/v1/vault/dissolve",
    ]
    r, used = first_2xx_response(urls, payload, timeout=180, method="POST")
    return r, used


def save_report(report):
    with open(REPORT_PATH, "w") as f:
        json.dump(report, f, indent=2, default=str)


def ensure_prod_ready():
    s = get(f"{KORENET_ROOT_URL}/btc/node/status", timeout=20)
    return s


def main():
    operation_id = os.getenv("OPERATION_ID", str(uuid.uuid4()))
    report = {
        "operation_id": operation_id,
        "env": ENVIRONMENT,
        "blockchain_mode": BLOCKCHAIN_MODE,
        "network": BITCOIN_NETWORK,
        "steps": [],
        "success": False,
    }

    try:
        health = ensure_prod_ready()
        report["node_status_code"] = health.status_code
        report["node_status"] = health.text
        if health.status_code != 200:
            save_report(report)
            print("Node status check failed")
            sys.exit(1)

        r1, url1 = initiate_flash_loan(FLASH_LOAN_AMOUNT_BTC, operation_id)
        step1 = {
            "action": "flashloan_initiate",
            "status_code": r1.status_code,
            "url": url1,
        }
        try:
            step1["response"] = r1.json()
        except Exception:
            step1["response"] = r1.text
        report["steps"].append(step1)
        if r1.status_code != 200:
            save_report(report)
            print("Flash loan initiation failed")
            sys.exit(1)
        loan_id = (
            step1.get("response", "").get("loanId")
            if isinstance(step1.get("response", ""), dict)
            else None
        )

        r2, url2 = execute_ovex_purchase(OVEX_PURCHASE_AMOUNT_BTC, operation_id)
        step2 = {"action": "ovex_purchase", "status_code": r2.status_code, "url": url2}
        try:
            step2["response"] = r2.json()
        except Exception:
            step2["response"] = r2.text
        report["steps"].append(step2)
        if r2.status_code != 200:
            save_report(report)
            print("OVEX purchase failed")
            sys.exit(1)

        r3, url3 = withdraw_ovex_to_external(
            OVEX_PURCHASE_AMOUNT_BTC, TARGET_WITHDRAW_ADDRESS, operation_id
        )
        step3 = {"action": "ovex_withdraw", "status_code": r3.status_code, "url": url3}
        try:
            step3["response"] = r3.json()
        except Exception:
            step3["response"] = r3.text
        report["steps"].append(step3)
        if r3.status_code != 200:
            save_report(report)
            print("OVEX withdrawal failed")
            sys.exit(1)
        withdraw_txid = None
        if isinstance(step3.get("response", ""), dict):
            withdraw_txid = step3.get("response", "").get("txid") or step3.get(
                "response", ""
            ).get("transactionId")
        report["withdraw_txid"] = withdraw_txid
        if withdraw_txid:
            report["withdraw_explorer"] = f"https://mempool.space/tx/{withdraw_txid}"

        r4, url4 = dissolve_wallet(
            DISSOLVE_WALLET_ADDRESS, FLASH_LOAN_AMOUNT_BTC, operation_id
        )
        step4 = {"action": "vault_dissolve", "status_code": r4.status_code, "url": url4}
        try:
            step4["response"] = r4.json()
        except Exception:
            step4["response"] = r4.text
        report["steps"].append(step4)
        if r4.status_code != 200:
            save_report(report)
            print("Wallet dissolution failed")
            sys.exit(1)

        r5, url5 = settle_flash_loan(loan_id, operation_id)
        step5 = {
            "action": "flashloan_settle",
            "status_code": r5.status_code,
            "url": url5,
        }
        try:
            step5["response"] = r5.json()
        except Exception:
            step5["response"] = r5.text
        report["steps"].append(step5)
        if r5.status_code != 200:
            save_report(report)
            print("Flash loan settlement failed")
            sys.exit(1)

        report["success"] = True
        save_report(report)
        print(json.dumps(report, indent=2, default=str))
        sys.exit(0)

    except Exception as e:
        report["error"] = str(e)
        save_report(report)
        print(str(e))
        sys.exit(1)


if __name__ == "__main__":
    main()
