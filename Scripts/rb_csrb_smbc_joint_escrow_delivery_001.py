#!/usr/bin/env python3
"""RB-CSRB-SMBC-JOINT-ESCROW-DELIVERY-001.

Delivers the two DISTINCT Imperial Family in Japan / SMBC joint escrows for
CSRB ALLOC-212 and ALLOC-213 onto the SMBC bank-agent-node subledger as
beneficiary blocks/holds. It does not release escrow, does not pay Koichi
Tsuda, and does not dispatch SWIFT/Fedwire/Zengin or claim external bank-core
credit.

Truth boundary: POST /api/v1/bank/block plus ingestor forwarding is KoreNet-side
bank-node subledger visibility evidence only. External SMBC credit remains
unproven until bank-issued evidence arrives.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import uuid
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

sys.path.insert(0, str(Path(__file__).resolve().parent))
import korenet_cluster_keys as keys  # noqa: E402

RUNBOOK_ID = "RB-CSRB-SMBC-JOINT-ESCROW-DELIVERY-001"
CONFIRMATION_PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
REGISTER_PATH = "config/blockchain/csrb-allocation-register.v1.28-amendments.json"
PAIRING_MANIFEST_PATH = "config/usettl/pairing-manifests/smbc.json"
PAIRING_DECLARATION_PATH = "config/vaults/smbc-koichi-joint-escrow-vault-pairing.yaml"
BENEFICIARY_PATH = "config/accounts/beneficiaries/smbc-2265267429-koichi-tsuda.yaml"
EXPECTED_REGISTER_SEAL = "bd9fe24b317b73feb2be8d44a5e6ff6aa31401e33b1bcc61a964ab3d147e3ee7"
EXPECTED_PARENT_SEAL = "ca655dbc5dc9de3c1e3b6cd298c9b276d813a174d9b5d8682f6af28a281f8602"
EXPECTED_PAIRING_ID = "BAP-SMBCJPJT-KORE-TREASURY-JP-001"
EXPECTED_BIC = "SMBCJPJT"
EXPECTED_ACCOUNT = "226-5267429"
EXPECTED_ALLOCATIONS = ("ALLOC-212", "ALLOC-213")
EXPECTED_AMOUNT = "100000000000000"
EXPECTED_CURRENCY = "USD"
DEFAULT_BANK_NODE_BASE = "http://smbc-agent-node.korenet.svc.cluster.local:8080"

EVIDENCE_DIR = Path(os.environ.get(
    "KORENET_SOVEREIGN_EVIDENCE_DIR",
    Path(__file__).resolve().parent.parent / "deployments" / "sovereign_evidence"))


class Gate(RuntimeError):
    pass


def repo_root() -> Path:
    return Path(os.environ.get("REPO_ROOT") or Path(__file__).resolve().parent.parent)


def load_json(rel: str) -> dict:
    path = repo_root() / rel
    if not path.exists():
        raise Gate(f"missing required file: {rel}")
    return json.loads(path.read_text(encoding="utf-8"))


def load_yaml(rel: str) -> dict:
    import yaml
    path = repo_root() / rel
    if not path.exists():
        raise Gate(f"missing required file: {rel}")
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def canonical_hash(doc: dict) -> str:
    payload = deepcopy(doc)
    payload.pop("seal", None)
    canon = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canon.encode()).hexdigest()


def mask_account(account: str) -> str:
    if len(account) < 5:
        return "****"
    prefix = account.split("-", 1)[0] if "-" in account else account[:3]
    return f"{prefix}-****{account[-4:]}"


def sha256_obj(obj: Any) -> str:
    return hashlib.sha256(
        json.dumps(obj, sort_keys=True, separators=(",", ":"), default=str).encode()
    ).hexdigest()


def require(condition: bool, message: str) -> None:
    if not condition:
        raise Gate(message)


def verify_register() -> dict:
    reg = load_json(REGISTER_PATH)
    seal = reg.get("seal") or {}
    require(seal.get("status") == "SEALED", "v1.28 register is not SEALED")
    require(reg.get("amendmentVersion") == "1.28.0", "unexpected v1.28 amendmentVersion")
    require(reg.get("amends") == EXPECTED_PARENT_SEAL, "v1.28 does not amend sealed v1.27")
    actual = canonical_hash(reg)
    require(actual == seal.get("sha256"), "v1.28 register seal hash mismatch")
    require(actual == EXPECTED_REGISTER_SEAL, "v1.28 register is not the owner-sealed Imperial SMBC register")
    require((reg.get("execution") or {}).get("runbookId") == RUNBOOK_ID,
            "v1.28 register is not bound to this runbook")
    by_id = {a.get("id"): a for a in reg.get("allocations", [])}
    require(set(by_id) == set(EXPECTED_ALLOCATIONS), "v1.28 must contain exactly ALLOC-212 and ALLOC-213")
    escrow_ids = []
    for alloc_id in EXPECTED_ALLOCATIONS:
        a = by_id[alloc_id]
        require(a.get("amount") == EXPECTED_AMOUNT, f"{alloc_id} amount mismatch")
        require(a.get("currency") == EXPECTED_CURRENCY, f"{alloc_id} currency mismatch")
        require(a.get("destinationBic") == EXPECTED_BIC, f"{alloc_id} destination BIC mismatch")
        require(a.get("accountBeneficiary") == "Koichi Tsuda", f"{alloc_id} account beneficiary mismatch")
        require(a.get("sovereignBeneficiary") == "Imperial Family in Japan", f"{alloc_id} sovereign beneficiary mismatch")
        require(a.get("beneficiaryAccountMasked") == mask_account(EXPECTED_ACCOUNT),
                f"{alloc_id} beneficiary account mask mismatch")
        require(a.get("status") == "AUTHORIZED_FOR_GOVERNED_ESCROW_DELIVERY",
                f"{alloc_id} is not authorized for governed escrow delivery")
        escrow_ids.append(a.get("jointEscrowVault"))
    require(len(set(escrow_ids)) == 2, "ALLOC-212 and ALLOC-213 must use distinct joint-escrow vaults")
    return reg


def verify_pairing_manifest() -> dict:
    manifest = load_json(PAIRING_MANIFEST_PATH)
    require(manifest.get("pairingId") == EXPECTED_PAIRING_ID, "SMBC pairingId mismatch")
    require(str(manifest.get("revocationState", "")).lower() == "active", "SMBC pairing manifest is not Active")
    require("treasury" in manifest.get("allowedCommunicationScopes", []), "SMBC pairing lacks treasury scope")
    require("INSTRUCTION_INGEST" in manifest.get("allowedOperations", []), "SMBC pairing lacks INSTRUCTION_INGEST")
    require(manifest.get("bankNodeId") == "smbc", "SMBC pairing bankNodeId mismatch")
    expires_at = str(manifest.get("expiresAt") or "")
    require(expires_at > datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
            "SMBC pairing manifest is expired or missing expiresAt")
    return manifest


def verify_pairing_declaration() -> dict:
    declaration = load_yaml(PAIRING_DECLARATION_PATH)
    require(declaration.get("registerRef") == REGISTER_PATH, "pairing declaration registerRef mismatch")
    require(declaration.get("deliveryRunbook", {}).get("runbookId") == RUNBOOK_ID,
            "pairing declaration is not bound to this runbook")
    escrows = declaration.get("jointEscrows") or []
    require(len(escrows) == 2, "pairing declaration must contain exactly two distinct escrows")
    require({e.get("allocationId") for e in escrows} == set(EXPECTED_ALLOCATIONS),
            "pairing declaration allocation ids mismatch")
    require(len({e.get("escrowVaultId") for e in escrows}) == 2,
            "pairing declaration merged distinct escrow vaults — refused")
    require(len({e.get("subledgerId") for e in escrows}) == 2,
            "pairing declaration merged distinct escrow subledgers — refused")
    for escrow in escrows:
        alloc_id = escrow.get("allocationId")
        require(escrow.get("holdId") == f"CSRB-SMBC-ESCROW-{alloc_id}",
                f"pairing declaration holdId mismatch for {alloc_id}")
        require(escrow.get("subledgerId") == f"SUBLEDGER-SMBCJPJT-KOICHI-{alloc_id}-USD",
                f"pairing declaration subledgerId mismatch for {alloc_id}")
        require(escrow.get("amount") == EXPECTED_AMOUNT,
                f"pairing declaration amount mismatch for {alloc_id}")
        require(escrow.get("currency") == EXPECTED_CURRENCY,
                f"pairing declaration currency mismatch for {alloc_id}")
    require(declaration.get("deliveryRunbook", {}).get("forbidden") is not None,
            "pairing declaration missing forbidden actions")
    return declaration


def verify_beneficiary() -> dict:
    ben = load_yaml(BENEFICIARY_PATH)
    account = ben.get("account") or {}
    require(account.get("accountNumber") == EXPECTED_ACCOUNT, "beneficiary account number mismatch")
    require(account.get("bic") == EXPECTED_BIC, "beneficiary BIC mismatch")
    require(account.get("bankName") == "Sumitomo Mitsui Banking Corporation", "beneficiary bank mismatch")
    require((ben.get("accountHolder") or {}).get("fullName") == "Koichi Tsuda", "beneficiary holder mismatch")
    return ben


def parameters() -> dict:
    raw = os.environ.get("KORENET_RUNBOOK_PARAMETERS")
    if not raw:
        return {}
    try:
        value = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise Gate(f"KORENET_RUNBOOK_PARAMETERS is not JSON: {exc}") from exc
    if not isinstance(value, dict):
        raise Gate("KORENET_RUNBOOK_PARAMETERS must be a JSON object")
    return value


def validate_intent(params: dict) -> None:
    intent = params.get("executionIntentObject")
    require(isinstance(intent, dict), "executionIntentObject required")
    require(intent.get("runbookId") == RUNBOOK_ID, "executionIntentObject.runbookId mismatch")
    
    require(intent.get("requestedAction") == "DELIVER_SMBC_JOINT_ESCROWS_TO_BANK_SUBLEDGER",
            "executionIntentObject.requestedAction mismatch")
    require(intent.get("movesMoney") is True, "executionIntentObject.movesMoney must be true")
    require(intent.get("verificationOnly") is False, "executionIntentObject.verificationOnly must be false")
    require(intent.get("executeMode") is True, "executionIntentObject.executeMode must be true")


def validate_phrase() -> None:
    require(os.environ.get("KORENET_CONFIRMATION_PHRASE", "") == CONFIRMATION_PHRASE,
            "confirmation phrase mismatch")


def bank_base(params: dict) -> str:
    value = os.environ.get("SMBC_BANK_NODE_BASE_URL") or DEFAULT_BANK_NODE_BASE
    if not isinstance(value, str) or not value.startswith(("http://", "https://")):
        raise Gate("invalid SMBC bank node base URL")
    return value.rstrip("/")


def http_json(method: str, url: str, body: dict | None = None,
              headers: dict | None = None, timeout: int = 30) -> dict:
    raw = json.dumps(body, separators=(",", ":"), default=str).encode() if body is not None else None
    req = Request(url, data=raw, method=method, headers=headers or {})
    try:
        with urlopen(req, timeout=timeout) as response:
            payload = response.read().decode()
            return {"httpStatus": response.status, "json": json.loads(payload) if payload else {}}
    except HTTPError as exc:
        payload = exc.read().decode(errors="replace")
        try:
            body_json = json.loads(payload) if payload else {}
        except json.JSONDecodeError:
            body_json = {"raw": payload[:500]}
        return {"httpStatus": exc.code, "json": body_json}
    except (URLError, TimeoutError, OSError) as exc:
        raise Gate(f"SMBC bank-node request failed {method} {url}: {type(exc).__name__}: {exc}") from exc


def auth_and_pairing_headers(body: dict, correlation_id: str) -> dict:
    hdrs = {
        "Content-Type": "application/json",
        "X-Correlation-Id": correlation_id,
        "X-KoreNet-Pairing-Id": EXPECTED_PAIRING_ID,
        "X-KoreNet-Message-Class": "TREASURY",
    }
    try:
        hdrs["Authorization"] = "Bearer " + keys.mint_jwt(
            sub="rb-csrb-smbc-joint-escrow-delivery",
            scope="settlement:execute vaults:write transfers:write")
        hdrs.update(keys.lick_headers(body))
    except Exception as exc:
        raise Gate(
            "required JWT/LICK signing material unresolved — refusing unsigned escrow delivery"
        ) from exc
    hdrs["X-KoreNet-Auth-Posture"] = "JWT+LICK"
    return hdrs


def check_node_health(base: str, correlation_id: str) -> dict:
    result = http_json("GET", f"{base}/health", headers={"X-Correlation-Id": correlation_id}, timeout=15)
    if result["httpStatus"] != 200:
        raise Gate(f"SMBC bank-node /health returned HTTP {result['httpStatus']}")
    data = result["json"]
    bic = str(data.get("bic") or data.get("bankBic") or "").upper()
    if bic and bic != EXPECTED_BIC:
        raise Gate(f"SMBC bank-node BIC mismatch: {bic}")
    return data


def build_hold_payload(alloc: dict, correlation_id: str) -> dict:
    alloc_id = alloc["id"]
    return {
        "holdId": f"CSRB-SMBC-ESCROW-{alloc_id}",
        "account": alloc["jointEscrowSubledger"],
        "amount": alloc["amount"],
        "currency": alloc["currency"],
        "inFavourOf": f"Imperial Family in Japan / Koichi Tsuda / SMBC {mask_account(EXPECTED_ACCOUNT)}",
        "purpose": (
            f"KoreNet + SMBC distinct joint escrow delivery for {alloc_id}; "
            f"escrow vault {alloc['jointEscrowVault']}; "
            "Imperial Family in Japan sovereign perpetual grant vault retargeted "
            "from BOJ custodial corridor to SMBC. Escrow hold only — no beneficiary payout."
        ),
        "paymentReference": f"CSRB-{alloc_id}-JOINT-ESCROW-SMBC-KOICHI",
        "correlationId": correlation_id,
    }


def validate_hold_response(result: dict, payload: dict) -> dict:
    status = result["httpStatus"]
    if status not in (200, 201):
        raise Gate(f"SMBC bank-node block rejected HTTP {status}: {json.dumps(result['json'], sort_keys=True)[:500]}")
    hold = (result["json"] or {}).get("hold") or {}
    for key in ("holdId", "account", "amount", "currency", "inFavourOf"):
        if str(hold.get(key) or "") != str(payload.get(key) or ""):
            raise Gate(f"SMBC bank-node returned conflicting hold field {key}")
    if hold.get("status") != "ACTIVE":
        raise Gate(f"SMBC bank-node hold is not ACTIVE: {hold.get('status')}")
    if hold.get("evidenceForwarded") is not True:
        raise Gate("SMBC bank-node hold lacks evidenceForwarded=true")
    return hold


def verify_readback(base: str, correlation_id: str, expected_hold_ids: set[str]) -> dict:
    result = http_json("GET", f"{base}/api/v1/bank/blocks",
                       headers={"X-Correlation-Id": correlation_id}, timeout=20)
    if result["httpStatus"] != 200:
        raise Gate(f"SMBC bank-node blocks readback returned HTTP {result['httpStatus']}")
    blocks = result["json"].get("blocks") or []
    active = {b.get("holdId") for b in blocks if b.get("status") == "ACTIVE"}
    missing = sorted(expected_hold_ids - active)
    if missing:
        raise Gate(f"SMBC bank-node readback missing ACTIVE escrow holds: {missing}")
    return {"count": len(blocks), "activeEscrowHoldIds": sorted(expected_hold_ids)}


def evidence_write(run_id: str, doc: dict) -> str:
    out_dir = EVIDENCE_DIR / run_id
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / "smbc_joint_escrow_delivery.json"
    path.write_text(json.dumps(doc, indent=2, sort_keys=True, default=str) + "\n", encoding="utf-8")
    return str(path)


def public_hold_view(hold: dict) -> dict:
    view = dict(hold)
    if view.get("inFavourOf"):
        view["inFavourOf"] = view["inFavourOf"].replace(EXPECTED_ACCOUNT, mask_account(EXPECTED_ACCOUNT))
    return view


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--execute", action="store_true")
    parser.add_argument("--correlation-id", default=None)
    parser.add_argument("--phrase", "--confirmation-phrase", dest="phrase", default=None)
    args = parser.parse_args()
    correlation_id = args.correlation_id or os.environ.get("KORENET_CORRELATION_ID") or str(uuid.uuid4())
    run_id = f"{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}-{correlation_id}"

    try:
        params = parameters()
        execute = bool(args.execute or params.get("execute") is True)
        register = verify_register()
        pairing_manifest = verify_pairing_manifest()
        verify_pairing_declaration()
        beneficiary = verify_beneficiary()
        allocations = sorted(register["allocations"], key=lambda a: a["id"])
        payloads = [build_hold_payload(a, correlation_id) for a in allocations]
        base = bank_base(params)

        plan = {
            "runbookId": RUNBOOK_ID,
            "correlationId": correlation_id,
            "mode": "EXECUTE" if execute else "DRY_RUN",
            "register": {
                "path": REGISTER_PATH,
                "version": register["amendmentVersion"],
                "sealSha256": register["seal"]["sha256"],
                "amends": register["amends"],
            },
            "pairing": {
                "pairingId": pairing_manifest["pairingId"],
                "revocationState": pairing_manifest.get("revocationState"),
                "truthScope": "KoreNet-side SMBC bank-node subledger visibility only; not external SMBC core-bank credit",
            },
            "escrows": [
                {
                    "allocationId": a["id"],
                    "amount": a["amount"],
                    "currency": a["currency"],
                    "jointEscrowVault": a["jointEscrowVault"],
                    "jointEscrowSubledger": a["jointEscrowSubledger"],
                    "holdId": p["holdId"],
                    "paymentReference": p["paymentReference"],
                    "payloadSha256": sha256_obj(p),
                }
                for a, p in zip(allocations, payloads)
            ],
            "beneficiary": {
                "sovereignBeneficiary": "Imperial Family in Japan",
                "accountBeneficiary": "Koichi Tsuda",
                "accountMasked": mask_account(EXPECTED_ACCOUNT),
                "bank": "Sumitomo Mitsui Banking Corporation",
                "bic": EXPECTED_BIC,
                "verificationStatus": beneficiary.get("status"),
            },
            "distinctEscrows": True,
            "beneficiaryPayoutIncluded": False,
            "usd1tTrancheIncluded": False,
            "noExternalBankCreditAssertion": True,
            "bankNodeBaseUrl": base,
        }

        if args.phrase:
            os.environ["KORENET_CONFIRMATION_PHRASE"] = args.phrase
        if not execute:
            print(json.dumps({"status": "DRY_RUN", "plan": plan}, indent=2, sort_keys=True))
            return 0

        validate_intent(params)
        validate_phrase()
        health = check_node_health(base, correlation_id)
        delivered = []
        responses = []
        expected_hold_ids = {p["holdId"] for p in payloads}
        for payload in payloads:
            headers = auth_and_pairing_headers(payload, correlation_id)
            result = http_json("POST", f"{base}/api/v1/bank/block", body=payload,
                               headers=headers, timeout=45)
            hold = validate_hold_response(result, payload)
            delivered.append(public_hold_view(hold))
            responses.append({
                "holdId": payload["holdId"],
                "httpStatus": result["httpStatus"],
                "existing": bool(result["json"].get("existing")),
                "forwarded": bool(result["json"].get("forwarded")),
                "authPosture": headers.get("X-KoreNet-Auth-Posture"),
            })

        readback = verify_readback(base, correlation_id, expected_hold_ids)
        evidence = {
            "status": "COMPLETED",
            "completedAt": datetime.now(timezone.utc).isoformat(),
            "plan": plan,
            "nodeHealth": health,
            "deliveredHolds": delivered,
            "responses": responses,
            "readback": readback,
            "truth": {
                "evidenceClass": "NODE_SIDE_SUBLEDGER_VISIBILITY",
                "notExternalBankCredit": True,
                "notBeneficiaryPayout": True,
                "externalCreditRequires": "bank-issued SMBC core credit confirmation",
            },
        }
        evidence["evidenceSha256"] = sha256_obj(evidence)
        path = evidence_write(run_id, evidence)
        evidence["evidencePath"] = path
        print(json.dumps({"status": "COMPLETED", "evidencePath": path, "result": evidence},
                         indent=2, sort_keys=True))
        return 0
    except Gate as exc:
        print(json.dumps({
            "status": "GATE_REFUSED",
            "runbookId": RUNBOOK_ID,
            "correlationId": correlation_id,
            "error": str(exc),
            "noEscrowDeliveryAsserted": True,
        }, indent=2, sort_keys=True), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
