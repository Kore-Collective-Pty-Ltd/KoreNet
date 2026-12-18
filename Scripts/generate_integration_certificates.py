#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Consolidate sovereign bank integration certificates from signoff evidence packs."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import sys
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import yaml

REPO_ROOT = Path(__file__).resolve().parents[1]
EVIDENCE_ROOT = REPO_ROOT / "deployments" / "sovereign_evidence"
SIGNOFF_ROOT = EVIDENCE_ROOT / "signoff_overrides"
GLOBAL_BIC_ROOT = EVIDENCE_ROOT / "global_bic_activation"
CERT_ROOT = EVIDENCE_ROOT / "integration_certificates"
BANK_CONFIG_DIR = REPO_ROOT / "config" / "banks"
ACCOUNTS_TOPOLOGY_DIR = REPO_ROOT / "config" / "accounts"
EDGE_ROUTES_PATH = REPO_ROOT / "config" / "edge-routing" / "regional-edge-routes.json"
TOPOLOGY_PRIORITY_BICS = ["FIRNZAJJ", "SBZAZAJJ", "CITIUS33", "MSNYUS33"]

PRIORITY_BICS = [
    "SBZAZAJJ", "FIRNZAJJ", "ABSAZAJJ", "CITIUS33", "MSNYUS33", "TRWIGB22", "REVOGB21",
    "IVESZAJJ", "HSBCHKHH", "HBUKGB4B", "EMIRIBAD", "NEDSZAJJ", "ZERMZAJJ", "CBZAZAJJ",
]

MANUAL_BANK_META: Dict[str, Dict[str, str]] = {
    "SBZAZAJJ": {"name": "Standard Bank of South Africa Limited", "slug": "standard-bank", "corridor": "STANDBANK_ZAR_CORRIDOR", "country": "ZA", "currency": "ZAR"},
    "FIRNZAJJ": {"name": "First National Bank", "slug": "fnb", "corridor": "FIRNZAJJ_CORRIDOR", "country": "ZA", "currency": "ZAR"},
    "ABSAZAJJ": {"name": "ABSA Bank Limited", "slug": "absa", "corridor": "ABSAZAJJ_CORRIDOR", "country": "ZA", "currency": "ZAR"},
    "CITIUS33": {"name": "Citibank N.A.", "slug": "citibank", "corridor": "CITIUS33_CORRIDOR", "country": "US", "currency": "USD"},
    "MSNYUS33": {"name": "Morgan Stanley Bank N.A.", "slug": "morgan-stanley", "corridor": "MSNYUS33_CORRIDOR", "country": "US", "currency": "USD"},
    "TRWIGB22": {"name": "Wise Payments Limited", "slug": "wise", "corridor": "TRWIGB22_CORRIDOR", "country": "GB", "currency": "GBP"},
    "REVOGB21": {"name": "Revolut Ltd", "slug": "revolut", "corridor": "REVOGB21_CORRIDOR", "country": "GB", "currency": "GBP"},
    "IVESZAJJ": {"name": "Investec Bank Limited", "slug": "investec", "corridor": "IVESZAJJ_CORRIDOR", "country": "ZA", "currency": "ZAR"},
    "HSBCHKHH": {"name": "The Hongkong and Shanghai Banking Corporation Limited", "slug": "hsbc-hk", "corridor": "HSBCHKHH_CORRIDOR", "country": "HK", "currency": "HKD"},
    "HBUKGB4B": {"name": "HSBC Bank plc", "slug": "hsbc-uk", "corridor": "HBUKGB4B_CORRIDOR", "country": "GB", "currency": "GBP"},
    "EMIRIBAD": {"name": "Emirates Islamic Bank", "slug": "emirates-islamic", "corridor": "EMIRIBAD_CORRIDOR", "country": "AE", "currency": "AED"},
    "NEDSZAJJ": {"name": "Nedbank Limited", "slug": "nedbank", "corridor": "NEDSZAJJ_CORRIDOR", "country": "ZA", "currency": "ZAR"},
    "ZERMZAJJ": {"name": "Bank Zero Mutual Bank", "slug": "bank-zero", "corridor": "ZERMZAJJ_CORRIDOR", "country": "ZA", "currency": "ZAR"},
    "CBZAZAJJ": {"name": "TymeBank Limited", "slug": "tyme-bank", "corridor": "CBZAZAJJ_CORRIDOR", "country": "ZA", "currency": "ZAR"},
}

BIC_RE = re.compile(r"^[A-Z]{6}[A-Z0-9]{2}([A-Z0-9]{3})?$")


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _normalize_bic(swift: str) -> str:
    s = re.sub(r"[^A-Z0-9]", "", (swift or "").upper())
    return s[:8] if len(s) > 8 else s


def _read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace")


def _load_json(path: Path) -> Optional[Dict[str, Any]]:
    if not path.is_file():
        return None
    try:
        return json.loads(_read_text(path))
    except (json.JSONDecodeError, OSError):
        return None


def _bank_meta(swift: str) -> Dict[str, str]:
    if swift in MANUAL_BANK_META:
        return dict(MANUAL_BANK_META[swift])
    for ypath in BANK_CONFIG_DIR.glob("*.yaml"):
        if ypath.name.startswith("_"):
            continue
        data = yaml.safe_load(_read_text(ypath)) or {}
        code = (data.get("swiftCode") or "").upper()
        if code != swift:
            continue
        return {
            "name": data.get("bankName") or swift,
            "slug": ypath.stem,
            "corridor": f"{swift}_CORRIDOR",
            "country": (data.get("jurisdiction") or {}).get("country", ""),
            "currency": (data.get("ledgerModel") or {}).get("baseCurrency", ""),
        }
    return {"name": swift, "slug": swift.lower(), "corridor": f"{swift}_CORRIDOR", "country": "", "currency": ""}


def _rel_repo(path: Path) -> str:
    try:
        return str(path.relative_to(REPO_ROOT)).replace("\\", "/")
    except ValueError:
        return str(path).replace("\\", "/")


def _collect_signoff_gap(swift: str) -> Dict[str, Any]:
    for candidate in (
        SIGNOFF_ROOT / swift / "signoff_batch_summary.json",
        GLOBAL_BIC_ROOT / swift / "signoff_batch_summary.json",
    ):
        raw = _load_json(candidate)
        if not raw:
            continue
        gap = raw.get("signoffGapDetails") or raw.get("body", {}).get("signoffGapDetails")
        if gap:
            return gap
        if raw.get("gatesSignedCount") is not None:
            return {
                "subjectId": swift,
                "totalGates": raw.get("gatesSignedCount", 8),
                "satisfiedGates": raw.get("gatesSignedCount", 8),
                "pendingGates": 0,
                "allHumanSigned": raw.get("allHumanSigned", True),
                "allIntegrationGatesSigned": raw.get("ok8of8", True),
                "gates": [],
            }
    return {}


def _collect_orchestrate(swift: str) -> Dict[str, Any]:
    stack = _load_json(SIGNOFF_ROOT / swift / "full_stack_run.json") or {}
    orch = stack.get("orchestrateAll") or {}
    summary = _load_json(SIGNOFF_ROOT / swift / "signoff_batch_summary.json") or _load_json(
        GLOBAL_BIC_ROOT / swift / "signoff_batch_summary.json"
    ) or {}
    phases_ok = orch.get("phasesOk") or summary.get("orchestratePhasesOk")
    phases_total = summary.get("orchestratePhasesTotal") or 10
    return {
        "status": orch.get("status"),
        "phasesOk": phases_ok,
        "phasesTotal": phases_total,
        "allHumanSigned": stack.get("allHumanSigned") or summary.get("allHumanSigned"),
        "correlationId": stack.get("correlationId") or summary.get("correlationId"),
    }


def _collect_gate_refs(swift: str, gap: Dict[str, Any]) -> List[Dict[str, Any]]:
    gates = gap.get("gates") or []
    out: List[Dict[str, Any]] = []
    for g in gates:
        ev = (g.get("evidencePath") or "").replace("/tmp/korenet/sovereign_evidence/", "")
        if ev.startswith("signoff_overrides/"):
            ev = _rel_repo(SIGNOFF_ROOT.parent / ev)
        elif ev and not ev.startswith("deployments/"):
            local = SIGNOFF_ROOT / swift / f"{g.get('gateType')}.json"
            if local.is_file():
                ev = _rel_repo(local)
        out.append({
            "gateType": g.get("gateType"),
            "description": g.get("description"),
            "category": g.get("category"),
            "signatureRef": g.get("signatureRef"),
            "evidencePath": ev or _rel_repo(SIGNOFF_ROOT / swift / f"{g.get('gateType')}.json"),
            "attestedAtUtc": g.get("attestedAtUtc"),
        })
    if not out:
        for gate_file in sorted((SIGNOFF_ROOT / swift).glob("*.json")) if (SIGNOFF_ROOT / swift).is_dir() else []:
            if gate_file.name in ("signoff_batch_summary.json", "full_stack_run.json", "parallel_signoff_fix.json"):
                continue
            rec = _load_json(gate_file) or {}
            out.append({
                "gateType": rec.get("gateType") or gate_file.stem,
                "signatureRef": rec.get("signatureRef"),
                "evidencePath": _rel_repo(gate_file),
                "attestedAtUtc": rec.get("attestedAtUtc") or rec.get("recordedAtUtc"),
            })
    return out


def _slug_variants(slug: str) -> List[str]:
    s = (slug or "").strip()
    if not s:
        return []
    variants = {s, s.replace("_", "-"), s.replace("-", "_")}
    return [v for v in variants if v]


def _index_account_topology_yamls() -> Tuple[Dict[str, List[str]], Dict[str, Path]]:
    swift_to_slugs: Dict[str, List[str]] = {}
    slug_to_path: Dict[str, Path] = {}
    for ypath in sorted(ACCOUNTS_TOPOLOGY_DIR.glob("_bank_accounts_*.yaml")):
        slug = ypath.stem.replace("_bank_accounts_", "")
        slug_to_path[slug] = ypath
        data = yaml.safe_load(_read_text(ypath)) or {}
        swift = _normalize_bic(data.get("swiftCode") or "")
        if not swift:
            continue
        swift_to_slugs.setdefault(swift, [])
        if slug not in swift_to_slugs[swift]:
            swift_to_slugs[swift].append(slug)
    return swift_to_slugs, slug_to_path


def _resolve_account_yaml_path(swift: str, bank_slug: str) -> Optional[Path]:
    _, slug_to_path = _index_account_topology_yamls()
    for variant in _slug_variants(bank_slug):
        path = slug_to_path.get(variant)
        if path and path.is_file():
            return path
    swift_to_slugs, slug_to_path = _index_account_topology_yamls()
    slugs = swift_to_slugs.get(swift) or []
    if len(slugs) == 1:
        return slug_to_path.get(slugs[0])
    meta_slug = (_bank_meta(swift).get("slug") or "").strip()
    for variant in _slug_variants(meta_slug):
        path = slug_to_path.get(variant)
        if path and path.is_file():
            return path
    return slug_to_path.get(slugs[0]) if slugs else None


def _load_account_topology(swift: str, bank_slug: str) -> Tuple[Optional[Dict[str, Any]], Optional[Path]]:
    path = _resolve_account_yaml_path(swift, bank_slug)
    if not path:
        return None, None
    data = yaml.safe_load(_read_text(path)) or {}
    return data, path


def _load_branch_by_bic() -> Dict[str, str]:
    raw = _load_json(EDGE_ROUTES_PATH) or {}
    out: Dict[str, str] = {}
    for route in raw.get("nodes") or raw.get("routes") or raw.get("edgeRoutes") or []:
        if not isinstance(route, dict):
            continue
        bic = _normalize_bic(route.get("bic") or "")
        branch = (route.get("branchCode") or "").strip()
        if bic and branch:
            out[bic] = branch
    return out


def _find_latest_fleet_topology_dir() -> Optional[Path]:
    candidates = sorted(EVIDENCE_ROOT.glob("fleet_topology_png_*"), reverse=True)
    for d in candidates:
        if (d / "fleet_topology_manifest.json").is_file():
            return d
    return None


def _load_fleet_topology_manifest() -> Tuple[Optional[Dict[str, Any]], Optional[Path]]:
    fleet_dir = _find_latest_fleet_topology_dir()
    if not fleet_dir:
        return None, None
    manifest_path = fleet_dir / "fleet_topology_manifest.json"
    data = _load_json(manifest_path)
    return data, manifest_path if data else None


def _fleet_entry_for_swift(manifest: Dict[str, Any], swift: str, bank_slug: str) -> Optional[Dict[str, Any]]:
    swift = _normalize_bic(swift)
    by_bic: Dict[str, Dict[str, Any]] = {}
    by_key: Dict[str, Dict[str, Any]] = {}
    for row in manifest.get("banks") or []:
        bic = _normalize_bic(row.get("bic") or "")
        key = (row.get("key") or "").strip()
        if bic:
            by_bic.setdefault(bic, row)
        if key:
            by_key[key] = row
    if swift in by_bic:
        return by_bic[swift]
    for variant in _slug_variants(bank_slug):
        if variant in by_key:
            return by_key[variant]
    return None


def _full_sovereign_correlation_id(swift: str, bank_slug: str, fleet_row: Optional[Dict[str, Any]]) -> Optional[str]:
    evidence_paths: List[Path] = []
    seal_path = (fleet_row or {}).get("sealEvidencePath")
    if seal_path:
        evidence_paths.append(Path(str(seal_path)))
    for variant in _slug_variants(bank_slug):
        for pattern in (f"{variant}_full_sovereign_*", f"{variant.replace('-', '_')}_full_sovereign_*"):
            evidence_paths.extend(sorted(EVIDENCE_ROOT.glob(pattern), reverse=True))
    swift_norm = _normalize_bic(swift)
    for pattern in (f"*{swift_norm}*", f"*{swift_norm.lower()}*"):
        for d in sorted(EVIDENCE_ROOT.glob(pattern), reverse=True):
            if d.is_dir() and "full_sovereign" in d.name.lower():
                evidence_paths.append(d)
    seen: set[str] = set()
    for base in evidence_paths:
        base_str = str(base)
        if base_str in seen:
            continue
        seen.add(base_str)
        dir_path = base if base.is_dir() else base.parent
        for name in ("full_sovereign_report.json", "operator_run_seal.json"):
            report = dir_path / name
            if not report.is_file():
                continue
            data = _load_json(report) or {}
            cid = data.get("correlationId")
            if cid and (_normalize_bic(data.get("swift") or "") in ("", swift_norm)):
                return str(cid)
    return None


def _render_topology_diagram_png(
    swift: str,
    bank_slug: str,
    yaml_path: Path,
    cert_dir: Path,
    fleet_row: Optional[Dict[str, Any]] = None,
) -> Tuple[Optional[str], bool, Optional[Dict[str, Any]]]:
    """Render connected corridor diagram; return path, ok, balance block."""
    if str(REPO_ROOT) not in sys.path:
        sys.path.insert(0, str(REPO_ROOT))
    dest = cert_dir / f"topology_{swift.lower()}.png"
    try:
        from korenet_infrastructure.sovereign.corridor_topology_diagram import (
            load_corridor_spec_from_account_yaml,
            render_corridor_topology_png,
            topology_block_with_balances,
        )

        accent_map = {
            "FIRNZAJJ": "#F68B1F",
            "SBZAZAJJ": "#0033A0",
            "CITIUS33": "#003B70",
            "MSNYUS33": "#002B5C",
        }
        spec = load_corridor_spec_from_account_yaml(yaml_path, fleet_row=fleet_row)
        hex_color = accent_map.get(swift, "#0B3D91")
        spec.accent = tuple(int(hex_color.lstrip("#")[i : i + 2], 16) for i in (0, 2, 4))  # type: ignore[assignment]
        render_corridor_topology_png(spec, dest)
        return _rel_repo(dest), True, topology_block_with_balances(spec)
    except Exception:
        manifest, manifest_path = _load_fleet_topology_manifest()
        if not manifest:
            return None, False, None
        row = _fleet_entry_for_swift(manifest, swift, bank_slug)
        if not row:
            return None, False, None
        src_raw = row.get("pngPath") or ""
        src = Path(str(src_raw))
        if not src.is_file() and manifest_path:
            alt = manifest_path.parent / f"fleet_topology_{row.get('key') or bank_slug}.png"
            if alt.is_file():
                src = alt
        if not src.is_file():
            return None, False, None
        shutil.copy2(src, dest)
        return _rel_repo(dest), True, None


def _build_topology_block(
    swift: str,
    bank_slug: str,
    yaml_data: Dict[str, Any],
    yaml_path: Path,
    cert_dir: Path,
) -> Optional[Dict[str, Any]]:
    pool = yaml_data.get("liquidityPool") or {}
    credit_lines = yaml_data.get("creditLines") or []
    accounts_raw = yaml_data.get("accounts") or []
    first_credit = credit_lines[0] if credit_lines else {}
    first_account = accounts_raw[0] if accounts_raw else {}

    manifest, manifest_path = _load_fleet_topology_manifest()
    fleet_row = _fleet_entry_for_swift(manifest or {}, swift, bank_slug) if manifest else None
    branch_codes = _load_branch_by_bic()
    country = (_bank_meta(swift).get("country") or yaml_data.get("jurisdictionLabel") or "").upper()
    is_za = country == "ZA" or str(yaml_data.get("jurisdictionLabel") or "").upper() == "ZA"
    branch_code = branch_codes.get(swift, "") if is_za else ""
    if is_za and not branch_code:
        if str(REPO_ROOT) not in sys.path:
            sys.path.insert(0, str(REPO_ROOT))
        try:
            from korenet_infrastructure.sovereign.sa_bank_topology import SA_BANKS_18

            for bank in SA_BANKS_18:
                if _normalize_bic(bank.get("bic") or "") == swift:
                    branch_code = str(bank.get("branch") or "")
                    break
        except ImportError:
            pass

    edge_node_id = (
        pool.get("edgeNodeId")
        or first_account.get("edgeNodeId")
        or (fleet_row or {}).get("edgeNodeId")
        or ""
    )
    vault_id = (
        pool.get("vaultId")
        or first_credit.get("vaultId")
        or first_account.get("vaultId")
        or (fleet_row or {}).get("vaultId")
        or ""
    )
    pairing_id = (
        first_credit.get("pairingId")
        or (fleet_row or {}).get("pairingId")
        or ""
    )
    pool_id = pool.get("poolId") or ""
    treasury_account_number = (
        pool.get("treasuryAccountNumber")
        or first_credit.get("accountNumber")
        or first_account.get("accountNumber")
        or ""
    )

    png_rel, png_applied, balance_block = _render_topology_diagram_png(
        swift, bank_slug, yaml_path, cert_dir, fleet_row=fleet_row
    )
    balance_by_num = {
        str(a.get("accountNumber") or ""): a.get("unifiedBalance")
        for a in (balance_block or {}).get("accounts") or []
    }

    accounts: List[Dict[str, Any]] = []
    for acct in accounts_raw:
        if not isinstance(acct, dict):
            continue
        num = str(acct.get("accountNumber") or "")
        accounts.append({
            "accountNumber": num,
            "accountId": str(acct.get("accountId") or ""),
            "role": str(acct.get("role") or ""),
            "accountClass": str(acct.get("accountClass") or ""),
            "unifiedBalance": balance_by_num.get(num),
        })

    full_sov_cid = _full_sovereign_correlation_id(swift, bank_slug, fleet_row)

    topology: Dict[str, Any] = {
        "edgeNodeId": edge_node_id,
        "vaultId": vault_id,
        "pairingId": pairing_id,
        "poolId": pool_id,
        "treasuryAccountNumber": str(treasury_account_number),
        "branchCode": branch_code,
        "accounts": accounts,
        "topologyPngPath": png_rel,
        "topologyManifestRef": _rel_repo(manifest_path) if manifest_path else None,
        "fullSovereignCorrelationId": full_sov_cid,
        "referenceDetails": {
            "accountTopologyYaml": _rel_repo(yaml_path),
            "fleetTopologyBankKey": (fleet_row or {}).get("key"),
            "fleetTopologyDisplayName": (fleet_row or {}).get("displayName"),
            "topologyDiagramRendered": png_applied,
        },
    }
    if balance_block:
        topology["unifiedTotal"] = balance_block.get("unifiedTotal")
        topology["poolCapacity"] = balance_block.get("poolCapacity")
        topology["currency"] = balance_block.get("currency")
    return topology


def discover_bics_with_topology() -> List[str]:
    swift_to_slugs, _ = _index_account_topology_yamls()
    cert_bics = {
        d.name.upper()[:8]
        for d in CERT_ROOT.iterdir()
        if d.is_dir() and BIC_RE.match(d.name.upper())
    }
    eligible = sorted(swift_to_slugs.keys() & cert_bics)
    ordered = [b for b in TOPOLOGY_PRIORITY_BICS if b in eligible]
    ordered.extend(b for b in eligible if b not in ordered)
    return ordered


def _find_audit_passport_ref(swift: str) -> Optional[str]:
    for path in sorted(EVIDENCE_ROOT.rglob("*.json"), reverse=True):
        if path.stat().st_size > 2_000_000:
            continue
        try:
            text = _read_text(path)
        except OSError:
            continue
        if swift not in text or "passportRef" not in text:
            continue
        data = _load_json(path)
        if not data:
            continue
        for key in ("unifyAuditPassport", "auditPassport"):
            block = data.get(key) if isinstance(data, dict) else None
            if isinstance(block, dict):
                body = block.get("body") or block
                if isinstance(body, dict) and (body.get("passportRef") or body.get("passportId")):
                    sc = body.get("swiftCode") or body.get("SwiftCode")
                    if not sc or sc.upper() == swift:
                        return body.get("passportRef") or body.get("passportId")
        if isinstance(data, dict) and data.get("passportRef") and swift in text[:5000]:
            return data.get("passportRef")
    return None


def build_certificate(swift: str, *, write_html: bool = True) -> Dict[str, Any]:
    swift = _normalize_bic(swift)
    meta = _bank_meta(swift)
    gap = _collect_signoff_gap(swift)
    orchestrate = _collect_orchestrate(swift)
    gate_refs = _collect_gate_refs(swift, gap)
    issued = datetime.now(timezone.utc)
    cert_id = f"INTCERT-{swift}-{issued.strftime('%Y%m%d')}-{uuid.uuid4().hex[:8].upper()}"
    correlation = orchestrate.get("correlationId") or f"SOV-INTCERT-{swift}-{uuid.uuid4().hex[:8].upper()}"
    satisfied = gap.get("satisfiedGates") or len(gate_refs) or 0
    total = gap.get("totalGates") or 8
    digest_src = json.dumps({"swift": swift, "gates": gate_refs, "correlationId": correlation}, sort_keys=True)
    cert_hash = hashlib.sha256(digest_src.encode()).hexdigest()

    cert: Dict[str, Any] = {
        "certificateType": "SOVEREIGN_INTEGRATION_CERTIFICATE",
        "certificateId": cert_id,
        "recordType": "INTEGRATION_CERTIFICATE",
        "swift": swift,
        "bankName": meta.get("name"),
        "bankSlug": meta.get("slug"),
        "corridor": meta.get("corridor"),
        "country": meta.get("country"),
        "currency": meta.get("currency"),
        "issuedAtUtc": issued.isoformat(),
        "expiresAtUtc": (issued + timedelta(days=365)).isoformat(),
        "correlationId": correlation,
        "certificateHash": f"sha256:{cert_hash}",
        "signoffStatus": {
            "totalGates": total,
            "satisfiedGates": satisfied,
            "pendingGates": gap.get("pendingGates", max(0, total - satisfied)),
            "allHumanSigned": gap.get("allHumanSigned", satisfied >= 8),
            "allIntegrationGatesSigned": gap.get("allIntegrationGatesSigned", satisfied >= 8),
            "ok8of8": satisfied >= 8 and total >= 8,
            "gates": gate_refs,
        },
        "orchestrateAll": orchestrate,
        "auditPassportRef": _find_audit_passport_ref(swift),
        "evidencePaths": {
            "signoffOverrides": _rel_repo(SIGNOFF_ROOT / swift),
            "integrationCertificate": _rel_repo(CERT_ROOT / swift / "integration_certificate.json"),
        },
        "authorityChain": ["KORENET", "SOVEREIGN", "INTEGRATION_SIGNOFF", "AUDIT_PASSPORT"],
        "apiRoutes": {
            "issue": f"/api/v1/sovereign/integration/{swift}/certificate/issue",
            "get": f"/api/v1/sovereign/integration/{swift}/certificate",
            "signoffGates": f"/api/v1/sovereign/signoff/{swift}",
            "signoffBatch": f"/api/v1/sovereign/emergency-payroll/integration/{swift}/signoff-batch",
            "orchestrateAll": "/api/v1/sovereign/stack/orchestrate-all",
            "auditPassport": "/api/v1/sovereign/stack/audit-passport/issue",
        },
        "generatedAtUtc": _utc_now(),
        "generator": "Scripts/generate_integration_certificates.py",
    }

    out_dir = CERT_ROOT / swift
    out_dir.mkdir(parents=True, exist_ok=True)
    yaml_data, yaml_path = _load_account_topology(swift, meta.get("slug") or "")
    topology = None
    if yaml_data and yaml_path:
        topology = _build_topology_block(swift, meta.get("slug") or "", yaml_data, yaml_path, out_dir)
    if topology:
        cert["topology"] = topology
    json_path = out_dir / "integration_certificate.json"
    json_path.write_text(json.dumps(cert, indent=2), encoding="utf-8")

    manifest = {
        "swift": swift,
        "certificateId": cert_id,
        "json": _rel_repo(json_path),
        "html": None,
        "signoffOk8of8": cert["signoffStatus"]["ok8of8"],
        "generatedAtUtc": cert["generatedAtUtc"],
    }
    if topology and topology.get("topologyPngPath"):
        manifest["topologyPng"] = topology["topologyPngPath"]
    if topology and topology.get("topologyManifestRef"):
        manifest["topologyManifestRef"] = topology["topologyManifestRef"]
    if write_html:
        html_path = out_dir / "integration_certificate.html"
        html_path.write_text(_render_html(cert), encoding="utf-8")
        manifest["html"] = _rel_repo(html_path)

    (out_dir / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return cert


def _render_html(cert: Dict[str, Any]) -> str:
    gates = cert.get("signoffStatus", {}).get("gates") or []
    rows = "".join(
        f"<tr><td>{g.get('gateType','')}</td><td>{g.get('signatureRef','')}</td>"
        f"<td>{g.get('attestedAtUtc','')}</td></tr>"
        for g in gates
    )
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"/>
<title>Integration Certificate - {cert.get('swift')}</title>
<style>
body{{font-family:Segoe UI,Arial,sans-serif;margin:2rem;color:#1a1a1a}}
h1{{color:#0b3d91}} table{{border-collapse:collapse;width:100%}}
td,th{{border:1px solid #ccc;padding:6px 10px;font-size:13px}}
th{{background:#eef3fb}}
</style></head><body>
<h1>SOVEREIGN INTEGRATION CERTIFICATE</h1>
<p><strong>{cert.get('bankName')}</strong> ({cert.get('swift')}) - corridor {cert.get('corridor')}</p>
<p>Certificate ID: {cert.get('certificateId')}<br/>
Issued: {cert.get('issuedAtUtc')} - Expires: {cert.get('expiresAtUtc')}<br/>
Correlation: {cert.get('correlationId')}<br/>
Audit passport: {cert.get('auditPassportRef') or '-'}</p>
<p>Signoff: {cert.get('signoffStatus',{}).get('satisfiedGates')}/{cert.get('signoffStatus',{}).get('totalGates')}
- orchestrate-all {cert.get('orchestrateAll',{}).get('phasesOk')}/{cert.get('orchestrateAll',{}).get('phasesTotal')}</p>
<table><thead><tr><th>Gate</th><th>Signature ref</th><th>Attested UTC</th></tr></thead>
<tbody>{rows}</tbody></table>
<p style="font-size:11px;color:#666">Hash: {cert.get('certificateHash')} - KoreNet sovereign stack evidence pack</p>
</body></html>"""


def discover_bics(include_fleet: bool) -> List[str]:
    bics: List[str] = []
    if include_fleet and SIGNOFF_ROOT.is_dir():
        for d in sorted(SIGNOFF_ROOT.iterdir()):
            if d.is_dir() and BIC_RE.match(d.name.upper()):
                bics.append(d.name.upper())
    for b in PRIORITY_BICS:
        if b not in bics:
            bics.append(b)
    return sorted(set(bics))


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate sovereign integration certificates")
    parser.add_argument("--swift", action="append", help="BIC to generate (repeatable)")
    parser.add_argument("--priority-only", action="store_true", help="Only PRIORITY_BICS list")
    parser.add_argument("--fleet", action="store_true", help="Include all signoff_overrides BICs")
    parser.add_argument("--no-html", action="store_true")
    parser.add_argument(
        "--all-with-topology",
        action="store_true",
        help="Regenerate certs for BICs with integration_certificate dir and account topology YAML",
    )
    args = parser.parse_args()

    if args.swift:
        bics = [_normalize_bic(s) for s in args.swift]
    elif args.all_with_topology:
        bics = discover_bics_with_topology()
    elif args.priority_only:
        bics = PRIORITY_BICS
    else:
        bics = discover_bics(include_fleet=args.fleet or not args.priority_only)

    summary: List[Dict[str, Any]] = []
    topology_report_rows: List[Dict[str, Any]] = []
    for swift in bics:
        try:
            cert = build_certificate(swift, write_html=not args.no_html)
            topo = cert.get("topology") or {}
            row = {
                "swift": swift,
                "certificateId": cert["certificateId"],
                "ok8of8": cert["signoffStatus"]["ok8of8"],
                "path": _rel_repo(CERT_ROOT / swift),
                "topologyApplied": bool(topo),
                "topologyPngApplied": bool(topo.get("topologyPngPath")),
                "treasuryAccountNumber": topo.get("treasuryAccountNumber"),
            }
            summary.append(row)
            if args.all_with_topology or args.swift:
                topology_report_rows.append(row)
            print(
                f"[ok] {swift} -> {cert['certificateId']} ok8of8={cert['signoffStatus']['ok8of8']} "
                f"topology={'yes' if topo else 'no'}"
            )
        except Exception as exc:
            summary.append({"swift": swift, "error": str(exc)})
            topology_report_rows.append({
                "swift": swift,
                "error": str(exc),
                "topologyApplied": False,
                "topologyPngApplied": False,
            })
            print(f"[fail] {swift}: {exc}")

    if args.all_with_topology or (args.swift and topology_report_rows):
        enriched = [r for r in topology_report_rows if r.get("topologyApplied") and "error" not in r]
        report_path = CERT_ROOT / "topology_enrichment_report.json"
        report_path.write_text(
            json.dumps(
                {
                    "generatedAtUtc": _utc_now(),
                    "enrichedCount": len(enriched),
                    "totalProcessed": len(topology_report_rows),
                    "priorityBics": TOPOLOGY_PRIORITY_BICS,
                    "banks": topology_report_rows,
                },
                indent=2,
            ),
            encoding="utf-8",
        )
        print(f"[report] {_rel_repo(report_path)} enriched={len(enriched)}")

    index_path = CERT_ROOT / "index.json"
    CERT_ROOT.mkdir(parents=True, exist_ok=True)
    index_path.write_text(
        json.dumps({"generatedAtUtc": _utc_now(), "banks": summary}, indent=2),
        encoding="utf-8",
    )
    print(json.dumps({"index": _rel_repo(index_path), "count": len(summary)}, indent=2))
    return 0 if all("error" not in s for s in summary) else 1


if __name__ == "__main__":
    raise SystemExit(main())
