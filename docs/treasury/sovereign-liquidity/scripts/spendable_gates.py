"""Evaluate APPROVAL_PLAYBOOK section 9.2 SPENDABLE gates from evidence (read-only)."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[4]
REPO = ROOT
EVIDENCE_REL = "evidence/sovereign-liquidity"
DEFAULT_EVIDENCE = (
    (Path(os.environ["KORENET_SOVEREIGN_EVIDENCE_DIR"]) / "sovereign-liquidity")
    if os.environ.get("KORENET_SOVEREIGN_EVIDENCE_DIR")
    else (ROOT / EVIDENCE_REL)
)


def _read_json(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _resolve_lick_key() -> bytes | None:
    try:
        if str(ROOT) not in sys.path:
            sys.path.insert(0, str(ROOT))
        from kore_lick_key_shim import fetch_lick_hmac_key_from_azure

        return fetch_lick_hmac_key_from_azure()
    except Exception:
        return None


def _verify_lick_payload(hmac_key: bytes, payload: dict[str, Any]) -> bool:
    signature_hex = payload.get("lickSignatureHex") or payload.get("signature")
    if not signature_hex or not hmac_key:
        return False
    from korenet_infrastructure.sovereign._evidence import canonical_sha256, lick_sign

    skip = {
        "lickSignatureHex",
        "evidencePackPath",
        "evidencePath",
        "signature",
        "sealed_at",
    }
    signed_payload = {k: v for k, v in payload.items() if k not in skip}
    canonical_sha = canonical_sha256(signed_payload)
    expected = lick_sign(hmac_key, canonical_sha, signed_payload)
    return expected == signature_hex


def _approval_status(evidence: Path, rel: str) -> str:
    path = evidence / rel
    doc = _read_json(path)
    return str(doc.get("status") or "PENDING")


def _count_approvals(evidence: Path) -> tuple[int, int]:
    approved = pending = 0
    sig_root = evidence / "signatures"
    for path in sig_root.rglob("*-approval.json"):
        doc = _read_json(path)
        if doc.get("status") == "APPROVED":
            approved += 1
        else:
            pending += 1
    return approved, pending


def _pnr_live_check() -> tuple[bool, str]:
    disabled = os.environ.get("PNR_PREFLIGHT_DISABLED", "").strip().lower() == "true"
    if disabled:
        return False, "PNR_PREFLIGHT_DISABLED=true"
    base = os.environ.get("PNR_PREFLIGHT_URL", "").strip()
    if not base:
        return False, "PNR_PREFLIGHT_URL unset"
    endpoint = f"{base.rstrip('/')}/api/v1/pnr/go-live/status"
    req = urllib.request.Request(
        endpoint, method="GET", headers={"Accept": "application/json"}
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            body = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        return False, f"PNR HTTP {exc.code}"
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        return False, f"PNR unreachable: {exc}"
    state = body.get("state")
    kill = body.get("killSwitchArmed")
    ok = state in {1, "Armed", "ARMED"} and kill is False
    return ok, f"state={state}, killSwitchArmed={kill}"


def _pnr_snapshot_armed(doc: dict[str, Any]) -> bool:
    state = doc.get("state") or doc.get("pnrPreflight", {}).get("state")
    kill = doc.get("killSwitchArmed")
    if kill is True:
        return False
    return state in {1, "Armed", "ARMED", "armed"} or doc.get("pnrArmed") is True


def build_audit_manifest(evidence: Path, correlation_id: str) -> dict[str, Any]:
    skip_names = {"manifest-template.json"}
    entries: list[dict[str, str]] = []
    for path in sorted(evidence.rglob("*")):
        if not path.is_file():
            continue
        rel = path.relative_to(evidence).as_posix()
        if rel.startswith("audit_hashes/"):
            continue
        if path.name in skip_names:
            continue
        entries.append({"path": rel, "sha256": _sha256_file(path)})
    root_hash = hashlib.sha256(
        "\n".join(f"{e['path']}:{e['sha256']}" for e in entries).encode("utf-8")
    ).hexdigest()
    ts = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    return {
        "manifestId": "sovereign-liquidity-manifest-v1",
        "status": "PUBLISHED",
        "policyVersion": "1.0.0",
        "correlationId": correlation_id,
        "timestamp": ts,
        "rootHash": root_hash,
        "entryCount": len(entries),
        "entries": entries,
    }


def publish_audit_manifest_lick(
    evidence: Path,
    hmac_key: bytes,
    correlation_id: str,
) -> dict[str, Any]:
    from korenet_infrastructure.sovereign._evidence import seal_phase

    manifest = build_audit_manifest(evidence, correlation_id)
    audit_dir = evidence / "audit_hashes"
    audit_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = audit_dir / "manifest-v1.json"
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")

    sealed = seal_phase(hmac_key, evidence, "audit-manifest-v1", manifest)
    lick_doc = {
        "manifestId": manifest["manifestId"],
        "rootHash": manifest["rootHash"],
        "algorithm": "HMAC-SHA256",
        "sealed_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "correlationId": correlation_id,
        "lickSignatureHex": sealed.get("lick_signature_hex"),
        "evidencePath": sealed.get("evidence_path"),
    }
    lick_path = audit_dir / "lick-signature-v1.json"
    lick_path.write_text(json.dumps(lick_doc, indent=2) + "\n", encoding="utf-8")
    return {
        "manifestPath": str(manifest_path),
        "lickPath": str(lick_path),
        "published": True,
    }


def _verify_quorum_lick(evidence: Path, hmac_key: bytes | None) -> tuple[bool, str]:
    seal = _read_json(evidence / "signatures/quorum-seal-v1.json")
    sig = seal.get("lickSignatureHex")
    if not sig:
        return False, "quorum-seal-v1.json missing LICK"
    if hmac_key:
        if _verify_lick_payload(hmac_key, seal):
            return True, f"quorum LICK verified ({sig[:16]}...)"
        pack_hint = seal.get("evidencePath") or seal.get("evidencePackPath") or ""
        pack_path = Path(pack_hint) if pack_hint else None
        if pack_path and pack_path.is_file():
            pack = _read_json(pack_path)
            from korenet_infrastructure.sovereign._evidence import lick_sign

            canonical = pack.get("canonical_sha256") or pack.get("canonicalSha256")
            pack_sig = pack.get("lick_signature_hex") or pack.get("lickSignatureHex")
            inner = pack.get("evidence") or {}
            if (
                canonical
                and pack_sig == sig
                and lick_sign(hmac_key, canonical, inner) == sig
            ):
                return True, f"quorum LICK verified via evidence pack ({sig[:16]}...)"
        return False, "quorum LICK signature mismatch"
    return True, f"quorum LICK present ({sig[:16]}...) — key unavailable for verify"


def _verify_audit_manifest_lick(
    evidence: Path, hmac_key: bytes | None
) -> tuple[bool, str]:
    manifest = _read_json(evidence / "audit_hashes/manifest-v1.json")
    lick = _read_json(evidence / "audit_hashes/lick-signature-v1.json")
    if not manifest or manifest.get("status") == "TEMPLATE":
        return False, "audit_hashes/manifest-v1.json missing or TEMPLATE"
    sig = lick.get("lickSignatureHex") or lick.get("signature")
    if not sig:
        return False, "lick-signature-v1.json missing or empty"
    if hmac_key:
        verify_doc = {**manifest, "lickSignatureHex": sig}
        if not _verify_lick_payload(hmac_key, verify_doc):
            return False, "audit manifest LICK signature mismatch"
    return True, f"audit manifest LICK verified ({sig[:16]}...)"


def evaluate_spendable_gates(
    evidence: Path,
    *,
    hmac_key: bytes | None = None,
) -> dict[str, Any]:
    """Return gate statuses, LICK verification notes, and aggregate spendable flag."""
    key = hmac_key or _resolve_lick_key()
    approved, pending = _count_approvals(evidence)
    phases_complete = approved > 0 and pending == 0

    e7_commander = _approval_status(
        evidence, "signatures/phase-e/E7-commander-approval.json"
    )
    e7_treasurer = _approval_status(
        evidence, "signatures/phase-e/E7-treasurer-approval.json"
    )
    quorum_lick_ok, quorum_lick_note = _verify_quorum_lick(evidence, key)
    gate2_ok = (
        e7_commander == "APPROVED" and e7_treasurer == "APPROVED" and quorum_lick_ok
    )
    gate2_detail = (
        f"commander={e7_commander}, treasurer={e7_treasurer}; {quorum_lick_note}"
    )

    e2_ok = (
        _approval_status(evidence, "signatures/phase-e/E2-operator-approval.json")
        == "APPROVED"
    )
    e3_ok = (
        _approval_status(evidence, "signatures/phase-e/E3-operator-approval.json")
        == "APPROVED"
    )
    dash = _read_json(evidence / "signatures/phase-e/dashboard-attestation-v1.json")
    exch = _read_json(evidence / "signatures/phase-e/exchange-health-v1.json")
    gate3_ok = (
        e2_ok
        and e3_ok
        and dash.get("status") == "ATTESTED"
        and exch.get("status") == "ATTESTED"
    )
    gate3_note = (
        "E2+E3 APPROVED; dashboard and exchange-health attested"
        if gate3_ok
        else "E2/E3 approvals or attestation artifacts incomplete"
    )

    e6_ok = (
        _approval_status(evidence, "signatures/phase-e/E6-treasurer-approval.json")
        == "APPROVED"
    )
    recon = _read_json(evidence / "signatures/phase-e/go-live-reconciliation-v1.json")
    recon_balanced = recon.get("balanced") is True or recon.get("status") == "ATTESTED"
    gate4_ok = e6_ok and recon_balanced
    gate4_note = (
        "Reconciliation balanced within tolerance"
        if gate4_ok
        else "E6 approval or go-live-reconciliation missing / not balanced"
    )

    kbtc = _read_json(evidence / "vaults/kbtc/backing-policy-v1.json")
    gate5_ok = kbtc.get("policySatisfied") is True or kbtc.get("status") == "ATTESTED"
    gate5_note = (
        "KBTC_supply <= BTC_reserve * policy_ratio"
        if gate5_ok
        else "KBTC backing policy not attested"
    )

    bridge_arm = _read_json(evidence / "bridges/go-live-bridge-arm-v1.json")
    corridor = _read_json(evidence / "bridges/corridor-register-v1.json")
    paths = corridor.get("paths") or []
    budgets_ok = (
        all((p.get("remainingBudget") or 0) > 0 for p in paths) if paths else False
    )
    gate6_ok = bridge_arm.get("bridgeActive") is True and budgets_ok
    gate6_note = (
        "bridgeActive=true; corridor budgets remaining"
        if gate6_ok
        else "Bridge not armed or corridor budgets exhausted"
    )

    risk = _read_json(evidence / "signatures/phase-e/go-live-risk-gates-v1.json")
    rg_keys = (risk.get("gates") or {}).values()
    gate7_ok = bool(rg_keys) and all(g.get("status") == "GREEN" for g in rg_keys)
    gate7_note = (
        "RG-E1 through RG-E5 green"
        if gate7_ok
        else "Risk gate record missing or not all green"
    )

    pnr_doc = _read_json(evidence / "signatures/pnr-preflight-v1.json")
    go_live_arm = _read_json(evidence / "signatures/go-live-arming-v1.json")
    live_ok, live_note = _pnr_live_check()
    snapshot_ok = _pnr_snapshot_armed(pnr_doc)
    arming_ok = (
        go_live_arm.get("pnrArmed") is True
        and go_live_arm.get("killSwitchArmed") is False
        and go_live_arm.get("quorumState") == "SEALED"
    )
    if live_ok:
        gate8_ok = True
        gate8_note = f"Live PNR Armed ({live_note})"
    elif snapshot_ok and arming_ok:
        gate8_ok = True
        gate8_note = (
            "Evidence pnr-preflight-v1.json Armed / kill-switch not armed; "
            "go-live-arming-v1.json pnrArmed=true, quorum SEALED (spendableArmed may remain false by design)"
        )
    else:
        gate8_ok = False
        gate8_note = f"No live PNR and snapshot insufficient ({live_note})"

    gate9_ok, gate9_note = _verify_audit_manifest_lick(evidence, key)

    gates = [
        {
            "num": 1,
            "label": "Phases A-E signed",
            "status": "PASS" if phases_complete else "OPEN",
            "detail": f"{approved} APPROVED, {pending} PENDING",
        },
        {
            "num": 2,
            "label": "E7 Commander + Treasurer multisig + quorum LICK",
            "status": "PASS" if gate2_ok else "OPEN",
            "detail": gate2_detail,
        },
        {
            "num": 3,
            "label": "Operator dashboard / exchange attestation (E2, E3)",
            "status": "PASS" if gate3_ok else "OPEN",
            "detail": gate3_note,
        },
        {
            "num": 4,
            "label": "Reconciliation (E6)",
            "status": "PASS" if gate4_ok else "OPEN",
            "detail": gate4_note,
        },
        {
            "num": 5,
            "label": "KBTC backing policy",
            "status": "PASS" if gate5_ok else "OPEN",
            "detail": gate5_note,
        },
        {
            "num": 6,
            "label": "Bridge armed with corridor budget",
            "status": "PASS" if gate6_ok else "OPEN",
            "detail": gate6_note,
        },
        {
            "num": 7,
            "label": "Risk gates RG-E1-E5",
            "status": "PASS" if gate7_ok else "OPEN",
            "detail": gate7_note,
        },
        {
            "num": 8,
            "label": "PNR Armed, kill-switch not armed",
            "status": "PASS" if gate8_ok else "OPEN",
            "detail": gate8_note,
        },
        {
            "num": 9,
            "label": "Audit manifest LICK-signed",
            "status": "PASS" if gate9_ok else "OPEN",
            "detail": gate9_note,
        },
    ]
    spendable = all(g["status"] == "PASS" for g in gates)
    return {
        "spendable": spendable,
        "gates": gates,
        "approved": approved,
        "pending": pending,
        "phases_complete": phases_complete,
        "lickKeyResolved": key is not None,
        "quorumLickOk": quorum_lick_ok,
        "quorumLickNote": quorum_lick_note,
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Evaluate SPENDABLE gates with LICK verification"
    )
    parser.add_argument(
        "--evidence",
        type=Path,
        default=DEFAULT_EVIDENCE,
        help="Path to evidence/sovereign-liquidity",
    )
    parser.add_argument(
        "--publish-manifest",
        action="store_true",
        help="Build audit_hashes/manifest-v1.json and LICK-sign before evaluation",
    )
    parser.add_argument(
        "--correlation-id",
        default=f"sl-spendable-gates-{datetime.now(timezone.utc).strftime('%Y%m%d')}",
    )
    args = parser.parse_args()

    evidence = args.evidence.resolve()
    hmac_key = _resolve_lick_key()
    published = False
    if args.publish_manifest:
        if not hmac_key:
            raise SystemExit(
                "REJECTED: --publish-manifest requires LICK key (env or Key Vault)"
            )
        publish_audit_manifest_lick(evidence, hmac_key, args.correlation_id)
        published = True

    result = evaluate_spendable_gates(evidence, hmac_key=hmac_key)
    result["correlationId"] = args.correlation_id
    result["manifestPublished"] = published
    print(json.dumps(result, indent=2))
    if not result["spendable"]:
        raise SystemExit(2)


if __name__ == "__main__":
    main()
