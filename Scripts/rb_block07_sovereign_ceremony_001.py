#!/usr/bin/env python3
"""Block 07 sovereign ceremony runbook.

RB-BLOCK07-SOVEREIGN-CEREMONY-001 — arms and executes the sovereign anchor
ceremony on a fresh KoreChain: SARB attestation, Investec nostro attestation
and the M1 genesis burn, all inside the canonical window [7, 14].

Timing is the entire constraint. This runbook fail-closes unless the chain is
below block 7 when it starts — at 5s blocks the window is ~40 seconds, so the
monetary layer MUST already be on-chain (predeployed or deployed in blocks
1-6) before this runs. A chain already at or past block 7 cannot produce a
canonical Block 07 and this script refuses to try.

On success the sealed pack is loaded and an AWAITING_SIGNATURE envelope is
emitted with one signing request per declared authority (primary signer +
optional sovereign co-signer). Signing happens outside this runbook; the
resulting envelope is verified by RB-BLOCK07-CANONICAL-VERIFY-001.

movesMoney: true — the M1 burn is a permanent, irreversible token destruction.
"""
import base64
import hashlib
import json
import os
import re
import sys
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

RUNBOOK_ID = "RB-BLOCK07-SOVEREIGN-CEREMONY-001"
REQUESTED_ACTION = "SEAL_BLOCK07_SOVEREIGN_GENESIS"
DISABLE_ENV = "RUNBOOK_DISABLE_BLOCK07_CEREMONY"
ANCHOR_BLOCK = 7
ANCHOR_WINDOW_END = 14
_HEX_ADDR = re.compile(r"^0x[0-9a-fA-F]{40}$")


def fail(message: str) -> None:
    print(json.dumps({"status": "FAILED", "error": message}), file=sys.stderr)
    raise SystemExit(2)


def rpc(url: str, method: str, params: list):
    body = json.dumps(
        {"jsonrpc": "2.0", "id": 1, "method": method, "params": params}
    ).encode("utf-8")
    request = urllib.request.Request(
        url, data=body, headers={"Content-Type": "application/json"}
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        payload = json.loads(response.read().decode("utf-8"))
    if "error" in payload:
        raise RuntimeError(f"{method}: {payload['error']}")
    return payload.get("result")


def _authority(value, label: str):
    if value is None:
        return None
    if not isinstance(value, dict):
        fail(f"{label} must be an object")
    required = ("keyId", "vaultRef")
    if any(not isinstance(value.get(k), str) or not value[k].strip() for k in required):
        fail(f"{label} requires keyId and vaultRef")
    algorithm = value.get("algorithm", "RS256")
    if algorithm not in ("RS256", "ES256"):
        fail(f"{label} algorithm must be RS256 or ES256")
    return value


def main() -> None:
    if os.environ.get(DISABLE_ENV) == "true":
        fail(f"runbook is disabled by {DISABLE_ENV}")

    parameters = json.loads(os.environ.get("KORENET_RUNBOOK_PARAMETERS", "{}"))
    intent = parameters.get("executionIntentObject") or {}
    expected_intent = {
        "runbookId": RUNBOOK_ID,
        "requestedAction": REQUESTED_ACTION,
        "movesMoney": True,
    }
    if any(intent.get(key) != value for key, value in expected_intent.items()):
        fail("executionIntentObject mismatch")

    rpc_url = os.environ.get("KORECHAIN_RPC_URL", "").strip()
    if not rpc_url:
        fail("KORECHAIN_RPC_URL is not configured")

    expected_chain_id = parameters.get("expectedChainId", 7777)
    signer = _authority(parameters.get("signer"), "signer")
    cosigner = _authority(parameters.get("cosigner"), "cosigner")
    if signer is None:
        fail("signer authority is required — an unsigned seal cannot verify")
    if cosigner is not None and cosigner["keyId"] == signer["keyId"]:
        fail("signer and cosigner must be distinct authorities")
    execute = parameters.get("execute") is True

    # ── Preflight: run for dry-run and execute alike ────────────────────────
    chain_id = int(rpc(rpc_url, "eth_chainId", []), 16)
    if chain_id != expected_chain_id:
        fail(f"chainId {chain_id} != expected {expected_chain_id} — wrong chain")
    block_number = int(rpc(rpc_url, "eth_blockNumber", []), 16)
    if block_number >= ANCHOR_BLOCK:
        fail(
            f"chain is already at block {block_number}; the sovereign window "
            f"[{ANCHOR_BLOCK},{ANCHOR_WINDOW_END}] is opening or missed — "
            "canonical Block 07 is unreachable on this chain"
        )

    m1_address = (
        parameters.get("m1Address") or os.environ.get("KORECHAIN_M1_ADDRESS", "")
    ).strip()
    if not _HEX_ADDR.fullmatch(m1_address):
        fail("KORECHAIN_M1_ADDRESS is required — no monetary layer, no ceremony")
    code = rpc(rpc_url, "eth_getCode", [m1_address, "latest"])
    if not isinstance(code, str) or code in ("0x", "0x0"):
        fail(f"no contract code at M1 address {m1_address}")
    decimals_raw = rpc(
        rpc_url,
        "eth_call",
        [{"to": m1_address, "data": "0x313ce567"}, "latest"],
    )
    decimals = int(decimals_raw, 16)
    if decimals < 0 or decimals > 36:
        fail(f"implausible M1 token decimals: {decimals}")

    if not os.environ.get("KORECHAIN_DEPLOYER_KEY", "").strip():
        fail("KORECHAIN_DEPLOYER_KEY is not configured")
    if not (
        os.environ.get("BLOCK07_M1_BURN_TOKENS", "").strip()
        or os.environ.get("BLOCK07_M1_BURN_BASE_UNITS", "").strip()
    ):
        fail(
            "no burn quantity configured — set BLOCK07_M1_BURN_TOKENS or "
            "BLOCK07_M1_BURN_BASE_UNITS"
        )

    preflight = {
        "runbookId": RUNBOOK_ID,
        "correlationId": os.environ.get("KORENET_CORRELATION_ID", ""),
        "chainId": chain_id,
        "blockNumber": block_number,
        "anchorWindow": [ANCHOR_BLOCK, ANCHOR_WINDOW_END],
        "m1Address": m1_address,
        "m1Decimals": decimals,
        "signerKeyId": signer["keyId"],
        "cosignerKeyId": (cosigner or {}).get("keyId"),
    }

    if not execute:
        preflight["mode"] = "DRY_RUN"
        preflight["note"] = (
            "preflight passed; execute=true arms the ceremony — the "
            "orchestrator waits for block 7 then fires all three legs"
        )
        print(json.dumps(preflight, sort_keys=True))
        return

    from korenet_infrastructure.genesis.block07_canonical import (
        SignerAuthority,
        seal_signing_bytes,
    )
    from korenet_infrastructure.genesis.block07_sovereign_genesis_orchestrator import (
        Block07GenesisError,
        Block07SovereignGenesisOrchestrator,
    )

    try:
        payload = Block07SovereignGenesisOrchestrator().execute()
    except Block07GenesisError as exc:
        fail(f"orchestrator failed closed: {exc}")

    pack_path = payload.get("evidence_file") or payload.get("evidenceFile")
    envelope = None
    if pack_path and Path(pack_path).is_file():
        envelope = json.loads(Path(pack_path).read_text(encoding="utf-8"))
    else:
        # seal_phase naming is digest-addressed; find the newest pack.
        root = Path(
            parameters.get("evidenceDir")
            or os.environ.get("KORENET_EVIDENCE_DIR", "deployments/sovereign_evidence")
        )
        candidates = sorted(
            root.glob("block07-sovereign-genesis-*.json"),
            key=lambda p: p.stat().st_mtime,
        )
        if candidates:
            pack_path = str(candidates[-1])
            envelope = json.loads(candidates[-1].read_text(encoding="utf-8"))
    if not isinstance(envelope, dict):
        fail("sealed evidence pack not found after orchestrator run")

    # Provenance gate — an attestation leg asserting a third-party institution
    # is only valid if the tx signer is a registered counterparty key, never a
    # KoreNet-controlled address. Self-asserted "attestations" fail the seal.
    from Scripts.verify_attestation_provenance import evaluate as _prov_check
    prov = _prov_check(envelope, envelope.get("evidence", {}).get("deployer_address"))
    if prov["overall"] != "PASS":
        fail(
            "provenance gate FAILED — attestation legs are self-asserted by a "
            "KoreNet-controlled key, not counterparty-signed: "
            + json.dumps([l["leg"] for l in prov["legs"]])
        )

    authorities = []
    for spec in (signer, cosigner):
        if spec is None:
            continue
        cert_path = spec.get("certificatePath")
        authorities.append(
            (
                SignerAuthority(
                    key_id=spec["keyId"],
                    key_vault_ref=spec["vaultRef"],
                    algorithm=spec.get("algorithm", "RS256"),
                    certificate_thumbprint=spec.get("thumbprint"),
                    certificate_pem=(
                        Path(cert_path).read_bytes() if cert_path else None
                    ),
                ),
                spec,
            )
        )

    envelope = dict(envelope)
    envelope["signer_key_id"] = signer["keyId"]
    if signer.get("thumbprint"):
        envelope["signer_certificate_thumbprint"] = signer["thumbprint"]
    envelope["sovereign_signature_algorithm"] = signer.get("algorithm", "RS256")
    if cosigner is not None:
        envelope["cosigner_key_id"] = cosigner["keyId"]
        if cosigner.get("thumbprint"):
            envelope["cosigner_certificate_thumbprint"] = cosigner["thumbprint"]
        envelope["cosigner_signature_algorithm"] = cosigner.get(
            "algorithm", "RS256"
        )

    signing_requests = []
    for authority, spec in authorities:
        request_bytes = seal_signing_bytes(envelope, authority)
        signing_requests.append(
            {
                "algorithm": authority.algorithm,
                "keyId": authority.key_vault_ref,
                "signerKeyId": authority.key_id,
                "payloadBase64": base64.b64encode(request_bytes).decode("ascii"),
                "digestBase64": base64.b64encode(
                    hashlib.sha256(request_bytes).digest()
                ).decode("ascii"),
                "signatureDestination": (
                    "cosigner_signature_base64"
                    if spec is cosigner
                    else "sovereign_signature_base64"
                ),
            }
        )

    print(
        json.dumps(
            {
                "runbookId": RUNBOOK_ID,
                "correlationId": os.environ.get("KORENET_CORRELATION_ID", ""),
                "status": "AWAITING_SIGNATURE",
                "ceremonyStatus": payload.get("status"),
                "evidencePack": pack_path,
                "canonicalCommitment": payload.get("canonical_commitment"),
                "anchorBlock": payload.get("anchor_block"),
                "previousBlockHash": payload.get("previous_block_hash"),
                "executionAuthorized": False,
                "canonical": False,
                "signingRequests": signing_requests,
                "envelope": envelope,
            },
            sort_keys=True,
            allow_nan=False,
        )
    )


if __name__ == "__main__":
    main()
