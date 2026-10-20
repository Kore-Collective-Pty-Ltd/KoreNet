#!/usr/bin/env python3
"""RB-RESERVE-ATTESTATION-001: governed ReserveAttestationRegistry registration.

DRY-RUN by default. With parameters.execute=true it applies the hash-bound Job
manifest (config/blockchain/reserve-attestation-job-manifest.json) which runs
register-reserve-attestations.js in korechain-mainnet: grants ATTESTOR_ROLE to
the monetary admin (if absent) and registers each attestation in
config/blockchain/reserve-attestations.v1.json.

Both the attestation set and the job manifest are hash-bound by parameters; any
byte drift fails closed before kubectl is invoked. Each entry's evidenceHash is
re-verified against the on-disk pack sha256, and post-execution state is
re-verified by eth_call (each attestation Active with exact fields, and
totalActiveValueUsd6 == declared total). Evidence lands under
KORENET_SOVEREIGN_EVIDENCE_DIR.

Contract: KORENET_RUNBOOK_ID / KORENET_CONFIRMATION_PHRASE /
KORENET_CORRELATION_ID / KORENET_RUNBOOK_PARAMETERS env (dispatchSimplePythonRunbook).
"""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

RUNBOOK_ID = "RB-RESERVE-ATTESTATION-001"
EXPECTED_PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
REPO_ROOT = Path(os.environ.get("REPO_ROOT", Path(__file__).resolve().parents[1]))
SET_PATH = REPO_ROOT / "config" / "blockchain" / "reserve-attestations.v1.json"
MANIFEST_PATH = REPO_ROOT / "config" / "blockchain" / "reserve-attestation-job-manifest.json"
EVIDENCE_DIR = Path(
    os.environ.get("KORENET_SOVEREIGN_EVIDENCE_DIR", REPO_ROOT / "deployments" / "sovereign_evidence")
)
NAMESPACE = "korechain-mainnet"
JOB_NAME = "reserve-attestation-register"
EVIDENCE_CM = "estate-deploy-evidence"
REGISTRY = "0x05c632E2693038B8f2D659E0FFb4547717dAC8bD"
RPC_DEFAULT = "https://rpc.korenet.cloud"
ATTESTOR_ROLE = "a7e0cd0f2772b23ee4c329892293a6bd99d48c306b094d6d008c9a8bb8b731e4"
ALLOWED_PARAMS = {
    "attestationSetSha256",
    "jobManifestSha256",
    "rpcUrl",
    "execute",
    "timeoutSeconds",
    "executionIntentObject",
}

# eth_call selectors (keccak256, precomputed — ReserveAttestationRegistry ABI)
SEL_GET_ATTESTATION = "a3112a64"  # getAttestation(bytes32)
SEL_TOTAL_ACTIVE = "a41a1e66"  # totalActiveValueUsd6()
SEL_ATTEST_COUNT = "a15b9321"  # attestationCount()
SEL_HAS_ROLE = "91d14854"  # hasRole(bytes32,address)

STATE_NAMES = {0: "None", 1: "Active", 2: "Expired", 3: "Revoked", 4: "Slashed"}


def emit(status: str, correlation_id: str, reason: str, **extra: object) -> None:
    print(
        json.dumps(
            {
                "eventType": "reserve.attestation.register",
                "timestampUtc": datetime.now(timezone.utc).isoformat(),
                "runbookId": RUNBOOK_ID,
                "correlationId": correlation_id,
                "causationId": correlation_id,
                "status": status,
                "reason": reason,
                "movesMoney": False,
                "mutatesChainState": True,
                **extra,
            },
            indent=2,
        )
    )


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def rpc_call(rpc: str, method: str, params: list) -> object:
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
    req = urllib.request.Request(rpc, data=body, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as res:
        out = json.loads(res.read())
    if "error" in out:
        raise RuntimeError(f"RPC error: {out['error']}")
    return out["result"]


def eth_call(rpc: str, to: str, data: str) -> str:
    return rpc_call(rpc, "eth_call", [{"to": to, "data": data}, "latest"])


def call_uint(rpc: str, selector: str) -> int:
    return int(eth_call(rpc, REGISTRY, "0x" + selector), 16)


def get_attestation(rpc: str, attestation_id: str) -> dict:
    data = "0x" + SEL_GET_ATTESTATION + attestation_id.lower().removeprefix("0x")
    raw = eth_call(rpc, REGISTRY, data).removeprefix("0x")
    if len(raw) < 512:
        raise RuntimeError(f"short getAttestation result ({len(raw)} nibbles)")
    words = [raw[i * 64 : (i + 1) * 64] for i in range(8)]
    return {
        "kind": int(words[1], 16),
        "valueUsd6": int(words[2], 16),
        "expiresAt": int(words[4], 16),
        "attestor": "0x" + words[5][-40:],
        "evidenceHash": "0x" + words[6],
        "state": int(words[7], 16),
    }


def has_attestor_role(rpc: str, address: str) -> bool:
    data = "0x" + SEL_HAS_ROLE + ATTESTOR_ROLE + address.lower().removeprefix("0x").rjust(64, "0")
    return int(eth_call(rpc, REGISTRY, data), 16) == 1


def run(args: list[str], timeout: int = 900) -> subprocess.CompletedProcess[str]:
    return subprocess.run(args, capture_output=True, text=True, timeout=timeout)


def validate_set(expected_sha: str) -> tuple[dict | None, str | None, dict | None]:
    """Returns (aset, error, detail)."""
    if not SET_PATH.exists():
        return None, f"attestation set missing: {SET_PATH}", None
    actual = sha256(SET_PATH)
    if actual != expected_sha:
        return None, "attestation set sha256 mismatch", {"expected": expected_sha, "actual": actual}
    aset = json.loads(SET_PATH.read_text(encoding="utf-8"))
    entries = aset.get("entries", [])
    if not entries:
        return None, "attestation set has no entries", None
    ids: set[str] = set()
    now = int(time.time())
    for e in entries:
        aid, eh = e["attestationId"].lower(), e["evidenceHash"].lower()
        for field, val in (("attestationId", aid), ("evidenceHash", eh)):
            if not (val.startswith("0x") and len(val) == 66):
                return None, f"bad {field}: {val}", None
        if aid in ids:
            return None, f"duplicate attestationId {aid}", None
        ids.add(aid)
        expected_id = "0x" + hashlib.sha256(
            ("KORENET-RESERVE-ATTESTATION-V1:" + e["slug"]).encode()
        ).hexdigest()
        if expected_id != aid:
            return None, f"attestationId does not match scheme for slug {e['slug']}", None
        if not (0 <= int(e["kindIndex"]) <= 4):
            return None, f"bad kindIndex {e['kindIndex']}", None
        if int(e["valueUsd6"]) <= 0:
            return None, f"non-positive valueUsd6 for {e['slug']}", None
        if int(e["expiresAt"]) <= now:
            return None, f"expiresAt already past for {e['slug']}", None
        pack_path = REPO_ROOT / e["evidencePack"]
        if not pack_path.exists():
            return None, f"evidence pack missing: {pack_path}", None
        actual_pack = sha256(pack_path)
        if actual_pack != eh[2:]:
            return None, f"evidenceHash mismatch for {e['slug']}", {
                "expected": eh[2:],
                "actual": actual_pack,
            }
    return aset, None, None


def load_manifest(expected_sha: str) -> tuple[dict | None, str | None, dict | None]:
    if not MANIFEST_PATH.exists():
        return None, f"job manifest missing: {MANIFEST_PATH}", None
    actual = sha256(MANIFEST_PATH)
    if actual != expected_sha:
        return None, "job manifest sha256 mismatch", {"expected": expected_sha, "actual": actual}
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    job = next((i for i in manifest.get("items", []) if i.get("kind") == "Job"), None)
    if not job:
        return None, "manifest contains no Job", None
    cm = next((i for i in manifest.get("items", []) if i.get("kind") == "ConfigMap"), None)
    if not cm or "register-reserve-attestations.js" not in cm.get("data", {}):
        return None, "manifest script ConfigMap missing register-reserve-attestations.js", None
    env = {
        e["name"]: e.get("value", "")
        for e in job["spec"]["template"]["spec"]["containers"][0]["env"]
        if "value" in e
    }
    if env.get("REGISTRY_ADDRESS", "").lower() != REGISTRY.lower():
        return None, "manifest REGISTRY_ADDRESS mismatch", {"actual": env.get("REGISTRY_ADDRESS")}
    if env.get("EXPECTED_TOTAL_USD6") is None:
        return None, "manifest EXPECTED_TOTAL_USD6 missing", None
    return manifest, None, None


def onchain_plan(rpc: str, aset: dict) -> tuple[dict | None, str | None]:
    attestor = aset["attestorAddress"]
    try:
        role = has_attestor_role(rpc, attestor)
        total_active = call_uint(rpc, SEL_TOTAL_ACTIVE)
        count = call_uint(rpc, SEL_ATTEST_COUNT)
    except Exception as exc:  # noqa: BLE001 - fail closed on RPC failure
        return None, f"RPC read failed: {exc}"
    states = []
    for e in aset["entries"]:
        a = get_attestation(rpc, e["attestationId"])
        st = a["state"]
        match = (
            st == 1
            and a["kind"] == int(e["kindIndex"])
            and a["valueUsd6"] == int(e["valueUsd6"])
            and a["expiresAt"] == int(e["expiresAt"])
            and a["evidenceHash"].lower() == e["evidenceHash"].lower()
        )
        if st == 1 and not match:
            return None, f"on-chain attestation conflicts with set for {e['slug']}"
        if st in (2, 3, 4):
            return None, (
                f"attestation {e['slug']} in terminal state {STATE_NAMES[st]} — id cannot be reused"
            )
        states.append({"slug": e["slug"], "onChainState": STATE_NAMES[st]})
    return {
        "attestorHasRole": role,
        "totalActiveValueUsd6": str(total_active),
        "attestationCount": count,
        "entryStates": states,
    }, None


def kubectl(args: list[str], timeout: int = 900) -> subprocess.CompletedProcess[str]:
    return run(["kubectl", *args], timeout=timeout)


def execute(aset: dict, rpc: str, timeout_s: int) -> tuple[dict | None, str | None, dict | None]:
    applied = kubectl(["apply", "-f", str(MANIFEST_PATH)])
    if applied.returncode != 0:
        return None, "kubectl apply failed", {"stderr": applied.stderr[-1500:]}

    deadline = time.time() + timeout_s
    done = False
    while time.time() < deadline:
        get = kubectl(["get", "job", JOB_NAME, "-n", NAMESPACE, "-o", "json"], timeout=60)
        if get.returncode == 0:
            conds = json.loads(get.stdout).get("status", {}).get("conditions", [])
            for c in conds:
                if c.get("type") == "Complete" and c.get("status") == "True":
                    done = True
                if c.get("type") == "Failed" and c.get("status") == "True":
                    logs = kubectl(
                        ["logs", f"job/{JOB_NAME}", "-n", NAMESPACE, "--tail=60"], timeout=60
                    )
                    return None, "attestation job Failed", {"logs": logs.stdout[-2000:]}
            if done:
                break
        time.sleep(5)
    if not done:
        return None, f"job did not complete within {timeout_s}s", None

    logs = kubectl(["logs", f"job/{JOB_NAME}", "-n", NAMESPACE, "--tail=200"], timeout=60)
    tail = logs.stdout
    status_line = next(
        (ln for ln in reversed(tail.splitlines()) if '"status"' in ln and "ATTESTATIONS" in ln), ""
    )
    if "ATTESTATIONS_REGISTERED" not in status_line:
        return None, "job completed without ATTESTATIONS_REGISTERED status", {"tail": tail[-2000:]}

    cm = kubectl(["get", "configmap", EVIDENCE_CM, "-n", NAMESPACE, "-o", "json"], timeout=60)
    evidence_written = False
    if cm.returncode == 0:
        data = json.loads(cm.stdout).get("data", {})
        evidence_written = "reserveAttestationEvidence" in data

    plan_after, perr = onchain_plan(rpc, aset)
    if perr:
        return None, f"post-verify failed: {perr}", None
    expected_total = int(aset["totals"]["totalValueUsd6"])
    if int(plan_after["totalActiveValueUsd6"]) != expected_total:
        return None, "post-run totalActiveValueUsd6 mismatch", {
            "expected": str(expected_total),
            "actual": plan_after["totalActiveValueUsd6"],
        }
    if any(s["onChainState"] != "Active" for s in plan_after["entryStates"]):
        return None, "post-run: not all attestations Active", {"states": plan_after["entryStates"]}

    return {
        "job": f"{NAMESPACE}/{JOB_NAME}",
        "jobStatusLine": status_line,
        "evidenceConfigMapWritten": evidence_written,
        "postState": plan_after,
    }, None, None


def main() -> int:
    correlation_id = os.environ.get("KORENET_CORRELATION_ID", "")
    if os.environ.get("KORENET_RUNBOOK_ID") != RUNBOOK_ID:
        emit("REJECTED", correlation_id, "Runbook ID mismatch")
        return 2
    if os.environ.get("KORENET_CONFIRMATION_PHRASE") != EXPECTED_PHRASE:
        emit("REJECTED", correlation_id, "Confirmation phrase mismatch")
        return 3
    try:
        params = json.loads(os.environ.get("KORENET_RUNBOOK_PARAMETERS", "{}"))
    except json.JSONDecodeError as exc:
        emit("REJECTED", correlation_id, f"Invalid parameters JSON: {exc}")
        return 4

    unknown = set(params) - ALLOWED_PARAMS
    if unknown:
        emit("REJECTED", correlation_id, f"Unsupported parameters: {sorted(unknown)}")
        return 5

    intent = params.get("executionIntentObject") or {}
    if intent.get("requestedAction") != "REGISTER_RESERVE_ATTESTATIONS":
        emit("REJECTED", correlation_id, "executionIntentObject.requestedAction must be REGISTER_RESERVE_ATTESTATIONS")
        return 6
    if intent.get("movesMoney") is not False:
        emit("REJECTED", correlation_id, "executionIntentObject.movesMoney must be false")
        return 6
    if intent.get("mutatesChainState") is not True:
        emit("REJECTED", correlation_id, "executionIntentObject.mutatesChainState must be true")
        return 6

    set_sha = params.get("attestationSetSha256")
    manifest_sha = params.get("jobManifestSha256")
    for name, val in (("attestationSetSha256", set_sha), ("jobManifestSha256", manifest_sha)):
        if not isinstance(val, str) or len(val) != 64 or any(c not in "0123456789abcdef" for c in val):
            emit("REJECTED", correlation_id, f"{name} must be a lowercase sha256 hex", value=val)
            return 7

    execute_flag = params.get("execute") is True
    timeout_s = int(params.get("timeoutSeconds") or 600)
    rpc = params.get("rpcUrl") or os.environ.get("KORECHAIN_RPC_URL", RPC_DEFAULT)

    aset, err, detail = validate_set(set_sha)
    if err:
        emit("FAILED", correlation_id, err, **(detail or {}))
        return 8
    manifest, err, detail = load_manifest(manifest_sha)
    if err:
        emit("FAILED", correlation_id, err, **(detail or {}))
        return 9
    if manifest and manifest["items"][1]["spec"]["template"]["spec"]["containers"][0]:
        env = {
            e["name"]: e.get("value")
            for e in manifest["items"][1]["spec"]["template"]["spec"]["containers"][0]["env"]
            if "value" in e
        }
        if env.get("EXPECTED_TOTAL_USD6") != aset["totals"]["totalValueUsd6"]:
            emit("FAILED", correlation_id, "manifest EXPECTED_TOTAL_USD6 != attestation set total")
            return 10

    plan, perr = onchain_plan(rpc, aset)
    if perr:
        emit("FAILED", correlation_id, perr)
        return 11
    expected_total = int(aset["totals"]["totalValueUsd6"])

    if not execute_flag:
        emit(
            "DRY_RUN_COMPLETE",
            correlation_id,
            "attestation set verified against hash-bound files and on-chain state; nothing sent",
            expectedTotalValueUsd6=str(expected_total),
            plan=plan,
        )
        return 0

    result, err, detail = execute(aset, rpc, timeout_s)
    if err:
        emit("FAILED", correlation_id, err, **(detail or {}))
        return 12

    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
    evidence_path = EVIDENCE_DIR / f"reserve-attestation-register-{correlation_id}.json"
    evidence = {
        "runbookId": RUNBOOK_ID,
        "correlationId": correlation_id,
        "executedAt": datetime.now(timezone.utc).isoformat(),
        "attestationSetSha256": set_sha,
        "jobManifestSha256": manifest_sha,
        "registry": REGISTRY,
        "expectedTotalValueUsd6": str(expected_total),
        "result": result,
    }
    evidence_path.write_text(json.dumps(evidence, indent=2) + "\n", encoding="utf-8")
    emit(
        "COMPLETED",
        correlation_id,
        "reserve attestations registered and verified on-chain",
        evidence=str(evidence_path),
        totalActiveValueUsd6=str(expected_total),
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
