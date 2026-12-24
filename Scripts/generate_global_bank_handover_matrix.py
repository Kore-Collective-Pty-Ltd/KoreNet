#!/usr/bin/env python3
"""Generate the global bank handover matrix for edge-to-edge delivery.

The matrix is the fleet's answer to "how does an envelope reach bank X's
edge?": for every signed USETTL member it records the edge slug, the BIC, and
the ordered handover transports (``direct`` ingress first, then the Quantum
Satellite Mesh relay as the out-of-band fallback) that a bank agent node or
the QSM relay may use.

Sources — all local, all provenance-tagged, nothing fabricated:

- ``config/usettl/member-bank-roots.json``  (signed membership evidence —
  the ONLY source that decides who appears in the matrix at all)
- ``config/usettl/pairing-manifests/<slug>.json``  (edge node id, revocation
  state, bank-channel readiness — copied verbatim, never inferred)
- ``config/usettl/handover-overrides.json``  (optional owner-set per-bank
  transport pins, e.g. ``{"transports": ["qsm"]}`` or ``[]`` to disable)

Readiness is reported, not assumed: ``handoverReady`` is true only when a
pairing manifest exists, is not revoked, and records verified bank runtime
connectivity. A member without a pairing manifest still appears — with
``handoverReady: false`` — so a consumer can see the gap instead of a
silently missing row.

Usage:
  python Scripts/generate_global_bank_handover_matrix.py [--check]
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

REPO_ROOT = Path(__file__).resolve().parents[1]
USETTL_DIR = REPO_ROOT / "config" / "usettl"
MEMBER_ROOTS = USETTL_DIR / "member-bank-roots.json"
PAIRING_DIR = USETTL_DIR / "pairing-manifests"
OVERRIDES_PATH = USETTL_DIR / "handover-overrides.json"
OUTPUT_PATH = USETTL_DIR / "global-bank-handover-matrix.json"

SCHEMA = "korenet.bank-handover-matrix.v1"
OVERRIDES_SCHEMA = "korenet.bank-handover-overrides.v1"
KNOWN_TRANSPORTS = ("direct", "qsm")
DEFAULT_TRANSPORTS = ["direct", "qsm"]
BIC_RE = re.compile(r"^[A-Z0-9]{8}([A-Z0-9]{3})?$")


def _load_json(path: Path) -> Optional[Any]:
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except Exception:
        return None


def _norm_node_id(value: Any) -> str:
    return str(value or "").strip().lower()


def _edge_slug(edge_node_id: str, bank_node_id: str) -> str:
    """Edge hostname slug for {slug}.edge.korenet.cloud /
    {slug}-agent-node patterns. Manifest edgeNodeId spellings vary
    ('agent-mercantile', 'absa-agent-node', even the generic
    'bank-agent-node'), so the canonical slug is the member bankNodeId —
    it is what every observed edgeNodeId form resolves to."""
    return bank_node_id


def _manifest_bic(manifest: Dict[str, Any]) -> str:
    """BIC from bankTenantId ('LISAZAJJ-TENANT' -> 'LISAZAJJ'), matching the
    convention used by the gateway registry loader."""
    tenant = str(manifest.get("bankTenantId") or "").strip().upper()
    if tenant.endswith("-TENANT"):
        candidate = tenant[: -len("-TENANT")]
        if BIC_RE.fullmatch(candidate):
            return candidate
    return ""


def _load_members() -> Dict[str, Dict[str, Any]]:
    roots = _load_json(MEMBER_ROOTS)
    rows = roots.get("members") if isinstance(roots, dict) else None
    if not isinstance(rows, list) or not rows:
        raise SystemExit(
            f"{MEMBER_ROOTS}: missing or empty 'members' — refusing to "
            "generate a matrix without signed membership evidence"
        )
    members: Dict[str, Dict[str, Any]] = {}
    for raw in rows:
        if not isinstance(raw, dict) or not raw.get("bankNodeId"):
            continue
        node_id = _norm_node_id(raw["bankNodeId"])
        members[node_id] = dict(raw, bankNodeId=node_id)
    if not members:
        raise SystemExit(f"{MEMBER_ROOTS}: no usable member rows")
    return members


def _load_pairings() -> Dict[str, Dict[str, Any]]:
    pairings: Dict[str, Dict[str, Any]] = {}
    if not PAIRING_DIR.exists():
        return pairings
    for path in sorted(PAIRING_DIR.glob("*.json")):
        doc = _load_json(path)
        if not isinstance(doc, dict):
            continue
        # The manifest-internal bankNodeId is NOT authoritative — several
        # manifests carry a truncated first-word value ('abn', 'bank',
        # 'central'). The filename slug is the pairing key, same as the
        # gateway registry loader treats it.
        pairings[_norm_node_id(path.stem)] = dict(doc, _file=path.name)
    return pairings


def _load_overrides() -> Dict[str, Dict[str, Any]]:
    doc = _load_json(OVERRIDES_PATH)
    if doc is None:
        return {}
    if not isinstance(doc, dict) or doc.get("schema") != OVERRIDES_SCHEMA:
        raise SystemExit(
            f"{OVERRIDES_PATH}: must be an object with "
            f"schema={OVERRIDES_SCHEMA!r}"
        )
    overrides = doc.get("overrides")
    if not isinstance(overrides, dict):
        raise SystemExit(f"{OVERRIDES_PATH}: 'overrides' must be an object")
    out: Dict[str, Dict[str, Any]] = {}
    for node_id, entry in overrides.items():
        key = _norm_node_id(node_id)
        if not isinstance(entry, dict):
            raise SystemExit(f"{OVERRIDES_PATH}: override {key!r} not an object")
        transports = entry.get("transports")
        if transports is not None:
            if not isinstance(transports, list) or any(
                t not in KNOWN_TRANSPORTS for t in transports
            ):
                raise SystemExit(
                    f"{OVERRIDES_PATH}: override {key!r} transports must be a "
                    f"subset of {KNOWN_TRANSPORTS}"
                )
        out[key] = dict(entry)
    return out


def build_matrix(generated_at: Optional[str] = None) -> Dict[str, Any]:
    members = _load_members()
    pairings = _load_pairings()
    overrides = _load_overrides()

    rows: List[Dict[str, Any]] = []
    for node_id in sorted(members):
        member = members[node_id]
        pairing = pairings.get(node_id)
        override = overrides.get(node_id)

        provenance = ["member-bank-roots"]
        edge_node_id = ""
        revocation = ""
        channel = ""
        credential = ""
        runtime_verified = False
        pairing_id = ""
        bic = str(member.get("bic") or "").strip().upper()

        if pairing is not None:
            provenance.append(f"pairing-manifests/{pairing['_file']}")
            edge_node_id = str(pairing.get("edgeNodeId") or "")
            revocation = str(pairing.get("revocationState") or "")
            channel = str(pairing.get("bankChannelStatus") or "")
            credential = str(pairing.get("credentialStatus") or "")
            runtime_verified = bool(
                pairing.get("bankRuntimeConnectivityVerified")
            )
            pairing_id = str(pairing.get("pairingId") or "")
            if not bic:
                bic = _manifest_bic(pairing)

        transports = list(DEFAULT_TRANSPORTS)
        transport_source = "default"
        note = ""
        if override is not None:
            provenance.append("handover-overrides")
            transport_source = "override"
            note = str(override.get("note") or "")
            if override.get("transports") is not None:
                transports = list(override["transports"])

        handover_ready = (
            pairing is not None
            and revocation == "Active"
            and runtime_verified
        )
        row = {
            "bankNodeId": node_id,
            "bic": bic,
            "bankName": str(member.get("bankName") or ""),
            "jurisdiction": str(member.get("jurisdiction") or ""),
            "membership": str(member.get("membership") or ""),
            "edgeNodeId": edge_node_id,
            "edgeSlug": _edge_slug(edge_node_id, node_id),
            "routes": list(member.get("routes") or []),
            "handover": {
                "transports": transports,
                "transportSource": transport_source,
                "handoverReady": handover_ready,
                "pairingId": pairing_id,
                "revocationState": revocation,
                "bankChannelStatus": channel,
                "credentialStatus": credential,
                "bankRuntimeConnectivityVerified": runtime_verified,
            },
            "provenance": provenance,
        }
        if note:
            row["handover"]["note"] = note
        rows.append(row)

    ready = sum(1 for r in rows if r["handover"]["handoverReady"])
    return {
        "schema": SCHEMA,
        "generatedAt": generated_at
        or datetime.now(timezone.utc).isoformat(),
        "generatedBy": "Scripts/generate_global_bank_handover_matrix.py",
        "sources": {
            "memberRoots": "config/usettl/member-bank-roots.json",
            "pairingManifests": "config/usettl/pairing-manifests",
            "overrides": "config/usettl/handover-overrides.json",
        },
        "counts": {
            "members": len(rows),
            "withPairingManifest": sum(
                1 for r in rows if any("pairing-manifests/" in p for p in r["provenance"])
            ),
            "handoverReady": ready,
            "overridesApplied": sum(
                1 for r in rows if "handover-overrides" in r["provenance"]
            ),
        },
        "members": rows,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--check",
        action="store_true",
        help="regenerate and compare; exit 1 if the committed matrix is stale",
    )
    args = parser.parse_args()

    matrix = build_matrix()
    rendered = json.dumps(matrix, indent=2, sort_keys=False) + "\n"

    if args.check:
        existing = (
            OUTPUT_PATH.read_text(encoding="utf-8") if OUTPUT_PATH.exists() else ""
        )
        # generatedAt is the only volatile field — compare the document with
        # it normalised out rather than asserting byte equality.
        def normalise(text: str) -> str:
            try:
                doc = json.loads(text)
            except Exception:
                return text
            doc.pop("generatedAt", None)
            return json.dumps(doc, indent=2, sort_keys=False) + "\n"

        candidate = json.loads(rendered)
        candidate.pop("generatedAt", None)
        if normalise(existing) != json.dumps(candidate, indent=2) + "\n":
            print(f"{OUTPUT_PATH}: stale — regenerate with this script", file=sys.stderr)
            return 1
        print(f"{OUTPUT_PATH}: up to date")
        return 0

    OUTPUT_PATH.write_text(rendered, encoding="utf-8")
    counts = matrix["counts"]
    print(
        f"wrote {OUTPUT_PATH}: {counts['members']} members, "
        f"{counts['withPairingManifest']} with pairing manifests, "
        f"{counts['handoverReady']} handover-ready, "
        f"{counts['overridesApplied']} overrides"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
