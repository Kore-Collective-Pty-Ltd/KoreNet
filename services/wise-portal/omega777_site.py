"""KoreNet Wise Portal — omega-777 site shell (wise.korenet.cloud).

Implements the siteUpdates contract from the wise-omega-777 production
release package:

  * Simple mode: SEND / TRACK / FIX / MORE
  * Admin mode: full sidebar — send, sendControls, paymentRails,
    currencies, funding, repair, monitor, certification
  * Responsive posture:
        desktop — persistent Simple/Admin shell with full Admin sidebar
        tablet  — collapsible Admin navigation
        mobile  — drawer navigation with ADMIN / DIAGNOSE / SIMPLE actions

Everything here is a *surface*: navigation, configuration display, and
validation wiring. Nothing in this module executes payments, moves funds,
or mutates provider state — governed actions link out to the platform's
approved automation paths. Locked controls (e.g. Evidence Capture LOCKED)
render as locked, never as silent bypasses.

Register once, right after ``app = Flask(__name__)``:

    from omega777_site import register_omega777_site
    register_omega777_site(app)

provides:
  * GET  /api/wise/portal/site-config                  — full site contract JSON
  * GET  /api/wise/portal/omega777/capabilities        — certification evidence catalogue
  * GET  /api/wise/portal/omega777/capabilities/<id>   — capability drill-down evidence
  * POST /api/wise/portal/omega777/evidence/reload     — artifact reload with receipt
  * GET  /api/wise/portal/repair/spec                  — repair engine taxonomy (AR-1..4)
  * POST /api/wise/portal/repair/classify              — non-executing repair triage
  * render_shell()                                     — HTML for the "/" route
"""

from __future__ import annotations

import hashlib
import json
import os
import threading
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, Optional

from flask import Flask, has_request_context, jsonify, request  # type: ignore

SITE_VERSION = "7.7.7"
RELEASE_ID = "wise-omega-777-prod"

# ── Site contract (mirrors the omega-777 release package siteUpdates) ───────

SIMPLE_MODE = ["SEND", "TRACK", "FIX", "MORE"]

ADMIN_MODE: Dict[str, Any] = {
    "send": [
        "New Transfer",
        "Beneficiaries",
        "Quote / FX",
        "Review & Send",
        "Track / Receipts",
    ],
    "sendControls": [
        "Auto Validate",
        "Beneficiary Validate",
        "Live Quote",
        "Auto Route",
        "Reserve Funds",
        "Escrow When Required",
        "Auto Reconcile",
        "Evidence Capture LOCKED",
    ],
    "paymentRails": [
        "Wise",
        "ISO 20022",
        "SWIFT / CBPR+",
        "ACH",
        "Fedwire",
        "EFT",
        "RTGS",
        "USETTLE",
        "DLT Bridge",
        "Book Transfer",
    ],
    "currencies": ["All", "Transfer", "Balance", "Send", "Receive", "Hold"],
    "funding": [
        "Balances / Accounts",
        "Funding Sources",
        "Royal Vaults",
        "Escrow",
        "Reservations",
    ],
    "receive": [
        "Account Details",
        "Receive Currencies",
        "Inbound Instructions",
        "Inbound Status",
        "Inbound Reconciliation",
    ],
    "repair": [
        "Diagnose",
        "Repair Cases",
        "Webhook Recovery",
        "Safe Retry",
        "State Resync",
        "Route Recovery",
        "Reservation Recovery",
        "Ledger Check",
        "Reconciliation",
        "Exceptions",
        "Quarantine",
    ],
    "monitor": [
        "Live Transfers",
        "Wise",
        "Orchestrator",
        "Vault",
        "Escrow",
        "USETTLE",
        "EventBus",
        "KoreLedger",
        "Reconciliation",
        "Alerts",
    ],
    "certification": [
        "WISE-T01-T13",
        "CAP-001-CAP-077",
        "Evidence",
        "Retests",
        "Build / Version",
    ],
    "omega777": [
        "Tier Command",
        "Capability Catalogue",
        "Capability Drilldown",
        "Apex Elite Control",
        "Evidence & Blockers",
    ],
}

OMEGA777_NAMED_CAPABILITIES = [
    "OmegaInfinity",
    "OmegaOmega",
    "OmegaUltra",
    "OmegaPrime",
    "OmegaFull",
    "OmegaFinal",
    "OmegaCelestial",
    "OmegaTranscendental",
    "Omega777",
    "OmegaSovereign",
    "OmegaAssurance",
    "OmegaEternal",
    "OmegaSupreme",
    "OmegaQuantum",
]

_TIER_LABELS = {
    20: "Omega-20",
    30: "Omega-30",
    40: "Omega-40",
    50: "Omega-50",
    60: "Advanced",
}

RESPONSIVE = {
    "desktop": "persistent Simple/Admin shell with full Admin sidebar",
    "tablet": "collapsible Admin navigation",
    "mobile": "drawer navigation with ADMIN, DIAGNOSE, SIMPLE actions",
}

# ── Repair engine taxonomy (omega-777 spec, read-only surface) ──────────────

REPAIR_ENGINE = {
    "classes": {
        "AR-1": "AUTO_SAFE",
        "AR-2": "AUTO_CONDITIONAL",
        "AR-3": "HUMAN_REQUIRED",
        "AR-4": "PROHIBITED",
    },
    "lifecycle": [
        "DETECT",
        "DIAGNOSE",
        "CLASSIFY",
        "REPAIR",
        "VERIFY",
        "RETEST",
        "EVIDENCE",
        "PASS_ELIGIBLE",
    ],
    "autoSafeActions": [
        "refresh currency catalogue",
        "refresh profile/corridor availability",
        "renew expired quote",
        "reload authoritative configuration",
        "recover provider status",
        "deduplicate event",
        "replay idempotent EventBus event",
        "rerun monitoring probe",
        "rerun reconciliation",
        "rerun certification test",
    ],
    "conditionalActions": [
        "safe retry",
        "controlled route failover",
        "reservation release",
        "provider-state resynchronization",
        "restore authoritative vault mapping",
    ],
    "humanRequired": [
        "beneficiary correction",
        "funding-source substitution",
        "limit resolution",
        "ambiguous provider outcome",
        "unexplained ledger discrepancy",
    ],
    "prohibited": [
        "fabricate finality",
        "force reconciliation to zero",
        "manufacture ledger entries",
        "disable audit/idempotency",
        "change amount or currency automatically",
        "bypass authorization or screening",
    ],
    "repairDoesNotEqualPass": True,
}

LOCKED_PRODUCTION_INTEGRITY = {
    "evidenceCapture": True,
    "idempotencyProtection": True,
    "duplicatePaymentProtection": True,
    "externalFinalityVerification": True,
    "ledgerVerification": True,
    "zeroVarianceReconciliation": True,
    "auditTrail": True,
    "finalityRule": "externalFinalityVerified && ledgerPostingVerified "
    "&& reconciliationVariance == 0.00",
    "manualOverrideAllowed": False,
}


def site_config() -> Dict[str, Any]:
    return {
        "releaseId": RELEASE_ID,
        "version": SITE_VERSION,
        "system": "wise.korenet.cloud",
        "simpleMode": SIMPLE_MODE,
        "adminMode": ADMIN_MODE,
        "responsive": RESPONSIVE,
        "repairEngine": REPAIR_ENGINE,
        "lockedProductionIntegrity": LOCKED_PRODUCTION_INTEGRITY,
    }


def _correlation_id() -> str:
    if has_request_context():
        return request.headers.get("X-Correlation-Id") or str(uuid.uuid4())
    return str(uuid.uuid4())


# ── Omega capability evidence plane ─────────────────────────────────────────
# The portal reads the generated certification artifact as evidence. It does
# not infer certification from repository intent and it does not call banks,
# clusters or external agents from this surface.

_CERT_LOCK = threading.Lock()
_CERT_CACHE: Dict[str, Any] = {}


def _utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


def _certification_candidates() -> list[str]:
    here = os.path.dirname(os.path.abspath(__file__))
    return [
        os.environ.get("OMEGA_CAPABILITY_CERTIFICATION_PATH", ""),
        os.path.join(
            here,
            "..",
            "..",
            "config",
            "supernodes",
            "omega-capability-certification.v1.json",
        ),
        os.path.join(
            "/app", "config", "supernodes", "omega-capability-certification.v1.json"
        ),
    ]


def _certification_path() -> str:
    for candidate in _certification_candidates():
        if candidate and os.path.isfile(candidate):
            return os.path.abspath(candidate)
    return ""


def load_omega_certification(force: bool = False) -> Dict[str, Any]:
    """Load the certification artifact, retaining honest load provenance.

    The artifact is a snapshot of evidence, not a claim of live finality. A
    missing or unreadable artifact yields an explicit UNAVAILABLE state rather
    than an empty-but-green catalogue.
    """
    global _CERT_CACHE
    with _CERT_LOCK:
        if _CERT_CACHE and not force:
            return _CERT_CACHE
        path = _certification_path()
        if not path:
            _CERT_CACHE = {
                "state": "UNAVAILABLE",
                "error": "omega capability certification artifact not found",
                "path": None,
                "loadedAt": _utcnow(),
                "document": {
                    "summary": {
                        "repositoryCatalogue": 0,
                        "deployedCatalogue": 0,
                        "liveConverged": False,
                        "byCertification": {},
                        "byLiveState": {},
                    },
                    "capabilities": [],
                    "supernodes": [],
                    "blockers": [],
                    "directiveNames": {},
                    "integration": {},
                    "host": {},
                    "sources": {},
                },
                "sha256": None,
            }
            return _CERT_CACHE
        try:
            with open(path, "rb") as fh:
                raw = fh.read()
            doc = json.loads(raw.decode("utf-8-sig"))
            _CERT_CACHE = {
                "state": "LOADED",
                "error": None,
                "path": path,
                "loadedAt": _utcnow(),
                "document": doc,
                "sha256": "sha256:" + hashlib.sha256(raw).hexdigest(),
                "bytes": len(raw),
            }
        except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
            _CERT_CACHE = {
                "state": "UNAVAILABLE",
                "error": f"omega capability certification artifact unreadable: {exc}",
                "path": path,
                "loadedAt": _utcnow(),
                "document": {
                    "summary": {},
                    "capabilities": [],
                    "supernodes": [],
                    "blockers": [],
                    "directiveNames": {},
                    "integration": {},
                    "host": {},
                    "sources": {},
                },
                "sha256": None,
            }
        return _CERT_CACHE


def _artifact_meta(loaded: Dict[str, Any]) -> Dict[str, Any]:
    doc = loaded["document"]
    return {
        "state": loaded["state"],
        "error": loaded.get("error"),
        "path": loaded.get("path"),
        "loadedAt": loaded.get("loadedAt"),
        "sha256": loaded.get("sha256"),
        "bytes": loaded.get("bytes"),
        "schema": doc.get("schema"),
        "generator": doc.get("generator"),
        "sources": doc.get("sources") or {},
    }


def _directive_reverse(doc: Dict[str, Any]) -> Dict[str, list[str]]:
    reverse: Dict[str, list[str]] = {}
    for directive_name, ids in (doc.get("directiveNames") or {}).items():
        for cap_id in ids or []:
            reverse.setdefault(cap_id, []).append(directive_name)
    return reverse


def _tier_label(tier: Any) -> str:
    try:
        return _TIER_LABELS.get(int(tier), f"Tier-{tier}")
    except (TypeError, ValueError):
        return f"Tier-{tier}"


def _public_capability(
    cap: Dict[str, Any], reverse: Dict[str, list[str]]
) -> Dict[str, Any]:
    cap_id = cap.get("catalogueId") or ""
    public = {
        **cap,
        "tierLabel": _tier_label(cap.get("tier")),
        "directiveNames": sorted(reverse.get(cap_id, [])),
    }
    if public.get("liveState") is None:
        # Null in the certification artifact means no deployed evidence was
        # found; expose the same derived state used by the artifact summary.
        public["liveState"] = "NotDeployed"
        public["liveStateEvidence"] = "ABSENT"
    else:
        public["liveStateEvidence"] = "PRESENT"
    return public


def _capability_summary(capabilities: list[Dict[str, Any]]) -> Dict[str, Any]:
    def count(key: str) -> Dict[str, int]:
        result: Dict[str, int] = {}
        for cap in capabilities:
            value = str(cap.get(key) or "UNKNOWN")
            result[value] = result.get(value, 0) + 1
        return dict(sorted(result.items()))

    tiers: Dict[str, Any] = {}
    for cap in capabilities:
        label = _tier_label(cap.get("tier"))
        row = tiers.setdefault(
            label,
            {
                "tier": cap.get("tier"),
                "total": 0,
                "byCertification": {},
                "byLiveState": {},
                "byVerification": {},
            },
        )
        row["total"] += 1
        for field, target in (
            ("certification", "byCertification"),
            ("liveState", "byLiveState"),
            ("verification", "byVerification"),
        ):
            value = str(cap.get(field) or "UNKNOWN")
            row[target][value] = row[target].get(value, 0) + 1

    return {
        "total": len(capabilities),
        "byCertification": count("certification"),
        "byLiveState": count("liveState"),
        "byVerification": count("verification"),
        "tiers": dict(sorted(tiers.items(), key=lambda kv: int(kv[1]["tier"] or 0))),
        # Omega777 is the release/command aggregate in this portal. The
        # canonical catalogue still stores the individual tier number on each
        # capability; this aggregate never rewrites that evidence.
        "omega777Tier": {
            "total": len(capabilities),
            "byCertification": count("certification"),
            "byLiveState": count("liveState"),
            "converged": len(capabilities) > 0
            and all(cap.get("certification") == "CERTIFIED" for cap in capabilities),
            "canonicalTierNote": "release aggregate over the canonical tiers, not a rewritten catalogue tier",
        },
    }


def _named_capability_presence(doc: Dict[str, Any]) -> list[Dict[str, Any]]:
    names = doc.get("directiveNames") or {}
    lowered = {str(k).lower(): (k, v) for k, v in names.items()}
    rows = []
    reverse = _directive_reverse(doc)
    capabilities = {
        c.get("catalogueId"): _public_capability(c, reverse)
        for c in doc.get("capabilities") or []
    }
    for name in OMEGA777_NAMED_CAPABILITIES:
        hit = lowered.get(name.lower())
        ids = list(hit[1] or []) if hit else []
        rows.append(
            {
                "name": hit[0] if hit else name,
                "present": bool(ids),
                "capabilityIds": ids,
                "entries": [capabilities.get(i) for i in ids if i in capabilities],
            }
        )
    return rows


def _filter_capabilities(doc: Dict[str, Any], args: Any) -> list[Dict[str, Any]]:
    reverse = _directive_reverse(doc)
    rows = [_public_capability(c, reverse) for c in doc.get("capabilities") or []]
    q = (args.get("q") or "").strip().lower()
    tier = (args.get("tier") or "").strip().lower()
    live_state = (args.get("liveState") or "").strip().lower()
    verification = (args.get("verification") or "").strip().lower()
    certification = (args.get("certification") or "").strip().lower()
    name = (args.get("name") or "").strip().lower()

    def keep(cap: Dict[str, Any]) -> bool:
        haystack = " ".join(
            [
                cap.get("catalogueId") or "",
                cap.get("name") or "",
                " ".join(cap.get("directiveNames") or []),
            ]
        ).lower()
        if q and q not in haystack:
            return False
        if (
            name
            and name not in (cap.get("name") or "").lower()
            and not any(name in d.lower() for d in cap.get("directiveNames") or [])
        ):
            return False
        if tier and tier not in {
            str(cap.get("tier")).lower(),
            (cap.get("tierLabel") or "").lower(),
        }:
            return False
        if live_state and (cap.get("liveState") or "").lower() != live_state:
            return False
        if verification and (cap.get("verification") or "").lower() != verification:
            return False
        if certification and (cap.get("certification") or "").lower() != certification:
            return False
        return True

    return sorted(
        [cap for cap in rows if keep(cap)],
        key=lambda c: (int(c.get("tier") or 0), c.get("catalogueId") or ""),
    )


def omega777_catalogue_payload(args: Any) -> Dict[str, Any]:
    loaded = load_omega_certification()
    doc = loaded["document"]
    all_caps = [
        _public_capability(c, _directive_reverse(doc))
        for c in doc.get("capabilities") or []
    ]
    filtered = _filter_capabilities(doc, args)
    return {
        "artifact": _artifact_meta(loaded),
        "host": doc.get("host") or {},
        "integration": doc.get("integration") or {},
        "summary": doc.get("summary") or {},
        "computedSummary": _capability_summary(all_caps),
        "namedCapabilities": _named_capability_presence(doc),
        "filters": {
            "q": args.get("q") or "",
            "tier": args.get("tier") or "",
            "liveState": args.get("liveState") or "",
            "verification": args.get("verification") or "",
            "certification": args.get("certification") or "",
            "name": args.get("name") or "",
        },
        "count": len(filtered),
        "capabilities": filtered,
        "supernodes": doc.get("supernodes") or [],
        "blockers": doc.get("blockers") or [],
        "correlationId": _correlation_id(),
    }


def _blocker_applies(blocker: Dict[str, Any], cap_id: str) -> bool:
    raw = str(blocker.get("capability") or "")
    tokens = {part.strip() for part in raw.split(",") if part.strip()}
    return "ALL" in tokens or cap_id in tokens


def omega777_capability_detail(cap_id: str) -> Optional[Dict[str, Any]]:
    loaded = load_omega_certification()
    doc = loaded["document"]
    reverse = _directive_reverse(doc)
    capability = None
    for cap in doc.get("capabilities") or []:
        if str(cap.get("catalogueId") or "").upper() == cap_id.upper():
            capability = _public_capability(cap, reverse)
            break
    if capability is None:
        return None
    exact_id = capability.get("catalogueId") or cap_id
    applicable = [
        sn
        for sn in doc.get("supernodes") or []
        if exact_id in (sn.get("capabilities") or [])
    ]
    blockers = [
        blocker
        for blocker in doc.get("blockers") or []
        if _blocker_applies(blocker, exact_id)
    ]
    related = [
        _public_capability(c, reverse)
        for c in doc.get("capabilities") or []
        if c.get("catalogueId") != exact_id
        and (
            c.get("name") == capability.get("name")
            or c.get("tier") == capability.get("tier")
        )
    ][:12]
    return {
        "artifact": _artifact_meta(loaded),
        "capability": capability,
        "host": doc.get("host") or {},
        "integration": doc.get("integration") or {},
        "applicableSupernodes": applicable,
        "blockers": blockers,
        "relatedCapabilities": related,
        "evidenceBoundary": "portal artifact and probe evidence only; bank finality, cluster state and external agent access are not fabricated",
        "correlationId": _correlation_id(),
    }


def _action_evidence(
    action: str, extra: Optional[Dict[str, Any]] = None
) -> Dict[str, Any]:
    env = {
        "correlationId": _correlation_id(),
        "actor": "wise-portal/omega777-site",
        "action": action,
        "at": _utcnow(),
    }
    if extra:
        env.update(extra)
    env["receiptHash"] = (
        "sha256:"
        + hashlib.sha256(json.dumps(env, sort_keys=True).encode("utf-8")).hexdigest()
    )
    return env


def classify_repair_action(action: str) -> Dict[str, Any]:
    action_text = (action or "").strip()
    lowered = action_text.lower()
    if not action_text:
        return {"valid": False, "errors": ["action is required"]}
    if len(action_text) > 500:
        return {"valid": False, "errors": ["action must be at most 500 characters"]}

    def match(key: str) -> Optional[str]:
        for candidate in REPAIR_ENGINE.get(key) or []:
            if candidate.lower() in lowered:
                return candidate
        return None

    prohibited = match("prohibited")
    if prohibited:
        classification, matched = "AR-4", prohibited
    else:
        human = match("humanRequired")
        conditional = match("conditionalActions")
        automatic = match("autoSafeActions")
        if human:
            classification, matched = "AR-3", human
        elif conditional:
            classification, matched = "AR-2", conditional
        elif automatic:
            classification, matched = "AR-1", automatic
        else:
            classification, matched = "AR-3", None

    return {
        "valid": True,
        "errors": [],
        "action": action_text,
        "classification": classification,
        "classificationLabel": REPAIR_ENGINE["classes"][classification],
        "matchedControl": matched,
        "executionAllowed": False,
        "executionPath": "governed runbook-executor only; classification here never executes repairs",
        "repairDoesNotEqualPass": True,
        "requiredNextState": (
            "HUMAN_REVIEW"
            if classification in ("AR-3", "AR-4")
            else "GOVERNED_RUNBOOK_REVIEW"
        ),
    }


def register_omega777_site(app: Flask, url_prefix: str = "/api/wise/portal") -> None:
    if getattr(app, "_omega777_site_registered", False):
        return
    app._omega777_site_registered = True  # type: ignore[attr-defined]

    @app.route(f"{url_prefix}/site-config")
    def _site_config():
        return jsonify({**site_config(), "correlationId": _correlation_id()})

    @app.route(f"{url_prefix}/omega777/capabilities")
    def _omega777_capabilities():
        return jsonify(omega777_catalogue_payload(request.args))

    @app.route(f"{url_prefix}/omega777/tiers")
    def _omega777_tiers():
        payload = omega777_catalogue_payload(request.args)
        return jsonify(
            {
                "artifact": payload["artifact"],
                "summary": payload["summary"],
                "computedSummary": payload["computedSummary"],
                "namedCapabilities": payload["namedCapabilities"],
                "blockers": payload["blockers"],
                "integration": payload["integration"],
                "correlationId": payload["correlationId"],
            }
        )

    @app.route(f"{url_prefix}/omega777/capabilities/<path:cap_id>")
    def _omega777_capability_detail(cap_id: str):
        detail = omega777_capability_detail(cap_id)
        if detail is None:
            return (
                jsonify(
                    {
                        "error": "capability not present in certification artifact",
                        "capabilityId": cap_id,
                        "correlationId": _correlation_id(),
                    }
                ),
                404,
            )
        return jsonify(detail)

    @app.route(f"{url_prefix}/omega777/evidence/reload", methods=["POST"])
    def _omega777_evidence_reload():
        loaded = load_omega_certification(force=True)
        meta = _artifact_meta(loaded)
        status = 200 if loaded["state"] == "LOADED" else 503
        return (
            jsonify(
                {
                    "reloaded": loaded["state"] == "LOADED",
                    "artifact": meta,
                    "summary": (loaded["document"].get("summary") or {}),
                    "evidence": _action_evidence(
                        "reload-omega777-certification-artifact",
                        {
                            "artifactState": loaded["state"],
                            "artifactHash": meta.get("sha256"),
                        },
                    ),
                }
            ),
            status,
        )

    @app.route(f"{url_prefix}/repair/spec")
    def _repair_spec():
        return jsonify(
            {
                "repairEngine": REPAIR_ENGINE,
                "lockedProductionIntegrity": LOCKED_PRODUCTION_INTEGRITY,
                "executionPath": "governed runbook-executor only; "
                "this surface never executes repairs",
                "correlationId": _correlation_id(),
            }
        )

    @app.route(f"{url_prefix}/repair/classify", methods=["POST"])
    def _repair_classify():
        body = request.get_json(silent=True) or {}
        result = classify_repair_action(str(body.get("action") or ""))
        status = 200 if result["valid"] else 400
        return (
            jsonify(
                {
                    **result,
                    "evidence": _action_evidence(
                        "classify-repair-action",
                        {
                            "classification": result.get("classification"),
                            "valid": result["valid"],
                        },
                    ),
                }
            ),
            status,
        )


# ── HTML shell ─────────────────────────────────────────────────────────────

_SHELL_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>KoreNet Wise — Omega 7.7.7</title>
<style>
:root{--bg:#050810;--panel:#0d1117;--card:#161b22;--line:#30363d;
--teal:#00b9a7;--blue:#58a6ff;--txt:#e6edf3;--dim:#8b949e;--ok:#3fb950;
--warn:#d29922;--bad:#f85149}
*{margin:0;padding:0;box-sizing:border-box}
body{font-family:system-ui,-apple-system,sans-serif;background:var(--bg);
color:var(--txt);min-height:100vh}
.topbar{display:flex;align-items:center;gap:16px;background:var(--panel);
border-bottom:1px solid var(--line);padding:12px 20px;position:sticky;top:0;z-index:30}
.topbar h1{font-size:17px;color:var(--teal);letter-spacing:2px}
.topbar .rel{font-size:11px;color:var(--dim);margin-left:auto}
.mode-toggle{display:flex;border:1px solid var(--line);border-radius:8px;overflow:hidden}
.mode-toggle button{background:transparent;border:0;color:var(--dim);
padding:7px 18px;font-size:12px;font-weight:700;letter-spacing:1px;cursor:pointer}
.mode-toggle button.active{background:var(--teal);color:#03201c}
.burger{display:none;background:transparent;border:1px solid var(--line);
color:var(--txt);border-radius:8px;padding:7px 12px;font-size:15px;cursor:pointer}
.layout{display:flex;min-height:calc(100vh - 53px)}
.sidebar{width:236px;flex:0 0 236px;background:var(--panel);
border-right:1px solid var(--line);padding:14px 0;overflow-y:auto}
.sidebar .grp{padding:4px 0}
.sidebar .grp h3{font-size:10px;letter-spacing:1.6px;color:var(--dim);
text-transform:uppercase;padding:8px 18px 4px}
.sidebar .item{display:block;width:100%;text-align:left;background:none;
border:0;border-left:3px solid transparent;color:var(--txt);font-size:13px;
padding:8px 18px;cursor:pointer}
.sidebar .item:hover{background:#1c2330}
.sidebar .item.active{border-left-color:var(--teal);background:#12241f;color:var(--teal)}
.sidebar .item .lock{font-size:10px;color:var(--warn);margin-left:6px}
.simple-nav{display:none;gap:8px;padding:10px 20px;background:var(--panel);
border-bottom:1px solid var(--line)}
.simple-nav .item{flex:1;text-align:center;background:var(--card);
border:1px solid var(--line);border-radius:10px;color:var(--txt);
font-size:14px;font-weight:700;letter-spacing:1px;padding:16px 0;cursor:pointer}
.simple-nav .item.active{border-color:var(--teal);color:var(--teal)}
.content{flex:1;padding:24px 28px;max-width:1180px}
.card{background:var(--card);border:1px solid var(--line);border-radius:10px;
padding:20px;margin-bottom:18px}
.card h2{font-size:15px;color:var(--blue);margin-bottom:10px}
.muted{color:var(--dim);font-size:13px}
.tag{display:inline-block;background:#0d2244;color:var(--blue);padding:4px 10px;
border-radius:12px;font-size:11px;margin:4px 4px 0 0}
.tag.lock{background:#2a1e07;color:var(--warn)}
.pill{display:inline-block;padding:3px 9px;border-radius:10px;font-size:11px;
font-weight:700}
.pill.ok{background:#0d2b16;color:var(--ok)}
.pill.warn{background:#2a1e07;color:var(--warn)}
.pill.info{background:#0d2244;color:var(--blue)}
ul.spec{list-style:none}
ul.spec li{padding:5px 0;border-bottom:1px dashed #21262d;font-size:13px}
ul.spec li:last-child{border-bottom:0}
.grid2{display:grid;grid-template-columns:1fr 1fr;gap:18px}
.grid3{display:grid;grid-template-columns:repeat(3,1fr);gap:14px}
input,select{background:#0d1117;border:1px solid var(--line);border-radius:8px;
color:var(--txt);padding:9px 12px;font-size:13px;width:100%}
label{display:block;font-size:11px;color:var(--dim);margin:10px 0 4px;
letter-spacing:.6px;text-transform:uppercase}
button.go{background:var(--teal);border:0;color:#03201c;font-weight:700;
padding:10px 20px;border-radius:8px;margin-top:14px;cursor:pointer;font-size:13px}
.result{margin-top:14px;font-size:13px;padding:12px;border-radius:8px;display:none}
.result.pass{display:block;background:#0d2b16;color:var(--ok)}
.result.fail{display:block;background:#2b0d10;color:var(--bad)}
.result.uncheck{display:block;background:#2a1e07;color:var(--warn)}
.result pre{margin-top:8px;font-size:11px;color:var(--dim);white-space:pre-wrap}
.stat-grid{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:12px;margin:12px 0}
.stat{background:#0d1117;border:1px solid var(--line);border-radius:10px;padding:14px}
.stat .num{font-size:24px;font-weight:800;color:var(--teal)}
.stat .lbl{font-size:11px;color:var(--dim);letter-spacing:.8px;text-transform:uppercase}
.toolbar{display:grid;grid-template-columns:2fr 1fr 1fr 1fr auto auto;gap:10px;align-items:end;margin:12px 0}
.toolbar button,.small-btn{background:#0d2244;border:1px solid #1f6feb;color:var(--blue);border-radius:8px;padding:9px 12px;font-size:12px;font-weight:700;cursor:pointer}
.toolbar button:hover,.small-btn:hover{background:#12315f}
.table-wrap{overflow-x:auto;border:1px solid var(--line);border-radius:10px}
table.cap-table{width:100%;border-collapse:collapse;font-size:12px;background:#0d1117}
.cap-table th{text-align:left;color:var(--dim);font-size:10px;letter-spacing:1px;text-transform:uppercase;padding:10px;border-bottom:1px solid var(--line)}
.cap-table td{padding:9px 10px;border-bottom:1px solid #21262d;vertical-align:top}
.cap-table tr[data-cap]{cursor:pointer}
.cap-table tr[data-cap]:hover{background:#132033}
.mono{font-family:ui-monospace,SFMono-Regular,Consolas,monospace;font-size:11px}
.detail-grid{display:grid;grid-template-columns:1fr 1fr;gap:14px}
.kv{display:grid;grid-template-columns:170px 1fr;gap:6px;font-size:12px;padding:5px 0;border-bottom:1px dashed #21262d}
.kv b{color:var(--dim);font-weight:600}
pre.raw{background:#0d1117;border:1px solid var(--line);border-radius:8px;padding:12px;overflow:auto;font-size:11px;color:#a5d6ff;max-height:420px}
details{border:1px solid var(--line);border-radius:8px;padding:10px;margin-top:10px;background:#101720}
summary{cursor:pointer;color:var(--blue);font-weight:700;font-size:12px}
.notice{border:1px solid #624a09;background:#201a09;color:#ffd977;border-radius:8px;padding:10px;font-size:12px;margin:10px 0}
.errorbox{border:1px solid #7a2e35;background:#2b0d10;color:#ffb3b8;border-radius:8px;padding:10px;font-size:12px;margin:10px 0}
.drawer-mask{display:none;position:fixed;inset:0;background:rgba(0,0,0,.6);z-index:40}
/* ── responsive ───────────────────────────────────────────────── */
@media(max-width:1100px){           /* tablet: collapsible admin nav */
  .sidebar{position:fixed;left:0;top:53px;bottom:0;transform:translateX(-100%);
    transition:transform .2s;z-index:45}
  .sidebar.open{transform:none}
  .burger{display:block}
  .drawer-mask.show{display:block}
}
@media(max-width:720px){            /* mobile: drawer + simple actions */
  .grid2,.grid3,.stat-grid,.detail-grid{grid-template-columns:1fr}
  .toolbar{grid-template-columns:1fr}
  .content{padding:16px}
}
body.simple .sidebar{display:none}
body.simple .simple-nav{display:flex}
body.simple .burger{display:none!important}
</style>
</head>
<body>
<header class="topbar">
  <button class="burger" id="burger" aria-label="menu">&#9776;</button>
  <h1>KORENET WISE</h1>
  <div class="mode-toggle" id="modeToggle">
    <button data-mode="simple" class="active">SIMPLE</button>
    <button data-mode="admin">ADMIN</button>
    <button data-mode="diagnose">DIAGNOSE</button>
  </div>
  <span class="rel">omega-777 &middot; v{{ version }}</span>
</header>

<nav class="simple-nav" id="simpleNav"></nav>

<div class="layout">
  <aside class="sidebar" id="sidebar"></aside>
  <main class="content" id="content"></main>
</div>
<div class="drawer-mask" id="mask"></div>

<script>
const CFG = __SITE_CONFIG__;
const $ = s => document.querySelector(s);
const state = {mode:'simple', group:null, item:null, simple:'SEND'};

function el(t,c,txt){const e=document.createElement(t);if(c)e.className=c;
  if(txt!==undefined)e.textContent=txt;return e}

function buildSimple(){
  const nav=$('#simpleNav');nav.innerHTML='';
  CFG.simpleMode.forEach(k=>{
    const b=el('button','item'+(state.simple===k?' active':''),k);
    b.onclick=()=>{state.simple=k;buildSimple();render()};nav.appendChild(b)});
}

function buildSidebar(){
  const sb=$('#sidebar');sb.innerHTML='';
  Object.entries(CFG.adminMode).forEach(([g,items])=>{
    const grp=el('div','grp');
    grp.appendChild(el('h3',null,g.replace(/([A-Z])/g,' $1')));
    items.forEach(it=>{
      const locked=/LOCKED$/i.test(it);
      const b=el('button','item'+(state.group===g&&state.item===it?' active':''));
      b.innerHTML=it.replace(/ LOCKED$/,'')+(locked?'<span class="lock">&#128274;</span>':'');
      b.onclick=()=>{state.group=g;state.item=it;sb.classList.remove('open');
        $('#mask').classList.remove('show');buildSidebar();render()};
      grp.appendChild(b)});
    sb.appendChild(grp)});
}

function setMode(m){
  state.mode=m;
  document.body.classList.toggle('simple',m==='simple');
  document.querySelectorAll('#modeToggle button').forEach(b=>
    b.classList.toggle('active',b.dataset.mode===m));
  if(m==='diagnose'){document.body.classList.remove('simple');renderDiagnose();return}
  if(m==='admin'&&!state.group){state.group='send';state.item=CFG.adminMode.send[0]}
  buildSidebar();render();
}

async function fetchJSON(u,o){try{const r=await fetch(u,o);return await r.json()}
  catch(e){return{error:String(e)}}}

function li(t){const l=el('li',null,t);return l}

function card(title,...kids){const c=el('div','card');c.appendChild(el('h2',null,title));
  kids.forEach(k=>c.appendChild(k));return c}

function tag(t,cls){return el('span','tag'+(cls?' '+cls:''),t)}
function esc(v){return String(v??'').replace(/[&<>'"]/g,ch=>({'&':'&amp;','<':'&lt;','>':'&gt;',"'":'&#39;','"':'&quot;'}[ch]))}
function pillFor(v){
  const s=String(v||'UNKNOWN');
  const cls=/CERTIFIED|^OK$|^LIVE$|^READY$|^LOADED$|^Verified$/i.test(s)?'ok':/NOT|UNAVAILABLE|BLOCKED|FAIL|NotDeployed/i.test(s)?'warn':'info';
  return '<span class="pill '+cls+'">'+esc(s)+'</span>';
}
function countText(obj){
  const entries=Object.entries(obj||{});
  return entries.length?entries.map(([k,v])=>esc(k)+': '+esc(v)).join(' · '):'none';
}
function kvRows(rows){
  return rows.map(([k,v])=>'<div class="kv"><b>'+esc(k)+'</b><span>'+(typeof v==='string'?esc(v):v)+'</span></div>').join('');
}
function statCard(label,value,sub){
  return '<div class="stat"><div class="num">'+esc(value)+'</div><div class="lbl">'+esc(label)+'</div>'+(sub?'<div class="muted" style="margin-top:6px">'+esc(sub)+'</div>':'')+'</div>';
}
function capPills(cap){
  return pillFor(cap.liveState)+' '+pillFor(cap.verification)+' '+pillFor(cap.certification);
}
function omegaQuery(){
  const f=state.omegaFilter||{};
  const p=new URLSearchParams();
  ['q','tier','liveState','verification','certification','name'].forEach(k=>{if(f[k])p.set(k,f[k])});
  const s=p.toString();return s?'?'+s:'';
}
async function loadOmegaCaps(){
  return await fetchJSON('/api/wise/portal/omega777/capabilities'+omegaQuery());
}
function capTable(caps){
  if(!caps||!caps.length)return '<div class="notice">No capabilities match the current evidence filter.</div>';
  return '<div class="table-wrap"><table class="cap-table"><thead><tr>'+
    '<th>Capability</th><th>Tier</th><th>Live</th><th>Verification</th><th>Certification</th><th>Reasons</th>'+
    '</tr></thead><tbody>'+caps.map(c=>'<tr data-cap="'+esc(c.catalogueId)+'">'+
      '<td><b>'+esc(c.name)+'</b><div class="mono">'+esc(c.catalogueId)+'</div><div class="muted">'+esc((c.directiveNames||[]).join(', '))+'</div></td>'+
      '<td>'+esc(c.tierLabel||c.tier)+'</td><td>'+pillFor(c.liveState)+'</td><td>'+pillFor(c.verification)+'</td><td>'+pillFor(c.certification)+'</td>'+
      '<td class="muted">'+esc((c.reasons||[]).join('; ')||'—')+'</td></tr>').join('')+
    '</tbody></table></div>';
}
function bindCapRows(root){
  root.querySelectorAll('tr[data-cap]').forEach(row=>row.onclick=()=>{
    state.selectedCapability=row.dataset.cap;state.item='Capability Drilldown';render();
  });
}
async function reloadOmegaEvidence(out){
  out.innerHTML='<div class="notice">Reloading certification artifact…</div>';
  const r=await fetchJSON('/api/wise/portal/omega777/evidence/reload',{method:'POST',headers:{'Content-Type':'application/json'},body:'{}'});
  out.innerHTML='<div class="'+(r.reloaded?'result pass':'result fail')+'">'+
    esc(r.reloaded?'Artifact reloaded':'Artifact reload failed')+'<pre>'+esc(JSON.stringify(r,null,2))+'</pre></div>';
  return r;
}

function transferPreflightCard(){
  const c=el('div','card');
  c.innerHTML='<h2>Transfer preflight validation</h2>'+
    '<p class="muted">Real non-executing validation against staged currency controls. It never submits a payment and never claims rail finality.</p>'+
    '<form id="transfer-preflight"><div class="toolbar" style="grid-template-columns:1fr 1fr 1fr 1fr auto">'+
    '<span><label>currency</label><input name="currency" maxlength="3" placeholder="ZAR" required></span>'+
    '<span><label>amount</label><input name="amount" type="number" min="0" step="0.01" placeholder="100.00" required></span>'+
    '<span><label>rail</label><select name="rail">'+CFG.adminMode.paymentRails.map(r=>'<option>'+esc(r)+'</option>').join('')+'</select></span>'+
    '<span><label>beneficiary reference</label><input name="beneficiaryReference" placeholder="beneficiary / invoice ref" required></span>'+
    '<button type="submit">Validate</button></div></form><div class="result" id="preflight-result"></div>';
  const form=c.querySelector('#transfer-preflight'),out=c.querySelector('#preflight-result');
  form.onsubmit=async e=>{
    e.preventDefault();out.className='result';out.style.display='block';out.textContent='Validating…';
    const fd=new FormData(form);
    const body={currency:fd.get('currency'),amount:fd.get('amount'),rail:fd.get('rail'),beneficiaryReference:fd.get('beneficiaryReference')};
    const r=await fetchJSON('/api/wise/portal/transfer/preflight',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
    const ok=r.inputValid&&r.controlValid;
    out.className='result '+(ok?'pass':'fail');
    out.innerHTML=esc(ok?'Input and controls valid — execution remains governed':'Preflight blocked or invalid')+
      '<pre>'+esc(JSON.stringify({errors:r.errors,controlViolations:r.controlViolations,executionEligible:r.executionEligible,executionPath:r.executionPath,railVerification:r.railVerification,evidence:r.evidence},null,2))+'</pre>';
  };
  return c;
}

function currencyControlCard(){
  const c=el('div','card');
  c.innerHTML='<h2>Currency control override — staged, evidence-bearing</h2>'+
    '<p class="muted">Loads effective controls and stages validated overrides. Routing-affecting changes remain governance-flagged; no provider state is written here.</p>'+
    '<form id="ccy-load" class="toolbar" style="grid-template-columns:1fr auto"><span><label>currency</label><input name="currency" maxlength="3" value="ZAR"></span><button type="submit">Load controls</button></form>'+
    '<form id="ccy-form"><div class="grid3">'+
    '<span><label>enabled</label><select name="enabled"><option value="true">true</option><option value="false">false</option></select></span>'+
    '<span><label>send enabled</label><select name="sendEnabled"><option value="true">true</option><option value="false">false</option></select></span>'+
    '<span><label>automatic route</label><select name="automaticRoute"><option value="true">true</option><option value="false">false</option></select></span>'+
    '<span><label>minimum amount</label><input name="minimumAmount" type="number" min="0" step="0.01"></span>'+
    '<span><label>maximum amount</label><input name="maximumAmount" type="number" min="0" step="0.01"></span>'+
    '<span><label>failover policy</label><select name="failoverPolicy"><option>CONTROLLED</option><option>NONE</option><option>MANUAL_ONLY</option></select></span>'+
    '</div><label>preferred rail</label><select name="preferredRail"><option value="">none</option>'+CFG.adminMode.paymentRails.map(r=>'<option>'+esc(r)+'</option>').join('')+'</select>'+
    '<button class="go" type="submit">Stage override</button></form><div class="result" id="ccy-result"></div><details><summary>Effective control evidence</summary><pre class="raw" id="ccy-json">load a currency</pre></details>';
  let ccy='ZAR';
  const loadForm=c.querySelector('#ccy-load'),form=c.querySelector('#ccy-form'),out=c.querySelector('#ccy-result'),raw=c.querySelector('#ccy-json');
  async function load(){
    const r=await fetchJSON('/api/wise/portal/currency/controls/'+encodeURIComponent(ccy));
    raw.textContent=JSON.stringify(r,null,2);
    if(r.controls){['enabled','sendEnabled','automaticRoute','minimumAmount','maximumAmount','failoverPolicy','preferredRail'].forEach(k=>{
      const field=form.elements[k];if(!field)return;const v=r.controls[k];field.value=v===null||v===undefined?'':String(v);
    })}
  }
  loadForm.onsubmit=e=>{e.preventDefault();ccy=(new FormData(loadForm).get('currency')||'').toUpperCase();load()};
  form.onsubmit=async e=>{
    e.preventDefault();const fd=new FormData(form);
    const bool=x=>x==='true';
    const num=x=>x===''?null:Number(x);
    const body={enabled:bool(fd.get('enabled')),sendEnabled:bool(fd.get('sendEnabled')),automaticRoute:bool(fd.get('automaticRoute')),
      minimumAmount:num(fd.get('minimumAmount')),maximumAmount:num(fd.get('maximumAmount')),failoverPolicy:fd.get('failoverPolicy'),preferredRail:fd.get('preferredRail')||null};
    const r=await fetchJSON('/api/wise/portal/currency/controls/'+encodeURIComponent(ccy),{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
    out.className='result '+(r.staged?'pass':'fail');
    out.innerHTML=esc(r.staged?'Override staged':'Override rejected')+'<pre>'+esc(JSON.stringify(r,null,2))+'</pre>';
    load();
  };
  load();return c;
}

async function routingSpecCard(){
  const data=await fetchJSON('/api/wise/portal/routing/spec');
  const c=el('div','card');
  if(data.error){c.appendChild(el('p','muted',data.error));return c}
  const u=el('ul','spec');
  (data.decisionInputs||[]).forEach(x=>u.appendChild(li('input — '+x)));
  Object.entries(data.rules||{}).forEach(([k,v])=>u.appendChild(li('rule — '+k+': '+v)));
  c.appendChild(el('h2',null,'Routing decision contract'));c.appendChild(u);return c;
}

function catalogueCard(){
  const c=el('div','card');
  c.innerHTML='<h2>Catalogue provenance drill-down</h2><form id="cat-form" class="toolbar" style="grid-template-columns:1fr auto"><span><label>catalogue</label><select name="kind"><option>transfer</option><option>balance</option></select></span><button type="submit">Fetch live proxy</button></form><div id="cat-out" class="result"></div>';
  const form=c.querySelector('#cat-form'),out=c.querySelector('#cat-out');
  form.onsubmit=async e=>{
    e.preventDefault();out.className='result';out.style.display='block';out.textContent='Fetching…';
    const kind=new FormData(form).get('kind');
    const r=await fetchJSON('/api/wise/portal/currency/catalogue/'+kind);
    out.className='result '+(r.state==='LIVE'?'pass':'uncheck');
    out.innerHTML=esc('state: '+(r.state||'UNKNOWN')+(r.reason?' — '+r.reason:''))+'<pre>'+esc(JSON.stringify(r.provenance||{},null,2))+'</pre>';
  };
  return c;
}

async function apexChannelCard(){
  const data=await fetchJSON('/api/apex-elite/channels');
  const c=el('div','card');c.appendChild(el('h2',null,'Apex Elite channels'));
  if(data.error){c.appendChild(el('p','muted',data.error));return c}
  const u=el('ul','spec');
  Object.entries(data.channels||{}).forEach(([k,v])=>{
    const configured=v.configured??v.graph_configured??v.connected??false;
    const row=li(k+' — '+(configured?'configured':'not configured'));
    row.appendChild(tag(configured?'LIVE':'UNCONFIGURED',configured?'':'lock'));u.appendChild(row)});
  c.appendChild(u);return c;
}

function summarizeEvidenceValue(v){
  if(v===null||v===undefined)return 'absent';
  if(Array.isArray(v))return v.length+' item'+(v.length===1?'':'s');
  if(typeof v==='object')return Object.keys(v).length+' fields';
  return String(v);
}
async function apexLiveCard(title,path){
  const data=await fetchJSON(path);
  const c=el('div','card');c.appendChild(el('h2',null,title));
  if(data.error){c.appendChild(el('p','muted','Live Apex Elite evidence unavailable: '+data.error));return c}
  const rows=Object.entries(data).filter(([k])=>!['generated_at','correlationId'].includes(k));
  if(!rows.length){c.appendChild(el('p','muted','Endpoint responded but exposed no evidence fields.'));return c}
  let html='<div class="table-wrap"><table class="cap-table"><thead><tr><th>Evidence field</th><th>Live summary</th><th>Drill down</th></tr></thead><tbody>';
  rows.forEach(([k,v])=>{
    html+='<tr><td><b>'+esc(k)+'</b></td><td>'+esc(summarizeEvidenceValue(v))+'</td>'+
      '<td><details><summary>inspect</summary><pre class="raw">'+esc(JSON.stringify(v,null,2))+'</pre></details></td></tr>';
  });
  html+='</tbody></table></div><div class="notice">Read-only live control-plane evidence from '+esc(path)+'. Mutating operations remain service-key gated outside the browser surface.</div>';
  const wrap=el('div');wrap.innerHTML=html;c.appendChild(wrap);return c;
}

function uetrTrackingCard(){
  const c=el('div','card');
  c.innerHTML='<h2>UETR tracking lookup</h2>'+
    '<p class="muted">Queries the live Apex Elite tracking control plane and the governed KoreNet API fallback. NOT_FOUND and UNAVAILABLE are shown honestly; no receipt or finality is fabricated.</p>'+
    '<form id="uetr-form" class="toolbar" style="grid-template-columns:2fr auto"><span><label>UETR</label><input name="uetr" pattern="[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}" placeholder="00000000-0000-0000-0000-000000000000" required></span><button type="submit">Track</button></form>'+
    '<div class="result" id="uetr-result"></div>';
  const form=c.querySelector('#uetr-form'),out=c.querySelector('#uetr-result');
  form.onsubmit=async e=>{
    e.preventDefault();out.className='result';out.style.display='block';out.textContent='Tracking…';
    const uetr=(new FormData(form).get('uetr')||'').trim();
    const r=await fetchJSON('/api/apex-elite/tracking/uetr/'+encodeURIComponent(uetr));
    const state=String(r.status||r.error||'UNKNOWN').toUpperCase();
    out.className='result '+(state==='NOT_FOUND'||state==='INVALID UETR FORMAT'?'uncheck':/error|unavailable|failed/i.test(state)?'fail':'pass');
    out.innerHTML=esc('status: '+state)+'<pre>'+esc(JSON.stringify(r,null,2))+'</pre>';
  };
  return c;
}

function repairClassifyCard(){
  const c=el('div','card');
  c.innerHTML='<h2>Repair action classification</h2>'+
    '<p class="muted">Classifies a proposed repair against the AR-1…AR-4 taxonomy. This is evidence-bearing triage only; it never executes a repair and never marks a case passed.</p>'+
    '<form id="repair-classify"><label>proposed action</label><input name="action" maxlength="500" placeholder="replay idempotent EventBus event" required><button class="go" type="submit">Classify</button></form><div class="result" id="repair-result"></div>';
  const form=c.querySelector('#repair-classify'),out=c.querySelector('#repair-result');
  form.onsubmit=async e=>{
    e.preventDefault();out.className='result';out.style.display='block';out.textContent='Classifying…';
    const action=new FormData(form).get('action')||'';
    const r=await fetchJSON('/api/wise/portal/repair/classify',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({action})});
    const cls=r.classification||'INVALID';
    out.className='result '+(cls==='AR-4'||!r.valid?'fail':cls==='AR-3'?'uncheck':'pass');
    out.innerHTML=esc(cls+' — '+(r.classificationLabel||'invalid input'))+'<pre>'+esc(JSON.stringify({matchedControl:r.matchedControl,requiredNextState:r.requiredNextState,executionAllowed:r.executionAllowed,executionPath:r.executionPath,errors:r.errors,evidence:r.evidence},null,2))+'</pre>';
  };
  return c;
}

async function certificationEvidenceCard(){
  const data=await fetchJSON('/api/wise/portal/omega777/tiers');
  const c=el('div','card');c.appendChild(el('h2',null,'Certification evidence — live artifact'));
  if(data.error){c.appendChild(el('p','muted',data.error));return c}
  const sum=data.summary||{},cs=data.computedSummary||{};
  const u=el('ul','spec');
  u.appendChild(li('repository catalogue: '+(sum.repositoryCatalogue??cs.total??0)));
  u.appendChild(li('deployed snapshot: '+(sum.deployedCatalogue??0)));
  u.appendChild(li('certification counts: '+countText(sum.byCertification)));
  u.appendChild(li('live counts: '+countText(sum.byLiveState)));
  u.appendChild(li('artifact: '+(((data.artifact||{}).sha256)||'unavailable')));
  c.appendChild(u);
  const stateRow=el('div','result '+(sum.liveConverged?'pass':'uncheck'),'liveConverged: '+String(sum.liveConverged)+' — evidence is explicit; absence is not a pass');
  c.appendChild(stateRow);
  const blockers=el('details');blockers.innerHTML='<summary>External-evidence blockers</summary><pre class="raw">'+esc(JSON.stringify(data.blockers||[],null,2))+'</pre>';
  c.appendChild(blockers);return c;
}

async function render(){
  const c=$('#content');c.innerHTML='';
  if(state.mode==='simple')return renderSimple(c);
  return renderAdmin(c);
}

// ── Live Wise send/receive surfaces (bound to KoreNet.API via portal proxy) ──

function wiseResult(c,r){
  c.className='result '+(r&&r.success?'pass':'fail');
  c.style.display='block';
  c.innerHTML='<pre>'+esc(JSON.stringify(r,null,2))+'</pre>';
}

function sendFlowCard(){
  const c=el('div','card');
  c.innerHTML=
    '<h2>New Transfer — live Wise flow</h2>'+
    '<p class="muted">Bound to the authenticated Wise API through KoreNet.API. Every step renders the real provider response; errors and disabled states are shown, never simulated.</p>'+
    '<form id="sf-corridor"><div class="toolbar" style="grid-template-columns:1fr 1fr 1fr 1fr auto">'+
    '<span><label>amount</label><input name="amount" type="number" min="0.01" step="0.01" required></span>'+
    '<span><label>source</label><input name="source" maxlength="3" placeholder="ZAR" required></span>'+
    '<span><label>target</label><input name="target" maxlength="3" placeholder="EUR" required></span>'+
    '<span><label>reference</label><input name="reference" placeholder="payment reference"></span>'+
    '<button type="submit">1 · Requirements</button></div></form>'+
    '<div id="sf-req"></div>'+
    '<form id="sf-beneficiary" style="display:none"><div class="grid3" id="sf-fields"></div>'+
    '<button class="go" type="submit">2 · Create beneficiary</button></form>'+
    '<div id="sf-bene-out"></div>'+
    '<div id="sf-quote-box" style="display:none"><button class="go" id="sf-quote-btn" type="button">3 · Get live quote</button>'+
    '<pre class="raw" id="sf-quote"></pre></div>'+
    '<div id="sf-send-box" style="display:none"><button class="go" id="sf-send-btn" type="button">4 · Review &amp; Send</button>'+
    '<pre class="raw" id="sf-send"></pre></div>'+
    '<div id="sf-status-box"><div class="toolbar" style="grid-template-columns:1fr auto"><span><label>transfer id</label><input id="sf-tid" placeholder="Wise transfer id"></span><button id="sf-status-btn" type="button">Track</button></div>'+
    '<pre class="raw" id="sf-status"></pre></div>';
  const st={recipientId:null,quote:null,corridor:null};
  const q=s=>c.querySelector(s);
  const out=q('#sf-req'),bOut=q('#sf-bene-out'),quoteBox=q('#sf-quote-box'),
        sendBox=q('#sf-send-box'),statusBox=q('#sf-status-box');

  q('#sf-corridor').onsubmit=async e=>{
    e.preventDefault();const fd=new FormData(e.target);
    const p=new URLSearchParams({source:fd.get('source'),target:fd.get('target'),sourceAmount:fd.get('amount')});
    out.innerHTML='<div class="notice">Loading provider account requirements…</div>';
    const r=await fetchJSON('/api/wise/portal/account-requirements?'+p);
    if(!r.success){out.innerHTML='<div class="errorbox">Account requirements unavailable: '+esc(r.message||JSON.stringify(r))+'</div>';return}
    // Wise returns an array of account-type requirement objects; render the first
    // usable type's fields dynamically — never hardcode bank identifiers.
    const types=Array.isArray(r.provider)?r.provider:[];
    if(!types.length){out.innerHTML='<div class="errorbox">Provider returned no recipient types for this corridor.</div>';return}
    const t=types[0];
    st.corridor={amount:Number(fd.get('amount')),source:String(fd.get('source')).toUpperCase(),
      target:String(fd.get('target')).toUpperCase(),reference:fd.get('reference')||'',type:t.type||'iban'};
    const fields=q('#sf-fields');fields.innerHTML='';
    (t.fields||[]).forEach(f=>{
      const name='sf-f-'+f.key;
      const wrap=el('span');
      wrap.innerHTML='<label>'+esc(f.name||f.key)+(f.required?' *':'')+'</label>'+
        '<input name="'+esc(name)+'" '+(f.required?'required':'')+' placeholder="'+esc(f.example||'')+'">';
      fields.appendChild(wrap);
    });
    if(!(t.fields||[]).some(f=>f.key==='accountHolderName')){
      const wrap=el('span');
      wrap.innerHTML='<label>account holder name *</label><input name="sf-f-accountHolderName" required>';
      fields.appendChild(wrap);
    }
    const bf=q('#sf-beneficiary');bf.style.display='block';
    out.innerHTML='<div class="result pass">Provider requirements loaded — '+esc(t.type||'account')+' type. Fill beneficiary details.</div>';
  };

  q('#sf-beneficiary').onsubmit=async e=>{
    e.preventDefault();const fd=new FormData(e.target);
    const details={};let holder='';
    q('#sf-fields').querySelectorAll('input').forEach(inp=>{
      const key=inp.name.replace('sf-f-','');
      if(key==='accountHolderName')holder=inp.value;else if(inp.value)details[key]=inp.value;
    });
    if(!holder)holder=details.accountHolderName||'';
    bOut.innerHTML='<div class="notice">Creating beneficiary via Wise…</div>';
    const r=await fetchJSON('/api/wise/portal/recipients',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({accountHolderName:holder,currency:st.corridor.target,type:st.corridor.type,details})});
    if(!r.success){bOut.innerHTML='<div class="errorbox">Beneficiary creation failed: '+esc(r.message||JSON.stringify(r.provider||r))+'</div>';return}
    st.recipientId=(r.provider&&(r.provider.id|| (Array.isArray(r.provider)?r.provider[0]&&r.provider[0].id:null)))||null;
    wiseResult(bOut,r);
    quoteBox.style.display='block';sendBox.style.display='block';
  };

  q('#sf-quote-btn').onclick=async()=>{
    const qd=q('#sf-quote');qd.textContent='Requesting live quote…';
    const r=await fetchJSON('/api/wise/portal/quote',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({amount:st.corridor.amount,sourceCurrency:st.corridor.source,targetCurrency:st.corridor.target})});
    q.textContent=JSON.stringify(r,null,2);st.quote=r;
  };

  c.querySelector('#sf-send-btn').onclick=async()=>{
    const s=c.querySelector('#sf-send');s.textContent='Submitting transfer…';
    const fd=new FormData(c.querySelector('#sf-corridor'));
    const holder=(document.querySelector('#sf-f-accountHolderName')||{}).value||'';
    const details={};q('#sf-fields').querySelectorAll('input').forEach(inp=>{
      const key=inp.name.replace('sf-f-','');if(key!=='accountHolderName'&&inp.value)details[key]=inp.value});
    const body={amount:st.corridor.amount,currency:st.corridor.target,
      recipientName:holder||details.accountHolderName||'',
      recipientAccount:details.iban||details.accountNumber||details.account||details.sortCode||'',
      reference:st.corridor.reference||('KoreNet '+st.corridor.source+'>'+st.corridor.target)};
    const r=await fetchJSON('/api/wise/portal/transfer',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
    s.textContent=JSON.stringify(r,null,2);
    if(r&&(r.transferId||r.success)){
      const tid=r.transferId||'';
      if(tid)c.querySelector('#sf-tid').value=tid;
    }
  };

  c.querySelector('#sf-status-btn').onclick=async()=>{
    const tid=c.querySelector('#sf-tid').value.trim();
    const s=c.querySelector('#sf-status');
    if(!tid){s.textContent='Enter a Wise transfer id';return}
    s.textContent='Fetching provider status…';
    const r=await fetchJSON('/api/wise/portal/transfer-status/'+encodeURIComponent(tid));
    s.textContent=JSON.stringify(r,null,2);
  };
  return c;
}

function beneficiariesCard(){
  const c=el('div','card');
  c.innerHTML='<h2>Beneficiaries — live Wise accounts</h2>'+
    '<p class="muted">Recipient accounts stored at Wise for this profile. Loaded from the provider; empty means the provider has none.</p>'+
    '<button id="b-load" type="button">Load beneficiaries</button><pre class="raw" id="b-list">not loaded</pre>';
  c.querySelector('#b-load').onclick=async()=>{
    const pre=c.querySelector('#b-list');pre.textContent='Loading…';
    const r=await fetchJSON('/api/wise/portal/recipients');
    pre.textContent=JSON.stringify(r,null,2);
  };
  return c;
}

function receiveCard(){
  const c=el('div','card');
  c.innerHTML='<h2>Receive — Wise account details</h2>'+
    '<p class="muted">Multi-currency account details and inbound capabilities straight from the authenticated Wise profile. Only provider-returned fields are shown; no account numbers are invented.</p>'+
    '<div class="toolbar" style="grid-template-columns:1fr 1fr auto"><button id="rc-details" type="button">Account details</button>'+
    '<button id="rc-caps" type="button">Receive currencies</button><span></span></div>'+
    '<pre class="raw" id="rc-out">not loaded</pre>'+
    '<h3 style="margin-top:14px">Inbound status lookup</h3>'+
    '<div class="toolbar" style="grid-template-columns:1fr auto"><span><label>transfer / payment ref</label><input id="rc-tid" placeholder="Wise transfer id"></span><button id="rc-status" type="button">Check</button></div>'+
    '<pre class="raw" id="rc-status-out"></pre>';
  const out=c.querySelector('#rc-out');
  c.querySelector('#rc-details').onclick=async()=>{out.textContent='Loading account details…';
    out.textContent=JSON.stringify(await fetchJSON('/api/wise/portal/receive/account-details'),null,2)};
  c.querySelector('#rc-caps').onclick=async()=>{out.textContent='Loading receive capabilities…';
    out.textContent=JSON.stringify(await fetchJSON('/api/wise/portal/receive/capabilities'),null,2)};
  c.querySelector('#rc-status').onclick=async()=>{
    const tid=c.querySelector('#rc-tid').value.trim(),o=c.querySelector('#rc-status-out');
    if(!tid){o.textContent='Enter a reference';return}
    o.textContent='Checking…';
    o.textContent=JSON.stringify(await fetchJSON('/api/wise/portal/transfer-status/'+encodeURIComponent(tid)),null,2);
  };
  return c;
}

function fundingSourcesCard(){
  const c=el('div','card');
  c.innerHTML='<h2>Funding sources — vault registry + Wise profile</h2>'+
    '<p class="muted">Recorded vault balances and live Wise profile balances. Recorded balances are <b>not</b> spendable evidence — spendability requires settled + bank-confirmed + USETTL-authorised checks. Selection here stages intent only; no reservation or transfer is created.</p>'+
    '<button id="fs-load" type="button">Load funding sources</button>'+
    '<div id="fs-vaults"></div><div id="fs-wise"></div>';
  c.querySelector('#fs-load').onclick=async()=>{
    const v=c.querySelector('#fs-vaults'),w=c.querySelector('#fs-wise');
    v.innerHTML='<div class="notice">Loading…</div>';w.innerHTML='';
    const r=await fetchJSON('/api/wise/portal/funding-sources');
    if(r.error||r.success===false){v.innerHTML='<div class="errorbox">'+esc(r.error||r.message||'unavailable')+'</div>';return}
    const rows=(r.vaultSources||[]).map(x=>
      '<tr><td class="mono">'+esc(x.vaultId)+'</td><td>'+esc(x.name||'—')+'</td><td>'+esc(x.currency)+'</td>'+
      '<td>'+esc(x.availableBalance)+'</td><td>'+esc(x.reservedBalance)+'</td><td>'+esc(x.recordedBalance)+'</td>'+
      '<td><span class="pill warn">'+esc(x.evidence.evidenceClass)+'</span></td></tr>').join('');
    v.innerHTML='<h3>Vault sources ('+(r.vaultSources||[]).length+')</h3>'+
      (rows?'<div class="table-wrap"><table class="cap-table"><thead><tr><th>Vault</th><th>Name</th><th>CCY</th><th>Available</th><th>Reserved</th><th>Recorded</th><th>Evidence</th></tr></thead><tbody>'+rows+'</tbody></table></div>':'<div class="notice">No vault balances recorded.</div>')+
      '<p class="muted">'+esc(r.fundingRule||'')+'</p>';
    const wp=r.wiseProfile||{};
    w.innerHTML='<h3>Wise profile balances</h3><pre class="raw">'+esc(JSON.stringify(wp.success?wp.balances:{success:wp.success,message:wp.message},null,2))+'</pre>';
  };
  return c;
}

async function renderSimple(c){
  const k=state.simple;
  if(k==='SEND'){
    c.appendChild(card('Send money — governed preflight',
      Object.assign(el('p','muted',
        'Validate beneficiary, currency, amount and rail inputs here. Review & Send remains outside this surface: '+
        'the portal never executes payments or bypasses approval automation.'),{}),
      (()=>{const d=el('div');['Auto Validate','Auto Route','Escrow When Required',
        'Evidence Capture LOCKED'].forEach(t=>d.appendChild(
        tag(t,/LOCKED/.test(t)?'lock':'')));return d})()));
    c.appendChild(sendFlowCard());
    c.appendChild(beneficiariesCard());
    c.appendChild(receiveCard());
    c.appendChild(transferPreflightCard());
  }else if(k==='TRACK'){
    c.appendChild(card('Track transfer',
      el('p','muted','Look up a payment by its ISO 20022 UETR. The result is live registry/upstream evidence when available; NOT_FOUND is an explicit state, not a fabricated receipt.'),
      tag('evidence lookup')));
    c.appendChild(uetrTrackingCard());
  }else if(k==='FIX'){
    const u=el('ul','spec');
    u.appendChild(li('Diagnose \u2014 identify the failure class'));
    u.appendChild(li('Safe repair \u2014 AR-1 auto-safe actions only'));
    u.appendChild(li('Escalate \u2014 AR-3 human-required items route to ops'));
    c.appendChild(card('Fix a problem',u,
      tag('repair does not equal pass','lock')));
    c.appendChild(repairClassifyCard());
    c.appendChild(ukCard());
  }else{
    c.appendChild(card('More — live controls',
      el('p','muted','Currency controls, catalogue provenance, Omega777 certification evidence and Apex Elite state are live in ADMIN mode.'),
      tag('Switch mode \u2191')));
    c.appendChild(catalogueCard());
  }
}

async function renderAdmin(c){
  const g=state.group,it=state.item||'';
  if(g==='send'){
    c.appendChild(card('Send \u2014 '+it,
      el('p','muted','Governed transfer surface. Review & Send routes through '+
        'approved automation \u2014 this portal never executes payments directly.')));
    c.appendChild(transferPreflightCard());
    c.appendChild(await apexLiveCard('Payment type evidence — Apex Elite','/api/apex-elite/payments'));
    if(/track|receipt/i.test(it))c.appendChild(uetrTrackingCard());
    if(/beneficiar|review|track/i.test(it))c.appendChild(ukCard());
    if(/new transfer|review|quote|fx/i.test(it))c.appendChild(sendFlowCard());
    if(/beneficiar/i.test(it))c.appendChild(beneficiariesCard());
  }else if(g==='sendControls'){
    const u=el('ul','spec');
    CFG.adminMode.sendControls.forEach(s=>{
      const locked=/LOCKED$/.test(s);
      const l=li(s.replace(/ LOCKED$/,''));
      l.appendChild(tag(locked?'LOCKED':'ENABLED',locked?'lock':''));u.appendChild(l)});
    c.appendChild(card('Send controls',u,
      el('p','muted','Locked controls cannot be disabled \u2014 evidence capture '+
        'is sealed by production integrity.')));
    c.appendChild(transferPreflightCard());
    c.appendChild(currencyControlCard());
  }else if(g==='paymentRails'){
    const u=el('ul','spec');CFG.adminMode.paymentRails.forEach(r=>u.appendChild(li(r)));
    c.appendChild(card('Payment rails',u,
      el('p','muted','Routing requires a healthy, certified rail. No silent '+
        'fallback \u2014 controlled failover only.')));
    c.appendChild(await routingSpecCard());
    c.appendChild(await apexLiveCard('Bank rail live evidence','/api/apex-elite/bank-rails'));
  }else if(g==='currencies'){
    const data=await fetchJSON('/api/wise/portal/currency/spec');
    if(data.error){c.appendChild(card('Currencies',el('p','muted',data.error)));return}
    const u=el('ul','spec');
    (data.directions||[]).forEach(d=>u.appendChild(li('Direction: '+d)));
    (data.perCurrencyControls||[]).forEach(p=>u.appendChild(li(p)));
    c.appendChild(card('Currency controls \u2014 '+it,u,
      el('p','muted','Catalogues: transfer (Wise /currencies) \u00b7 balance '+
        '(profile available-currencies). Cached signed snapshot retained.')));
    c.appendChild(catalogueCard());
    c.appendChild(currencyControlCard());
  }else if(g==='funding'){
    const u=el('ul','spec');CFG.adminMode.funding.forEach(f=>u.appendChild(li(f)));
    c.appendChild(card('Funding \u2014 '+it,u,
      el('p','muted','Funding and routing preferences are staged configuration with evidence receipts; authoritative production routing remains governed.')));
    c.appendChild(currencyControlCard());
    const fundingEndpoint={'Balances / Accounts':'/api/apex-elite/accounts','Funding Sources':'/api/apex-elite/bank-rails','Royal Vaults':'/api/apex-elite/vaults','Escrow':'/api/apex-elite/escrow','Reservations':'/api/apex-elite/payments'}[it];
    if(fundingEndpoint)c.appendChild(await apexLiveCard('Funding evidence — '+it,fundingEndpoint));
    c.appendChild(fundingSourcesCard());
  }else if(g==='receive'){
    c.appendChild(card('Receive \u2014 '+it,
      el('p','muted','Inbound surface bound to the live Wise profile. Only provider-returned data is displayed; nothing is synthesised.')));
    c.appendChild(receiveCard());
    c.appendChild(beneficiariesCard());
    c.appendChild(await apexLiveCard('Receive evidence — '+it,'/api/apex-elite/accounts'));
  }else if(g==='repair'){
    const spec=await fetchJSON('/api/wise/portal/repair/spec');
    const re=spec.repairEngine||{};
    const mk=(title,list,cls)=>{const u=el('ul','spec');
      (list||[]).forEach(a=>u.appendChild(li(a)));return card(title,u,tag(cls,'lock'))};
    c.appendChild(mk('Repair classes \u2014 '+it,
      Object.entries(re.classes||{}).map(([k,v])=>k+' \u2014 '+v),'gated'));
    if(it==='Diagnose'||it==='Exceptions'||it==='Quarantine'){
      c.appendChild(mk('Prohibited actions',re.prohibited,'AR-4'))}
    c.appendChild(repairClassifyCard());
    const repairEndpoint={'Webhook Recovery':'/api/apex-elite/notifications','State Resync':'/api/apex-elite/topology','Route Recovery':'/api/apex-elite/bank-rails','Reservation Recovery':'/api/apex-elite/payments','Ledger Check':'/api/apex-elite/reconciliation','Reconciliation':'/api/apex-elite/reconciliation','Exceptions':'/api/apex-elite/notifications','Quarantine':'/api/apex-elite/compliance'}[it];
    if(repairEndpoint)c.appendChild(await apexLiveCard('Repair evidence — '+it,repairEndpoint));
    if(it==='Diagnose'){c.appendChild(ukCard())}
  }else if(g==='monitor'){
    const u=el('ul','spec');CFG.adminMode.monitor.forEach(m=>u.appendChild(li(m)));
    const h=await fetchJSON('/health');
    const pill=el('span','pill '+(h.status==='ok'?'ok':'warn'),
      'portal: '+(h.status||'unknown'));
    c.appendChild(card('Monitor \u2014 '+it,pill,u));
    if(/live transfers|wise|usettle/i.test(it))c.appendChild(uetrTrackingCard());
    const monitorEndpoint={'Live Transfers':'/api/apex-elite/tracking','Wise':'/api/apex-elite/payments','Orchestrator':'/api/apex-elite/orchestrators','Vault':'/api/apex-elite/vaults','Escrow':'/api/apex-elite/escrow','USETTLE':'/api/apex-elite/tracking','EventBus':'/api/apex-elite/channels','KoreLedger':'/api/apex-elite/reconciliation','Reconciliation':'/api/apex-elite/reconciliation','Alerts':'/api/apex-elite/notifications'}[it];
    if(monitorEndpoint)c.appendChild(await apexLiveCard('Monitor evidence — '+it,monitorEndpoint));
    c.appendChild(await apexChannelCard());
  }else if(g==='certification'){
    const u=el('ul','spec');CFG.adminMode.certification.forEach(t=>u.appendChild(li(t)));
    c.appendChild(card('Certification \u2014 '+it,u,
      el('p','muted','WISE-T01\u2013T13 and CAP-001\u2013077 results are '+
        'evidence-bound. No evidence, no pass.')));
    c.appendChild(await certificationEvidenceCard());
    c.appendChild(await apexLiveCard('Certification audit evidence','/api/apex-elite/audit-trail'));
  }else if(g==='omega777'){
    return renderOmega777(c,it);
  }
}

async function renderOmega777(c,it){
  if(it==='Apex Elite Control')return renderApexElite(c);
  const data=await loadOmegaCaps();
  if(data.error){
    c.appendChild(card('OMEGA777 evidence unavailable',el('p','muted',data.error)));return;
  }
  if(it==='Tier Command')return renderOmegaTierCommand(c,data);
  if(it==='Capability Catalogue')return renderOmegaCatalogue(c,data);
  if(it==='Capability Drilldown')return renderOmegaDrilldown(c,data);
  if(it==='Evidence & Blockers')return renderOmegaEvidence(c,data);
  return renderOmegaTierCommand(c,data);
}

async function renderOmegaTierCommand(c,data){
  const sum=data.summary||{},cs=data.computedSummary||{},omega=cs.omega777Tier||{};
  const wrap=el('div');
  const artifactState=(data.artifact||{}).state||'UNKNOWN';
  let html='<div class="stat-grid">'+
    statCard('repository catalogue',sum.repositoryCatalogue??cs.total??0,'canonical entries')+
    statCard('deployed snapshot',sum.deployedCatalogue??0,'last deployed portal evidence')+
    statCard('omega777 release tier',omega.total??0,'aggregate command plane')+
    statCard('artifact state',artifactState,(data.artifact||{}).sha256?'evidence hashed':'evidence missing')+
    '</div>';
  html+='<div class="'+(sum.liveConverged?'result pass':'result uncheck')+'">Live convergence: '+esc(String(sum.liveConverged))+
    ' · certification counts: '+countText(sum.byCertification)+' · live counts: '+countText(sum.byLiveState)+'</div>';
  html+='<h2 style="margin:18px 0 8px;color:var(--blue)">Canonical tiers</h2><div class="grid3">';
  Object.entries(cs.tiers||{}).forEach(([label,t])=>{
    html+='<div class="stat" data-tier="'+esc(label)+'" style="cursor:pointer"><div class="num">'+esc(t.total)+'</div><div class="lbl">'+esc(label)+'</div>'+
      '<div class="muted" style="margin-top:8px">'+countText(t.byLiveState)+'</div><div class="muted">'+countText(t.byCertification)+'</div></div>';
  });
  html+='</div>';
  html+='<h2 style="margin:18px 0 8px;color:var(--blue)">Named directive capabilities</h2><div class="table-wrap"><table class="cap-table"><thead><tr><th>Name</th><th>Present</th><th>Capability ids</th><th>Status</th></tr></thead><tbody>';
  (data.namedCapabilities||[]).forEach(n=>{
    html+='<tr><td><b>'+esc(n.name)+'</b></td><td>'+pillFor(n.present?'PRESENT':'MISSING')+'</td><td class="mono">'+esc((n.capabilityIds||[]).join(', ')||'—')+'</td><td>'+
      ((n.entries||[]).map(e=>pillFor(e.liveState)+' '+pillFor(e.certification)).join(' ')||'<span class="muted">not in directive map</span>')+'</td></tr>';
  });
  html+='</tbody></table></div><div class="notice">Omega777 is shown as a release command aggregate over the canonical tiers; it does not rewrite per-entry certification evidence.</div>';
  wrap.innerHTML=html;
  c.appendChild(card('OMEGA777 Tier Command',wrap));
  wrap.querySelectorAll('[data-tier]').forEach(x=>x.onclick=()=>{
    state.omegaFilter={tier:x.dataset.tier};state.item='Capability Catalogue';render();
  });
}

async function renderOmegaCatalogue(c,data){
  const wrap=el('div');
  const f=data.filters||{};
  const tiers=Object.keys((data.computedSummary||{}).tiers||{});
  const opts=(vals,cur)=>['<option value="">all</option>'].concat(vals.map(v=>'<option '+(v===cur?'selected':'')+' value="'+esc(v)+'">'+esc(v)+'</option>')).join('');
  wrap.innerHTML='<form id="omega-filter"><div class="toolbar">'+
    '<span><label>search</label><input name="q" value="'+esc(f.q||'')+'" placeholder="capability, id or directive name"></span>'+
    '<span><label>tier</label><select name="tier">'+opts(tiers,f.tier||'')+'</select></span>'+
    '<span><label>live state</label><select name="liveState">'+opts(Object.keys((data.computedSummary||{}).byLiveState||{}),f.liveState||'')+'</select></span>'+
    '<span><label>certification</label><select name="certification">'+opts(Object.keys((data.computedSummary||{}).byCertification||{}),f.certification||'')+'</select></span>'+
    '<button type="submit">Apply</button><button type="button" id="omega-reset">Reset</button></div></form>'+
    '<p class="muted">'+esc(data.count)+' evidence rows · click any row for drill-down. Data source: '+esc((data.artifact||{}).sha256||'artifact unavailable')+'</p>'+
    capTable(data.capabilities||[]);
  c.appendChild(card('OMEGA777 Capability Catalogue',wrap));
  wrap.querySelector('#omega-filter').onsubmit=e=>{
    e.preventDefault();const fd=new FormData(e.target);
    state.omegaFilter={q:fd.get('q')||'',tier:fd.get('tier')||'',liveState:fd.get('liveState')||'',certification:fd.get('certification')||''};
    render();
  };
  wrap.querySelector('#omega-reset').onclick=()=>{state.omegaFilter={};render()};
  bindCapRows(wrap);
}

async function renderOmegaDrilldown(c,data){
  const wrap=el('div');
  const caps=data.capabilities||[];
  if(!state.selectedCapability&&caps.length)state.selectedCapability=caps[0].catalogueId;
  const options=caps.map(x=>'<option '+(x.catalogueId===state.selectedCapability?'selected':'')+' value="'+esc(x.catalogueId)+'">'+esc(x.catalogueId+' · '+x.name)+'</option>').join('');
  wrap.innerHTML='<form id="cap-select" class="toolbar" style="grid-template-columns:2fr auto"><span><label>capability</label><select name="cap">'+options+'</select></span><button type="submit">Open</button></form><div id="cap-detail"><div class="notice">Loading capability evidence…</div></div>';
  c.appendChild(card('OMEGA777 Capability Drilldown',wrap));
  wrap.querySelector('#cap-select').onsubmit=e=>{
    e.preventDefault();state.selectedCapability=new FormData(e.target).get('cap');render();
  };
  const target=wrap.querySelector('#cap-detail');
  if(!state.selectedCapability){target.innerHTML='<div class="notice">No capability selected.</div>';return}
  const d=await fetchJSON('/api/wise/portal/omega777/capabilities/'+encodeURIComponent(state.selectedCapability));
  if(d.error||!d.capability){target.innerHTML='<div class="errorbox">'+esc(d.error||'capability evidence unavailable')+'</div>';return}
  const cap=d.capability;
  let html='<div class="detail-grid"><div>'+kvRows([
    ['capability',esc(cap.name)],['id','<span class="mono">'+esc(cap.catalogueId)+'</span>'],['tier',esc(cap.tierLabel||cap.tier)],
    ['live state',pillFor(cap.liveState)],['verification',pillFor(cap.verification)],['certification',pillFor(cap.certification)],
    ['directive names',esc((cap.directiveNames||[]).join(', ')||'—')]
  ])+'</div><div>'+kvRows([
    ['artifact',esc((d.artifact||{}).sha256||'unavailable')],['host endpoint',esc((d.host||{}).endpoint||'—')],
    ['evidence boundary',esc(d.evidenceBoundary||'—')]
  ])+'</div></div>';
  html+='<h2 style="margin:16px 0 8px;color:var(--blue)">Reasons</h2><ul class="spec">'+((cap.reasons||[]).map(r=>'<li>'+esc(r)+'</li>').join('')||'<li>No reasons recorded.</li>')+'</ul>';
  html+='<h2 style="margin:16px 0 8px;color:var(--blue)">Applicable SuperNodes</h2>'+
    ((d.applicableSupernodes||[]).length?'<div class="table-wrap"><table class="cap-table"><thead><tr><th>Node</th><th>Applicable</th><th>Certified</th><th>Capabilities</th></tr></thead><tbody>'+
      d.applicableSupernodes.map(sn=>'<tr><td class="mono">'+esc(sn.node)+'</td><td>'+esc(sn.applicable)+'</td><td>'+esc(sn.certified)+'</td><td>'+esc((sn.capabilities||[]).join(', '))+'</td></tr>').join('')+
      '</tbody></table></div>':'<div class="notice">No SuperNode applicability rows for this capability in the artifact.</div>');
  html+='<h2 style="margin:16px 0 8px;color:var(--blue)">Certification blockers</h2><ul class="spec">'+
    ((d.blockers||[]).map(b=>'<li><b>'+esc(b.owner)+'</b><br>'+esc(b.requirement)+'</li>').join('')||'<li>No capability-specific blockers recorded.</li>')+'</ul>';
  html+='<details><summary>Raw evidence document</summary><pre class="raw">'+esc(JSON.stringify(d,null,2))+'</pre></details>';
  target.innerHTML=html;
}

async function renderOmegaEvidence(c,data){
  const wrap=el('div');
  const a=data.artifact||{},integration=data.integration||{},host=data.host||{};
  let html=kvRows([
    ['artifact state',pillFor(a.state||'UNKNOWN')],['artifact hash','<span class="mono">'+esc(a.sha256||'—')+'</span>'],
    ['loaded at',esc(a.loadedAt||'—')],['path','<span class="mono">'+esc(a.path||'not found')+'</span>'],
    ['schema',esc(a.schema||'—')],['snapshot endpoint',esc(((a.sources||{}).snapshotEndpoint)||'—')]
  ]);
  html+='<button class="small-btn" id="reload-evidence">Reload evidence artifact</button><span class="muted"> re-reads the signed repository/deployment snapshot into this process</span><div id="reload-out"></div>';
  html+='<h2 style="margin:16px 0 8px;color:var(--blue)">Integration evidence</h2><ul class="spec">'+
    Object.entries(integration).map(([k,v])=>'<li><b>'+esc(k)+'</b> — '+esc(v)+'</li>').join('')+'</ul>';
  html+='<h2 style="margin:16px 0 8px;color:var(--blue)">Host contract</h2><ul class="spec">'+
    Object.entries(host.contract||{}).map(([k,v])=>'<li><b>'+esc(k)+'</b> — <span class="mono">'+esc(v)+'</span></li>').join('')+'</ul>';
  html+='<h2 style="margin:16px 0 8px;color:var(--blue)">Blockers requiring external evidence</h2><ul class="spec">'+
    ((data.blockers||[]).map(b=>'<li><b>'+esc(b.capability)+'</b> · '+esc(b.owner)+'<br>'+esc(b.requirement)+'</li>').join('')||'<li>No blockers in artifact.</li>')+'</ul>';
  wrap.innerHTML=html;
  c.appendChild(card('OMEGA777 Evidence & Blockers',wrap));
  wrap.querySelector('#reload-evidence').onclick=()=>reloadOmegaEvidence(wrap.querySelector('#reload-out'));
}

async function renderApexElite(c){
  const wrap=el('div');
  wrap.innerHTML='<div class="notice">Loading Apex Elite live control-plane state…</div>';
  c.appendChild(card('Apex Elite Control Plane',wrap));
  const dash=await fetchJSON('/api/apex-elite/master-dashboard');
  if(dash.error){wrap.innerHTML='<div class="errorbox">Apex Elite control plane unavailable: '+esc(dash.error)+'</div>';return}
  let html=kvRows([
    ['grade',esc(dash.apex_elite_grade||'—')],['version',esc(dash.version||'—')],['portal',esc(dash.portal||'—')],
    ['generated at',esc(dash.generated_at||'—')]
  ]);
  html+='<h2 style="margin:16px 0 8px;color:var(--blue)">Channels</h2><div class="grid3">';
  Object.entries(dash.channels||{}).forEach(([k,v])=>{
    const configured=v.configured??v.graph_configured??v.connected??false;
    html+='<div class="stat"><div class="lbl">'+esc(k)+'</div><div style="margin-top:8px">'+pillFor(configured?'CONFIGURED':'NOT_CONFIGURED')+'</div><pre class="raw" style="max-height:150px">'+esc(JSON.stringify(v,null,2))+'</pre></div>';
  });
  html+='</div><h2 style="margin:16px 0 8px;color:var(--blue)">Control planes</h2><div class="table-wrap"><table class="cap-table"><thead><tr><th>Plane</th><th>Status evidence</th></tr></thead><tbody>';
  Object.entries(dash.control_planes||{}).forEach(([k,v])=>{
    html+='<tr><td><b>'+esc(k)+'</b></td><td><details><summary>drill down</summary><pre class="raw">'+esc(JSON.stringify(v,null,2))+'</pre></details></td></tr>';
  });
  html+='</tbody></table></div><div class="notice">Apex Elite mutations are service-key gated ops actions. This UI exposes live state and drill-down evidence; it never asks the browser for service keys or bypasses the write gate.</div>';
  wrap.innerHTML=html;
}

function ukCard(){
  const c=el('div','card');
  c.appendChild(el('h2',null,'UK local account \u2014 modulus check (GBP)'));
  c.appendChild(el('p','muted',
    'MOD10 / MOD11 / DBLAL with exceptions 1\u201314 and sort-code '+
    'substitution. Confirmation of Payee remains a separate flow.'));
  const sc=el('input');sc.placeholder='Sort code (NN-NN-NN)';sc.id='uk-sc';
  const an=el('input');an.placeholder='Account number (6\u201310 digits)';an.id='uk-an';
  const l1=el('label',null,'sort code'),l2=el('label',null,'account number');
  const go=el('button','go','Validate');
  const res=el('div','result');
  go.onclick=async()=>{
    const r=await fetchJSON('/api/wise/portal/uk/modulus-check',{method:'POST',
      headers:{'Content-Type':'application/json'},
      body:JSON.stringify({sortCode:sc.value,accountNumber:an.value})});
    res.className='result '+(r.result==='PASS'?'pass':r.result==='FAIL'?'fail':'uncheck');
    res.textContent=(r.result||'ERROR')+(r.reason?' \u2014 '+r.reason:'');
    const pre=el('pre');pre.textContent=JSON.stringify(r.checks||[],null,1);
    res.appendChild(pre)};
  c.append(l1,sc,l2,an,go,res);return c;
}

async function renderDiagnose(){
  const c=$('#content');c.innerHTML='';
  const h=await fetchJSON('/health'),r=await fetchJSON('/health/ready');
  c.appendChild(card('Diagnose',
    (()=>{const d=el('div');
      d.appendChild(el('span','pill '+(h.status==='ok'?'ok':'warn'),
        'health: '+(h.status||'?')));
      d.appendChild(document.createTextNode(' '));
      d.appendChild(el('span','pill '+(r.status==='ready'?'ok':'warn'),
        'ready: '+(r.status||'?')));
      return d})(),
    tag('correlation-aware \u00b7 evidence captured')));
  c.appendChild(ukCard());
}

$('#modeToggle').addEventListener('click',e=>{
  if(e.target.dataset&&e.target.dataset.mode)setMode(e.target.dataset.mode)});
$('#burger').onclick=()=>{$('#sidebar').classList.add('open');
  $('#mask').classList.add('show')};
$('#mask').onclick=()=>{$('#sidebar').classList.remove('open');
  $('#mask').classList.remove('show')};

buildSimple();buildSidebar();setMode('simple');
</script>
</body>
</html>"""


def render_shell(info: Optional[dict] = None, api_base: str = "") -> str:
    """Render the omega-777 shell for the "/" route."""
    import json as _json

    html = _SHELL_HTML.replace("__SITE_CONFIG__", _json.dumps(site_config()))
    return html.replace("{{ version }}", SITE_VERSION)
