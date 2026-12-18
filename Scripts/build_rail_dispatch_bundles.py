#!/usr/bin/env python3
"""Build per-pod dispatch bundles for RB-ZAR-BATCH-RAIL-DISPATCH-001.

Resolves connector credentials from cluster secrets / Key Vault and writes
three bundle JSONs to C:/tmp/raildispatch/ (outside the repo — never commit).
No secret values are printed.
"""
import base64
import json
import subprocess
import sys
from pathlib import Path

OUT = Path("C:/tmp/raildispatch")
OUT.mkdir(parents=True, exist_ok=True)

KUBE_CTX = "akskoreneet"
NS = "default"
KV = "koreconfigsa"
RUNBOOK = "RB-ZAR-BATCH-RAIL-DISPATCH-001"

sys.path.insert(0, str(Path(__file__).resolve().parent))
from rb_zar_batch_rail_dispatch_001 import LEGS  # noqa: E402


def ks(secret, key):
    r = subprocess.run(
        [
            "kubectl",
            "--context",
            KUBE_CTX,
            "-n",
            NS,
            "get",
            "secret",
            secret,
            "-o",
            f"jsonpath={{.data.{key}}}",
        ],
        capture_output=True,
        text=True,
    )
    return base64.b64decode(r.stdout.strip()).decode() if r.stdout.strip() else ""


def kv(name):
    r = subprocess.run(
        f'az keyvault secret show --vault-name {KV} --name "{name}" '
        "--query value -o tsv",
        shell=True,
        capture_output=True,
        text=True,
    )
    return r.stdout.strip()


def leg_to_spec(leg):
    return {
        "kore_id": leg["kore_id"],
        "uetr": leg["uetr"],
        "idem": f"{RUNBOOK}:{leg['uetr']}",
        "sender_name": leg["sender_name"],
        "sender_account": leg["sender_account"],
        "sender_bic": leg["sender_bic"],
        "sender_branch": leg.get("sender_branch", ""),
        "sender_bank": leg["sender_bank"],
        "beneficiary_name": leg["beneficiary_name"],
        "beneficiary_account": leg["beneficiary_account"],
        "beneficiary_bic": leg["beneficiary_bic"],
        "beneficiary_branch": leg.get("beneficiary_branch", ""),
        "beneficiary_bank": leg["beneficiary_bank"],
        "amount": leg["amount"],
        "currency": leg["currency"],
        "rail": leg["rail"],
        "reference": leg["reference"],
        "remittance_info": leg.get("remittance_info", ""),
        "metadata": {
            "runbookId": RUNBOOK,
            "legRunbook": leg["leg_runbook"],
            "dualSignoff": "RB-ZAR-BATCH-DUAL-SIGNOFF-001",
            "ownerTreasurySignoff": "RB-ZAR-BATCH-OWNER-TREASURY-SIGNOFF-001",
            **(
                {"ownerDirective": leg["owner_directive"]}
                if leg.get("owner_directive")
                else {}
            ),
            **(
                {"ownerOverride": leg["owner_override"]}
                if leg.get("owner_override")
                else {}
            ),
        },
    }


ive_legs = [l for l in LEGS if l["sender_bic"] == "IVESZAJJXXX"]
sb_legs = [l for l in LEGS if l["sender_bic"] == "SBZAZAJJ"]
citi_legs = [l for l in LEGS if l["sender_bic"] == "CITIUS33"]

_lick = (
    ks("korenet-secrets", "UNIVERSAL_LICK_HMAC_KEY")
    or ks("korenet-secrets", "KORE_LICK_HMAC_KEY")
    or ks("korenet-secrets", "LICK_HMAC_KEY")
)

bundles = {
    "iveszajj": {
        "env": {
            "UNIVERSAL_LICK_HMAC_KEY": _lick,
            "INVESTEC_CLIENT_ID": kv("investec-client-id")
            or ks("investec-pb-secrets", "clientId"),
            "INVESTEC_CLIENT_SECRET": kv("investec-client-secret")
            or ks("investec-pb-secrets", "clientSecret"),
            "INVESTEC_API_KEY": kv("investec-api-key")
            or ks("investec-pb-secrets", "apiKey"),
        },
        "module": "investec_connector",
        "cls": "InvestecConnector",
        "bic": "IVESZAJJXXX",
        "legs": [leg_to_spec(l) for l in ive_legs],
    },
    "sbzazajj": {
        "env": {
            "UNIVERSAL_LICK_HMAC_KEY": _lick,
            "STANDARD_BANK_CLIENT_ID": ks(
                "korenet-api-standardbank-credentials", "StandardBankApi__H2H__ClientId"
            ),
            "STANDARD_BANK_CLIENT_SECRET": ks(
                "korenet-api-standardbank-credentials",
                "StandardBankApi__H2H__ClientSecret",
            ),
            "STANDARD_BANK_API_KEY": ks(
                "korenet-api-standardbank-credentials", "StandardBankApi__H2H__ApiKey"
            ),
            "STANDARD_BANK_H2H_CHANNEL": "H2H",
        },
        "module": "standard_bank_connector",
        "cls": "StandardBankConnector",
        "bic": "SBZAZAJJ",
        "legs": [leg_to_spec(l) for l in sb_legs],
    },
    "citius33": {
        "env": {
            "UNIVERSAL_LICK_HMAC_KEY": _lick,
            "CITIBANK_CLIENT_ID": kv("CITIBANK-CLIENT-ID"),
            "CITIBANK_CLIENT_SECRET": kv("CITIBANK-CLIENT-SECRET"),
            "CITIBANK_API_KEY": kv("CITIBANK-API-KEY") or kv("CITI-FEDWIRE-API-KEY"),
            "CITIBANK_OPERATOR_APPROVAL_SECRET": kv(
                "CITIBANK-OPERATOR-APPROVAL-SECRET"
            ),
            "CITIBANK_MTLS_REQUIRED": "1",
            "KORENET_MTLS_SUPERADMIN_OVERRIDE": "1",
            "KORENET_SUPERADMIN_MTLS_CERT": kv("bryan-korenet-superadmin-mtls-cert"),
            "KORENET_SUPERADMIN_MTLS_KEY": kv("bryan-korenet-superadmin-mtls-key"),
            # NOTE: CITIBANK_API_BASE_URL intentionally unset — the secret
            # value api.citibank.com does not resolve; connector default
            # api.citi.com is the real CitiConnect gateway.
        },
        "module": "citibank_connector",
        "cls": "CitibankConnector",
        "bic": "CITIUS33",
        "legs": [leg_to_spec(l) for l in citi_legs],
        "citi_approval": {
            "actor": "bryan@korenet.cloud",
            "id": "f314a01a-adb3-4c6f-a232-b939dc5d645a",
            "scope": RUNBOOK,
        },
    },
}

for name, b in bundles.items():
    missing = [k for k, v in b["env"].items() if not v]
    p = OUT / f"bundle_{name}.json"
    p.write_text(json.dumps(b))
    print(f"{name}: legs={len(b['legs'])} env_missing={missing} -> {p}")
