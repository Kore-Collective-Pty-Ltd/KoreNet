"""Evidence-gated KoreNet 777 release orchestration surface.

The 777 Teams card is an orchestration request, not execution authority. This
router evaluates project/module/site/evidence gates and returns an auditable
status envelope. It never applies deployment changes, moves funds, or marks a
gate PASS from file presence alone. Production execution remains outside this
surface in the registered runbook-executor path with PNR preflight and the
human confirmation phrase.
"""

from __future__ import annotations

import copy
import hashlib
import json
import logging
import os
import uuid
from pathlib import Path
from typing import Any, Dict, Iterable, List, Mapping, Optional, Tuple

import yaml
from fastapi import APIRouter, Body, Depends, HTTPException

from korenet_infrastructure.api._sovereign_gate import (
    emit_error_event,
    lick_sign,
    pnr_preflight,
    utc_now,
)
from korenet_infrastructure.middleware.auth_middleware import bearer_auth_dependency
from korenet_infrastructure.services.receipt_dependency_evaluator import (
    discover_receipts,
    evaluate_receipt_dependencies,
    evaluate_receipt_matrix,
    load_matrix,
)

logger = logging.getLogger("KoreNet.Release777")

release777_router = APIRouter(
    prefix="/api/korenet/orchestrator/release777",
    tags=["Release 777"],
)

_SOURCE = "KoreNet.API.release777"
_REPO_ROOT = Path(__file__).resolve().parents[2]

SUPPORTED_VERBS = {
    "korenet.777.full.auto",
    "korenet.777.status",
    "korenet.777.bootstrap",
    "korenet.777.auto_go_live",
}
SUPPORTED_SAS_VERBS = {
    "korenet.sas.evidencepac.evaluate",
    "korenet.sas.evidencepac.go_live",
    "korenet.sas.transaction.execute",
    "korenet.sas.transaction.receipt",
}
OPERATION_CHOICES = {"validate", "prepare", "load", "go_live_handoff"}
SAS_CARD_RELATIVE_PATH = Path(
    "config/releases/777-sovereign-sas-evidencepac-card.v1.json"
)
DEFAULT_SITE_TARGETS = {
    "wise": "https://wise.korenet.cloud/",
    "ncd": "https://ncd.korenet.cloud/",
    "crm": "https://crm.korenet.cloud/",
    "kcm1": "https://kcm1.korenet.cloud/",
    "benjii": "https://benjii.korenet.cloud/",
}

EXPECTED_ARTIFACTS = [
    "777_AUTO_CORRECTION_APPROVAL_GATES.json",
    "777.production.env.example",
    "777_START_TO_FINISH_GO_LIVE_REGISTRATION.json",
    "777_orchestrator.config.json",
    "777_orchestrator.openapi.json",
    "777_bot_handler.js",
]

ARTIFACT_SEARCH_DIRS = [
    Path("config/releases"),
    Path("config/releases/777"),
    Path("artifacts/777"),
    Path("."),
]

AUTHORIZED_AAD_OBJECT_ID = os.environ.get(
    "RELEASE777_AUTHORIZED_AAD_OBJECT_ID",
    "b4847d85-c1dd-47b0-8dd3-926d0b1b2038",
)
AUTHORIZED_UPN = os.environ.get("RELEASE777_AUTHORIZED_UPN", "bryan@korenet.cloud")


def _bool(value: Any, default: bool = False) -> bool:
    if value is None:
        return default
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in {"1", "true", "yes", "on"}


def _correlation(value: Optional[str]) -> Tuple[str, bool]:
    if value and value.strip():
        return value.strip(), False
    return f"R777-{uuid.uuid4().hex[:16].upper()}", True


def _modules(value: Any) -> List[str]:
    if value is None or value == "":
        return ["korebank", "wise", "crm", "ncd", "kcm1"]
    if isinstance(value, str):
        return [part.strip().lower() for part in value.split(",") if part.strip()]
    if isinstance(value, Iterable) and not isinstance(value, (bytes, dict)):
        return [str(part).strip().lower() for part in value if str(part).strip()]
    return [str(value).strip().lower()]


def _merge_invoke_payload(payload: Mapping[str, Any]) -> Dict[str, Any]:
    """Flatten Teams adaptiveCard/action invoke shape into a request dict.

    Teams carries the action at ``value.action`` and user input fields alongside
    it. Direct callers may post the flat contract. Card ``data`` is the lowest
    precedence source; explicit input fields overlay it.
    """
    source: Dict[str, Any] = dict(payload)
    value = (
        payload.get("value") if isinstance(payload.get("value"), Mapping) else payload
    )
    action = value.get("action") if isinstance(value.get("action"), Mapping) else {}
    data = action.get("data") if isinstance(action.get("data"), Mapping) else {}

    conflicts = []
    for protected_key in ("actorAadId", "actorUpn", "correlationId"):
        data_value = data.get(protected_key)
        value_value = value.get(protected_key)
        if data_value and value_value and str(data_value) != str(value_value):
            conflicts.append(protected_key)

    merged: Dict[str, Any] = dict(data)
    for key, val in value.items():
        if key != "action":
            merged[key] = val
    if conflicts:
        merged["_protectedFieldConflicts"] = conflicts
    for key, val in source.items():
        if key not in {"value", "type", "name"}:
            merged.setdefault(key, val)
    if action.get("verb"):
        merged["verb"] = action.get("verb")
    elif data.get("action") and not merged.get("verb"):
        merged["verb"] = data.get("action")
    return merged


def _normalise_request(payload: Mapping[str, Any]) -> Dict[str, Any]:
    merged = _merge_invoke_payload(payload)
    modules = _modules(merged.get("modules"))
    supplied_sites = merged.get("siteTargets") or merged.get("site_targets") or {}
    if isinstance(supplied_sites, Mapping) and supplied_sites:
        site_targets = {
            str(key).lower(): str(val)
            for key, val in supplied_sites.items()
            if key and val
        }
    else:
        site_targets = dict(DEFAULT_SITE_TARGETS)

    correlation_id, generated = _correlation(
        merged.get("correlationId") or merged.get("correlation_id")
    )
    verb = str(merged.get("verb") or "korenet.777.status")
    operation = str(merged.get("operation") or "").strip().lower()
    if not operation:
        operation = "status" if verb == "korenet.777.status" else "validate"

    include_live_probes = (
        _bool(merged.get("includeLiveProbes"), False) or operation == "go_live_handoff"
    )
    return {
        "verb": verb,
        "projectId": merged.get("projectId") or merged.get("project_id"),
        "environment": str(merged.get("environment") or "production").lower(),
        "releaseId": merged.get("releaseId") or merged.get("release_id"),
        "correlationId": correlation_id,
        "correlationGenerated": generated,
        "operation": operation,
        "modules": modules,
        "siteTargets": site_targets,
        "requireEvidence": True,
        "requireIdentityMatch": True,
        # Go-live readiness cannot be established without live evidence. The
        # caller may request probes for lower operations, but cannot opt out at
        # the go-live boundary. Likewise, 777 site discovery is mandatory.
        "includeLiveProbes": include_live_probes,
        "discoverRegisteredSites": True,
        "actorAadId": merged.get("actorAadId") or merged.get("actor_aad_id"),
        "actorUpn": merged.get("actorUpn")
        or merged.get("actor_upn")
        or merged.get("upn"),
        "evidenceReferences": merged.get("evidenceReferences")
        or merged.get("evidence")
        or merged.get("receipts")
        or {},
        "protectedFieldConflicts": merged.get("_protectedFieldConflicts") or [],
        "rawKeys": sorted(str(k) for k in merged.keys()),
    }


def _load_yaml_file(path: Path) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
    try:
        if not path.is_file():
            return None, f"missing:{path.relative_to(_REPO_ROOT)}"
        loaded = yaml.safe_load(path.read_text(encoding="utf-8"))
        if not isinstance(loaded, dict):
            return None, f"malformed:{path.relative_to(_REPO_ROOT)}"
        return loaded, None
    except Exception as exc:  # noqa: BLE001 - registry parse failure is a gate
        return None, f"parse-error:{path.name}:{type(exc).__name__}"


def _registered_sites() -> Dict[str, Any]:
    registry_files = [
        _REPO_ROOT / "config" / "fleet" / "service-inventory.option3.yaml",
        _REPO_ROOT / "config" / "fleet" / "portal-ecosystem-registry.yaml",
        _REPO_ROOT / "config" / "fleet" / "sovereign-ecosystem-registry.yaml",
    ]
    entries: Dict[str, Dict[str, Any]] = {}
    errors: List[str] = []

    for path in registry_files:
        loaded, error = _load_yaml_file(path)
        rel = str(path.relative_to(_REPO_ROOT))
        if error:
            errors.append(error)
            continue
        assert loaded is not None
        for item in loaded.get("services") or []:
            if isinstance(item, Mapping) and item.get("key"):
                key = str(item["key"]).lower()
                entries.setdefault(key, {"key": key, "sources": []})
                if item.get("host"):
                    entries[key]["host"] = str(item["host"])
                if item.get("namespace"):
                    entries[key]["namespace"] = str(item["namespace"])
                entries[key]["sources"].append(rel)
        for collection in ("portals", "externalHubs"):
            for item in loaded.get(collection) or []:
                if isinstance(item, Mapping) and item.get("key"):
                    key = str(item["key"]).lower()
                    entries.setdefault(key, {"key": key, "sources": []})
                    if item.get("host"):
                        entries[key]["host"] = str(item["host"])
                    if item.get("service"):
                        entries[key]["service"] = str(item["service"])
                    entries[key]["sources"].append(f"{rel}#{collection}")
        domains = loaded.get("domains")
        if isinstance(domains, Mapping):
            portals = domains.get("portals")
            if isinstance(portals, Mapping):
                for key in portals.get("fleetServices") or []:
                    normalized = str(key).lower()
                    entries.setdefault(
                        normalized, {"key": normalized, "sources": [rel]}
                    )
                for host in portals.get("externalHosts") or []:
                    host_text = str(host)
                    host_key = host_text.split(".", 1)[0].lower()
                    entries.setdefault(host_key, {"key": host_key, "sources": [rel]})
                    entries[host_key]["host"] = host_text

    return {
        "status": (
            "PASS" if entries and not errors else ("HOLD" if entries else "BLOCKED")
        ),
        "entries": entries,
        "errors": errors,
        "registryFiles": [str(p.relative_to(_REPO_ROOT)) for p in registry_files],
    }


def _site_gates(
    site_targets: Mapping[str, str], registry: Mapping[str, Any]
) -> List[Dict[str, Any]]:
    entries = registry.get("entries") or {}
    gates: List[Dict[str, Any]] = []
    for key, url in sorted(site_targets.items()):
        normalized_key = key.lower()
        host = (
            url.replace("https://", "")
            .replace("http://", "")
            .strip("/")
            .split("/")[0]
            .lower()
        )
        by_key = entries.get(normalized_key)
        by_host = next(
            (
                entry
                for entry in entries.values()
                if str(entry.get("host", "")).lower() == host
            ),
            None,
        )
        registered = by_key or by_host
        if registered:
            gates.append(
                {
                    "site": normalized_key,
                    "url": url,
                    "host": host,
                    "status": "REGISTERED",
                    "registeredAs": registered.get("key"),
                    "registrySources": registered.get("sources", []),
                    "updateEligibility": "ELIGIBLE_FOR_VALIDATION_ONLY",
                }
            )
        else:
            gates.append(
                {
                    "site": normalized_key,
                    "url": url,
                    "host": host,
                    "status": "HOLD",
                    "reason": "target is not present in the authoritative fleet/portal registries",
                    "updateEligibility": "BLOCKED_UNREGISTERED_TARGET",
                }
            )
    return gates


def _artifact_path(name: str) -> Optional[Path]:
    for directory in ARTIFACT_SEARCH_DIRS:
        candidate = _REPO_ROOT / directory / name
        if candidate.is_file():
            return candidate
    return None


def _validate_artifact(name: str) -> Dict[str, Any]:
    path = _artifact_path(name)
    base: Dict[str, Any] = {
        "artifact": name,
        "status": "HOLD",
        "evidenceType": "artifact",
    }
    if path is None:
        base["reason"] = (
            "required artifact is absent from the configured authoritative load sources"
        )
        return base

    try:
        text = path.read_text(encoding="utf-8", errors="replace")
        if not text.strip():
            base["reason"] = "artifact exists but is empty"
            return base
        base["path"] = str(path.relative_to(_REPO_ROOT))
        base["sizeBytes"] = path.stat().st_size
        if name.endswith(".json"):
            parsed = json.loads(text)
            base["jsonParse"] = "PASS"
            if not isinstance(parsed, dict):
                base["reason"] = (
                    "JSON artifact must contain an object at the document root"
                )
                return base
            # File presence alone is never PASS. Require the artifact to carry
            # explicit release/gate/evidence semantics rather than arbitrary JSON.
            semantic_text = json.dumps(parsed, sort_keys=True).lower()
            if "777" not in semantic_text or not any(
                marker in semantic_text
                for marker in ("gate", "evidence", "receipt", "orchestrat")
            ):
                base["reason"] = (
                    "artifact parses but lacks explicit 777 gate/evidence/orchestration semantics"
                )
                return base
        elif name.endswith(".example"):
            if "REPLACE" in text or "${" in text:
                base["reason"] = (
                    "environment example still contains unresolved replacement placeholders"
                )
                return base
        elif name.endswith(".js"):
            required_markers = (
                "korenet.777.full.auto",
                "handleRelease777AdaptiveCardAction",
                "x-lick-sig",
                "actorAadId",
                "application/vnd.microsoft.error",
            )
            missing = [marker for marker in required_markers if marker not in text]
            if missing:
                base["reason"] = (
                    "bot handler artifact lacks required 777 invoke/security markers: "
                    + ", ".join(missing)
                )
                return base
        base["status"] = "PRESENT_REQUIRES_RECEIPT"
        base["reason"] = (
            "artifact is loadable, but file presence is not treated as approval evidence"
        )
        return base
    except Exception as exc:  # noqa: BLE001
        base["reason"] = f"artifact could not be loaded: {type(exc).__name__}"
        return base


_MODULE_EVIDENCE_MARKERS = {
    "korebank": ("korebank", "korebank-ledger", "banking.korenet.cloud"),
    "wise": ("wise", "wise.korenet.cloud"),
    "crm": ("crm", "crm.korenet.cloud"),
    "ncd": ("ncd", "ncd.korenet.cloud"),
    "kcm1": ("kcm1", "kcm1.korenet.cloud"),
}
_EVIDENCE_SEMANTIC_MARKERS = (
    "receipt",
    "evidence",
    "verification",
    "attestation",
    "handoff",
    "runbook",
    "rollout",
    "go-live",
    "golive",
)


def _evidence_token(value: Any) -> str:
    return "".join(ch for ch in str(value or "").lower() if ch.isalnum())


def _evidence_scalar_tokens(value: Any) -> set[str]:
    if isinstance(value, (list, tuple, set)):
        return {_evidence_token(item) for item in value}
    if isinstance(value, (str, int, float)):
        return {_evidence_token(value)}
    return set()


def _module_identity_matches(parsed: Mapping[str, Any], module: str) -> bool:
    aliases = {_evidence_token(module)}
    aliases.update(
        _evidence_token(marker) for marker in _MODULE_EVIDENCE_MARKERS.get(module, ())
    )
    aliases.update(
        {
            "korebank": {"korebankledger"},
            "wise": {"wiseportal"},
            "crm": {"crmportal", "crmservice"},
            "ncd": {"ncdportal"},
            "kcm1": {"kcm1frontend", "kcm1portal"},
        }.get(module, set())
    )
    identity_keys = (
        "module",
        "modules",
        "service",
        "targetModule",
        "targetService",
        "deployment",
        "statefulSet",
        "container",
    )
    fields: List[Any] = []
    for key in identity_keys:
        if key in parsed and not isinstance(parsed.get(key), Mapping):
            fields.append(parsed.get(key))
    for nested_key in ("subject", "workload", "component"):
        nested = parsed.get(nested_key)
        if isinstance(nested, Mapping):
            for key in identity_keys + ("name",):
                if key in nested:
                    fields.append(nested.get(key))
    return any(aliases & _evidence_scalar_tokens(value) for value in fields)


def _release777_scope_matches(parsed: Mapping[str, Any]) -> bool:
    receipt_type = _evidence_token(parsed.get("receiptType") or parsed.get("type"))
    if receipt_type in {
        "release777moduleevidence",
        "release777modulereceipt",
        "release777readinessreceipt",
    }:
        return True
    release_values = [parsed.get("releaseClass"), parsed.get("release")]
    for value in release_values:
        if isinstance(value, Mapping):
            value = value.get("class") or value.get("releaseClass") or value.get("id")
        if _evidence_token(value) in {"777", "release777"}:
            return True
    return False


def _environment_scope_matches(
    parsed: Mapping[str, Any], environment: str = "production"
) -> bool:
    aliases = {
        "production": {"production", "prod", "live"},
        "staging": {"staging", "stage", "preproduction", "preprod"},
        "development": {"development", "dev", "local"},
    }
    normalized = _evidence_token(environment) or "production"
    accepted = aliases.get(normalized, {normalized})
    values = [parsed.get("environment"), parsed.get("targetEnvironment")]
    deployment = parsed.get("deployment")
    if isinstance(deployment, Mapping):
        values.append(deployment.get("environment"))
    return any(_evidence_token(value) in accepted for value in values)


def _nonproduction_mode_reason(
    parsed: Mapping[str, Any], path_text: str
) -> Optional[str]:
    mode_values: List[Any] = []
    for key in ("mode", "executionMode", "runMode", "rolloutMode"):
        if key in parsed:
            mode_values.append(parsed.get(key))
    execution = parsed.get("execution")
    if isinstance(execution, Mapping):
        mode_values.extend(execution.get(key) for key in ("mode", "executionMode"))
    nonproduction = {
        "dryrun",
        "preparedryrun",
        "shadow",
        "shadowmode",
        "proposal",
        "proposed",
        "simulation",
        "simulated",
        "test",
    }
    for value in mode_values:
        tokens = _evidence_scalar_tokens(value)
        if tokens & nonproduction:
            return "evidence receipt is dry-run/shadow/proposal/test scoped, not production evidence"
    path_token = _evidence_token(path_text)
    if any(marker in path_token for marker in ("dryrun", "shadowmode", "proposal")):
        return (
            "evidence path is dry-run/shadow/proposal scoped, not production evidence"
        )
    return None


def _evidence_candidate_path(evidence: Any) -> Optional[str]:
    if isinstance(evidence, str):
        return evidence
    if not isinstance(evidence, Mapping):
        return None
    for key in ("path", "receiptPath", "evidencePath", "artifactPath"):
        value = evidence.get(key)
        if value:
            return str(value)
    return None


_EVIDENCE_DISCOVERY_DIRS = (
    "deliverables",
    "Receipts",
    "receipts",
    "docs/evidence",
)
_EVIDENCE_DISCOVERY_MAX_CANDIDATES = 25


def _module_discovery_tokens(module: str) -> set[str]:
    tokens = {_evidence_token(module)}
    tokens.update(
        _evidence_token(marker)
        for marker in _MODULE_EVIDENCE_MARKERS.get(module, ())
        if "." not in marker
    )
    tokens.discard("")
    return tokens


def _discover_evidence_index(modules: List[str]) -> Dict[str, List[str]]:
    """Single bounded read-only walk collecting candidate files for all modules.

    Discovery never creates PASS by itself: every discovered candidate still
    goes through the same strict receipt validation. Path-token matches only
    decide which files are worth validating. The `artifacts` build-output tree
    is deliberately excluded; it is not a receipt store.
    """
    token_map = {module: _module_discovery_tokens(module) for module in modules}
    index: Dict[str, List[Path]] = {module: [] for module in modules}
    seen_dirs: set[str] = set()
    for directory in _EVIDENCE_DISCOVERY_DIRS:
        base = _REPO_ROOT / directory
        if not base.is_dir():
            continue
        try:
            resolved_key = str(base.resolve()).lower()
        except OSError:
            continue
        if resolved_key in seen_dirs:
            continue
        seen_dirs.add(resolved_key)
        try:
            for path in base.rglob("*"):
                if not path.is_file():
                    continue
                if path.suffix.lower() not in {".json", ".yaml", ".yml"}:
                    continue
                try:
                    rel = str(path.relative_to(_REPO_ROOT))
                except ValueError:
                    continue
                path_token = _evidence_token(rel)
                for module, tokens in token_map.items():
                    if any(token in path_token for token in tokens):
                        index[module].append(path)
        except OSError:
            continue
    results: Dict[str, List[str]] = {}
    for module, paths in index.items():
        try:
            paths.sort(key=lambda item: item.stat().st_mtime, reverse=True)
        except OSError:
            pass
        output: List[str] = []
        for path in paths[:_EVIDENCE_DISCOVERY_MAX_CANDIDATES]:
            try:
                output.append(str(path.relative_to(_REPO_ROOT)).replace("\\", "/"))
            except ValueError:
                continue
        results[module] = output
    return results


_POSITIVE_EVIDENCE_OUTCOMES = {
    "pass",
    "passed",
    "ready",
    "ok",
    "success",
    "succeeded",
    "successful",
    "healthy",
    "validated",
    "verified",
    "complete",
    "completed",
}
_NEGATIVE_EVIDENCE_OUTCOMES = {
    "blocked",
    "hold",
    "fail",
    "failed",
    "failure",
    "not_ready",
    "notready",
    "error",
    "unhealthy",
    "degraded",
    "rejected",
    "rolled_back",
}
_EVIDENCE_OUTCOME_KEYS = {"status", "verdict", "decision", "result", "outcome", "state"}


def _structured_outcome_review(parsed: Any) -> Dict[str, Any]:
    if not isinstance(parsed, Mapping):
        return {
            "machineVerifiable": False,
            "positive": False,
            "negative": False,
            "outcomes": [],
        }
    outcomes: List[Dict[str, str]] = []
    for key in ("status", "verdict", "decision", "result", "outcome", "state"):
        value = parsed.get(key)
        if isinstance(value, (str, int, float, bool)):
            outcomes.append(
                {
                    "path": str(key),
                    "value": str(value)
                    .strip()
                    .lower()
                    .replace("-", "_")
                    .replace(" ", "_"),
                }
            )
    positive = any(item["value"] in _POSITIVE_EVIDENCE_OUTCOMES for item in outcomes)
    negative = any(item["value"] in _NEGATIVE_EVIDENCE_OUTCOMES for item in outcomes)

    nested_negative: Optional[Dict[str, str]] = None

    def walk(value: Any, path: str) -> None:
        nonlocal nested_negative
        if nested_negative is not None:
            return
        if isinstance(value, Mapping):
            for key, child in value.items():
                child_path = f"{path}.{key}" if path else str(key)
                if str(key).lower() in _EVIDENCE_OUTCOME_KEYS and isinstance(
                    child, (str, int, float, bool)
                ):
                    normalized = (
                        str(child).strip().lower().replace("-", "_").replace(" ", "_")
                    )
                    if normalized in _NEGATIVE_EVIDENCE_OUTCOMES:
                        nested_negative = {"path": child_path, "value": normalized}
                        return
                walk(child, child_path)
        elif isinstance(value, list):
            for index, child in enumerate(value):
                walk(child, f"{path}[{index}]")

    walk(parsed, "")
    if nested_negative is not None:
        negative = True
    return {
        "machineVerifiable": bool(outcomes),
        "positive": positive,
        "negative": negative,
        "outcomes": outcomes,
        "negativeOutcome": nested_negative,
    }


def _validate_module_evidence(
    module: str, evidence: Any, environment: str = "production"
) -> Dict[str, Any]:
    """Validate a module receipt as evidence, rather than trusting caller assertion.

    A verifiable reference is a repo-local structured JSON/YAML receipt whose
    content identifies the module and carries an explicit positive machine-readable
    outcome. External receipt IDs may be real, but this surface cannot verify them,
    so they remain HOLD instead of becoming synthetic PASS.
    """
    relative = _evidence_candidate_path(evidence)
    base: Dict[str, Any] = {
        "status": "HOLD",
        "evidenceReference": evidence,
        "reason": "evidence reference is not a verifiable repo-local receipt path",
        "failureStage": "path",
    }
    if not relative:
        return base
    relative_path = Path(str(relative).replace("\\", "/"))
    if relative_path.is_absolute() or ".." in relative_path.parts:
        base["reason"] = (
            "evidence path must be repo-relative and must not traverse outside the repository"
        )
        return base

    candidate = (_REPO_ROOT / relative_path).resolve()
    repo_root = _REPO_ROOT.resolve()
    if candidate != repo_root and repo_root not in candidate.parents:
        base["reason"] = "evidence path escapes the repository root"
        return base
    if not candidate.is_file():
        base["reason"] = "evidence receipt file does not exist"
        return base
    try:
        raw = candidate.read_bytes()
    except OSError:
        base["reason"] = "evidence receipt file could not be read"
        return base
    if not raw.strip():
        base["reason"] = "evidence receipt file is empty"
        return base

    text = raw[:2_000_000].decode("utf-8", errors="replace").lower()
    path_text = str(relative_path).lower()
    markers = _MODULE_EVIDENCE_MARKERS.get(module, (module,))
    module_in_text = any(marker in text for marker in markers)
    module_in_path = any(marker in path_text for marker in markers)
    semantics_in_text = any(marker in text for marker in _EVIDENCE_SEMANTIC_MARKERS)
    semantics_in_path = any(
        marker in path_text for marker in _EVIDENCE_SEMANTIC_MARKERS
    )
    module_identified = module_in_text or (module_in_path and semantics_in_text)
    evidence_semantics = semantics_in_text or semantics_in_path
    if not module_identified:
        base["failureStage"] = "identity"
        base["reason"] = "evidence receipt does not identify the selected module"
        return base
    if not evidence_semantics:
        base["failureStage"] = "semantics"
        base["reason"] = "evidence file lacks receipt/evidence/verification semantics"
        return base

    suffix = relative_path.suffix.lower()
    if suffix not in {".json", ".yaml", ".yml"}:
        base["failureStage"] = "structure"
        base["reason"] = (
            "evidence outcome is not machine-verifiable; use a JSON/YAML receipt with an explicit positive status or verdict"
        )
        return base
    try:
        if suffix == ".json":
            parsed_evidence = json.loads(raw.decode("utf-8", errors="replace"))
        else:
            parsed_evidence = yaml.safe_load(raw.decode("utf-8", errors="replace"))
    except Exception:
        base["failureStage"] = "structure"
        base["reason"] = "evidence receipt could not be parsed as structured JSON/YAML"
        return base
    if not isinstance(parsed_evidence, Mapping):
        base["failureStage"] = "structure"
        base["reason"] = (
            "evidence receipt must contain a structured object at the document root"
        )
        return base
    if not _module_identity_matches(parsed_evidence, module):
        base["failureStage"] = "structuredIdentity"
        base["reason"] = (
            "evidence receipt lacks structured module identity matching the selected module"
        )
        return base
    if not _release777_scope_matches(parsed_evidence):
        base["failureStage"] = "releaseScope"
        base["reason"] = (
            "evidence receipt is not explicitly scoped to Release 777 module readiness"
        )
        return base
    if not _environment_scope_matches(parsed_evidence, environment):
        base["failureStage"] = "environment"
        base["reason"] = (
            f"evidence receipt does not explicitly target the {environment} environment"
        )
        return base
    nonproduction_reason = _nonproduction_mode_reason(parsed_evidence, path_text)
    if nonproduction_reason:
        base["failureStage"] = "mode"
        base["reason"] = nonproduction_reason
        return base

    outcome_review = _structured_outcome_review(parsed_evidence)
    if not outcome_review["machineVerifiable"]:
        base["failureStage"] = "outcome"
        base["reason"] = (
            "evidence receipt has no top-level machine-verifiable status/verdict/outcome"
        )
        return base
    if outcome_review["negative"]:
        negative = outcome_review.get("negativeOutcome") or {}
        detail = f" at {negative.get('path')}" if negative.get("path") else ""
        base["failureStage"] = "outcome"
        base["reason"] = f"evidence receipt contains a negative/blocked outcome{detail}"
        base["outcomes"] = outcome_review["outcomes"]
        return base
    if not outcome_review["positive"]:
        base["failureStage"] = "outcome"
        base["reason"] = (
            "evidence receipt does not carry an explicit positive top-level status/verdict/outcome"
        )
        base["outcomes"] = outcome_review["outcomes"]
        return base

    return {
        "status": "PASS",
        "evidenceReference": evidence,
        "path": str(relative_path).replace("\\", "/"),
        "sha256": hashlib.sha256(raw).hexdigest(),
        "sizeBytes": len(raw),
        "outcomes": outcome_review["outcomes"],
        "reason": None,
    }


_EVIDENCE_FAILURE_STAGE_RANK = {
    "path": 0,
    "identity": 1,
    "semantics": 1,
    "structure": 2,
    "structuredIdentity": 3,
    "releaseScope": 4,
    "environment": 5,
    "mode": 6,
    "outcome": 7,
}


def _module_gates(
    modules: List[str],
    evidence_references: Mapping[str, Any],
    require_evidence: bool,
    environment: str = "production",
) -> List[Dict[str, Any]]:
    gates: List[Dict[str, Any]] = []
    missing_modules = [
        module
        for module in modules
        if not (
            isinstance(evidence_references, Mapping) and evidence_references.get(module)
        )
    ]
    discovery_index = (
        _discover_evidence_index(missing_modules) if missing_modules else {}
    )
    for module in modules:
        evidence = (
            evidence_references.get(module)
            if isinstance(evidence_references, Mapping)
            else None
        )
        if not evidence:
            # Auto-load project context: look for candidate receipt files in the
            # repository evidence locations. Discovery is fail-closed — every
            # candidate still passes through strict receipt validation, and a
            # discovered dry-run/blocked/unsigned file can never become PASS.
            discovered = discovery_index.get(module) or []
            if not discovered:
                status = "HOLD" if require_evidence else "NOT_EVALUATED"
                gates.append(
                    {
                        "module": module,
                        "status": status,
                        "evidenceReference": None,
                        "autoDiscoveredCandidates": 0,
                        "reason": "no module-specific authoritative receipt/evidence reference supplied or discovered",
                    }
                )
                continue
            validations = [
                _validate_module_evidence(
                    module, {"path": candidate}, environment=environment
                )
                for candidate in discovered
            ]
            passing = next(
                (item for item in validations if item["status"] == "PASS"), None
            )
            if passing is not None:
                passing["module"] = module
                passing["discoverySource"] = "repository-auto-load"
                passing["autoDiscoveredCandidates"] = len(discovered)
                gates.append(passing)
                continue
            # Report the candidate that progressed furthest through validation;
            # identity mismatches mean the file is simply not this module's
            # receipt, while a releaseScope/environment/outcome failure is the
            # actionable gap for a receipt that does belong to the module.
            best = max(
                validations,
                key=lambda item: _EVIDENCE_FAILURE_STAGE_RANK.get(
                    item.get("failureStage") or "path", 0
                ),
            )
            best["module"] = module
            best["discoverySource"] = "repository-auto-load"
            best["autoDiscoveredCandidates"] = len(discovered)
            best["discoveredCandidatePaths"] = discovered
            if not require_evidence and best["status"] == "HOLD":
                best["status"] = "NOT_EVALUATED"
                best["reason"] = "evidence validation disabled by caller"
            gates.append(best)
            continue
        validation = _validate_module_evidence(
            module, evidence, environment=environment
        )
        validation["module"] = module
        if not require_evidence and validation["status"] == "HOLD":
            validation["status"] = "NOT_EVALUATED"
            validation["reason"] = "evidence validation disabled by caller"
        gates.append(validation)
    return gates


def _live_probe_evidence(
    site_gates: List[Dict[str, Any]], enabled: bool
) -> List[Dict[str, Any]]:
    if not enabled:
        return [
            {
                "site": gate["site"],
                "status": "NOT_EVALUATED",
                "reason": "live probes disabled for this invocation",
            }
            for gate in site_gates
        ]
    try:
        from korenet_infrastructure.services.portal_ecosystem_orchestrator import (
            monitor,
        )

        monitored = monitor(correlation_id=f"R777-PROBE-{uuid.uuid4().hex[:8]}")
        probes = {
            str(item.get("key")).lower(): item
            for item in monitored.get("healthProbes") or []
            if isinstance(item, Mapping)
        }
    except Exception as exc:  # noqa: BLE001 - unavailable probe evidence fails closed
        logger.warning("Release777 live probe source unavailable: %s", exc)
        probes = {}

    results: List[Dict[str, Any]] = []
    for gate in site_gates:
        probe = probes.get(gate["site"])
        if not probe:
            results.append(
                {
                    "site": gate["site"],
                    "status": "HOLD",
                    "reason": "no live health probe evidence available",
                }
            )
        else:
            healthy = bool(probe.get("healthy"))
            results.append(
                {
                    "site": gate["site"],
                    "status": "PASS" if healthy else "HOLD",
                    "httpStatus": probe.get("httpStatus"),
                    "reachable": probe.get("reachable"),
                    "reason": (
                        None
                        if healthy
                        else "live health probe is unhealthy or unreachable"
                    ),
                }
            )
    return results


def _identity_gate(
    request: Mapping[str, Any], auth: Optional[Mapping[str, Any]]
) -> Dict[str, Any]:
    if not request["requireIdentityMatch"]:
        return {
            "status": "NOT_EVALUATED",
            "reason": "identity matching disabled by caller",
        }

    actor_aad = str(request.get("actorAadId") or "").lower()
    actor_upn = str(request.get("actorUpn") or "").lower()
    expected_aad = AUTHORIZED_AAD_OBJECT_ID.lower()
    expected_upn = AUTHORIZED_UPN.lower()

    reasons: List[str] = []
    if actor_aad != expected_aad:
        reasons.append("actorAadId does not match the authorized handoff identity")
    if actor_upn and actor_upn != expected_upn:
        reasons.append("actorUpn does not match the authorized handoff identity")

    # A direct bearer token is not proof of the Teams actor. The trusted paths
    # are: (1) the Teams bot's LICK-signed service call after it validates the
    # tenant-bound activity and injects actorAadId, or (2) a direct bearer whose
    # authenticated subject is the same AAD object id. Anything else is held.
    auth_method = (auth or {}).get("auth_method")
    auth_subject = str((auth or {}).get("user_id") or "").lower()
    if not actor_aad:
        reasons.append("tenant-bound Teams actorAadId is required")
    elif auth_method == "lick":
        pass
    elif auth_subject != actor_aad:
        reasons.append("authenticated subject does not match the claimed actorAadId")

    return {
        "status": "PASS" if not reasons else "HOLD",
        "authorizedAadObjectId": expected_aad,
        "authorizedUpn": expected_upn,
        "actorAadObjectIdPresent": bool(actor_aad),
        "authMethod": (auth or {}).get("auth_method"),
        "reasons": reasons,
    }


def _operation_gate(request: Mapping[str, Any]) -> Dict[str, Any]:
    operation = request["operation"]
    if operation == "status":
        return {"status": "PASS", "operation": operation, "mutation": False}
    if operation not in OPERATION_CHOICES:
        return {
            "status": "HOLD",
            "operation": operation,
            "mutation": False,
            "reason": f"operation must be one of {sorted(OPERATION_CHOICES)}; 'auto_go_live' is not a valid input choice",
        }
    return {"status": "PASS", "operation": operation, "mutation": False}


def _project_gate(request: Mapping[str, Any]) -> Dict[str, Any]:
    if not request.get("projectId"):
        return {"status": "HOLD", "reason": "projectId is required"}
    if request["environment"] not in {"production", "staging", "development"}:
        return {
            "status": "HOLD",
            "reason": "environment must be production, staging, or development",
        }
    return {
        "status": "PASS",
        "projectId": request["projectId"],
        "environment": request["environment"],
    }


def _pnr_gate(request: Mapping[str, Any]) -> Dict[str, Any]:
    if request["operation"] != "go_live_handoff":
        return {
            "status": "NOT_EVALUATED",
            "reason": "PNR is required only at the go-live execution boundary",
        }
    try:
        preflight = pnr_preflight(str(request["correlationId"]), source=_SOURCE)
        return {"status": "PASS", "preflight": preflight}
    except HTTPException as exc:
        return {
            "status": "HOLD",
            "reason": "PNR preflight did not pass; go-live remains fail-closed",
            "detail": exc.detail,
        }


def _required_actions(
    blocking: List[str],
    site_gates: List[Dict[str, Any]],
    artifact_gates: List[Dict[str, Any]],
    module_gates: List[Dict[str, Any]],
) -> List[str]:
    if not blocking:
        return [
            "create a service-specific runbook proposal with image, artifact digest, rollback reference, and receipt target",
            "obtain the exact human confirmation phrase before runbook execution",
        ]
    actions: List[str] = []
    missing_artifacts = [
        gate["artifact"] for gate in artifact_gates if gate.get("status") == "HOLD"
    ]
    if missing_artifacts:
        actions.append(
            "supply the missing authoritative 777 artifacts: "
            + ", ".join(missing_artifacts)
        )
    unregistered = [
        gate["site"]
        for gate in site_gates
        if gate.get("updateEligibility") == "BLOCKED_UNREGISTERED_TARGET"
    ]
    if unregistered:
        actions.append(
            "register these targets in the authoritative fleet/portal registry before targeting them: "
            + ", ".join(sorted(unregistered))
        )
    missing_modules = [
        gate["module"]
        for gate in module_gates
        if gate.get("status") == "HOLD" and not gate.get("failureStage")
    ]
    insufficient_modules = [
        gate["module"]
        for gate in module_gates
        if gate.get("status") == "HOLD" and gate.get("failureStage")
    ]
    if missing_modules:
        actions.append(
            "supply authoritative module receipts/evidence references for: "
            + ", ".join(sorted(missing_modules))
        )
    if insufficient_modules:
        actions.append(
            "produce current Release-777-scoped production readiness receipts "
            "(repo-local JSON/YAML, structured module identity, explicit production "
            "environment, positive machine-verifiable top-level outcome, no "
            "dry-run/shadow scope) for: " + ", ".join(sorted(insufficient_modules))
        )
    if any(
        "placeholder" in reason.lower() or "oauth" in reason.lower()
        for reason in blocking
    ):
        actions.append("resolve Teams/OAuth placeholders before publishing the card")
    actions.append(
        "use a registered runbook proposal for any production deployment or site update"
    )
    return list(dict.fromkeys(actions))


CARD_CONTRACT_PATH = Path("config/releases/777-auto-orchestration-card.v1.json")
CARD_TOP_LEVEL_KEYS = {"$schema", "type", "version", "body", "actions", "refresh"}


def _load_card_contract() -> Dict[str, Any]:
    path = _REPO_ROOT / CARD_CONTRACT_PATH
    if not path.is_file():
        raise FileNotFoundError(str(CARD_CONTRACT_PATH))
    card = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(card, dict):
        raise ValueError("card contract root must be an object")
    unknown = sorted(set(card) - CARD_TOP_LEVEL_KEYS)
    if unknown:
        raise ValueError(
            "non-standard top-level card properties: " + ", ".join(unknown)
        )
    serialized = json.dumps(card, separators=(",", ":"), ensure_ascii=False).lower()
    if "${" in serialized or "resolve_at_runtime" in serialized:
        raise ValueError("card contract contains unresolved runtime placeholders")
    if card.get("type") != "AdaptiveCard":
        raise ValueError("card type must be AdaptiveCard")
    if str(card.get("version")) != "1.5":
        raise ValueError("card version must be 1.5 for Teams universal actions")

    body = card.get("body") if isinstance(card.get("body"), list) else []
    inputs = [
        item
        for item in body
        if isinstance(item, dict) and str(item.get("type", "")).startswith("Input.")
    ]
    if not any(
        item.get("id") == "projectId" and item.get("isRequired") is True
        for item in inputs
    ):
        raise ValueError("card must require projectId")
    operation_input = next(
        (item for item in inputs if item.get("id") == "operation"), None
    )
    operation_values = {
        str(choice.get("value"))
        for choice in (operation_input or {}).get("choices", [])
        if isinstance(choice, dict)
    }
    if not operation_input or str(operation_input.get("value")) not in operation_values:
        raise ValueError("operation input default must be one of its declared choices")
    if not operation_values.issubset(OPERATION_CHOICES):
        raise ValueError(
            "operation input contains values unsupported by the orchestrator"
        )

    verbs: List[str] = []
    actions = card.get("actions") if isinstance(card.get("actions"), list) else []
    executable_actions = [action for action in actions if isinstance(action, dict)]
    verbs.extend(
        str(action.get("verb")) for action in executable_actions if action.get("verb")
    )
    refresh_action = (
        ((card.get("refresh") or {}).get("action") or {})
        if isinstance(card.get("refresh"), dict)
        else {}
    )
    if refresh_action.get("verb"):
        verbs.append(str(refresh_action["verb"]))
        executable_actions.append(refresh_action)
    unsupported = [verb for verb in verbs if verb not in SUPPORTED_VERBS]
    if not verbs or unsupported:
        raise ValueError(
            "card contains unsupported or missing action verbs: "
            + ", ".join(unsupported or ["none"])
        )
    for action in executable_actions:
        if action.get("type") != "Action.Execute":
            continue
        fallback = action.get("fallback")
        if not isinstance(fallback, dict) or fallback.get("type") != "Action.Submit":
            raise ValueError(
                "every Action.Execute must carry an Action.Submit fallback for older Teams clients"
            )
    return card


def _card_for_runtime(card: Mapping[str, Any]) -> Tuple[Dict[str, Any], str]:
    """Return the validated card with optional runtime-only refresh audience.

    The canonical artifact remains placeholder-free. A concrete Teams MRI may be
    supplied through deployment configuration; unresolved placeholder text is
    never emitted into a card.
    """
    runtime_card = copy.deepcopy(dict(card))
    mri = (os.environ.get("RELEASE777_AUTHORIZED_TEAMS_MRI") or "").strip()
    if mri and "${" not in mri and mri.upper() != "RESOLVE_AT_RUNTIME":
        refresh = runtime_card.setdefault("refresh", {})
        if isinstance(refresh, dict):
            refresh["userIds"] = [mri]
            return runtime_card, "CONFIGURED"
    return runtime_card, "NOT_CONFIGURED"


def _evaluate_release777(
    payload: Mapping[str, Any], auth: Optional[Mapping[str, Any]] = None
) -> Dict[str, Any]:
    request = _normalise_request(payload)
    blocking: List[str] = []

    if request["verb"] not in SUPPORTED_VERBS:
        blocking.append(f"unsupported verb '{request['verb']}'")
    blocking.extend(
        f"conflicting protected field '{key}' between card data and Teams input values"
        for key in request["protectedFieldConflicts"]
    )

    project_gate = _project_gate(request)
    operation_gate = _operation_gate(request)
    identity_gate = _identity_gate(request, auth)
    registry = _registered_sites()
    evaluation_targets = dict(request["siteTargets"])
    if request["discoverRegisteredSites"]:
        for key, entry in (registry.get("entries") or {}).items():
            host = str(entry.get("host") or "").strip()
            if host and key not in evaluation_targets:
                evaluation_targets[key] = (
                    host
                    if host.startswith(("https://", "http://"))
                    else f"https://{host}/"
                )
    site_gates = _site_gates(evaluation_targets, registry)
    artifact_gates = [_validate_artifact(name) for name in EXPECTED_ARTIFACTS]
    module_gates = _module_gates(
        request["modules"],
        request["evidenceReferences"],
        request["requireEvidence"],
        environment=request["environment"],
    )
    live_probe_gates = _live_probe_evidence(site_gates, request["includeLiveProbes"])
    pnr_gate = _pnr_gate(request)

    for gate in [project_gate, operation_gate, identity_gate, pnr_gate]:
        if gate.get("status") in {"HOLD", "BLOCKED"}:
            blocking.append(str(gate.get("reason") or f"{gate.get('status')} gate"))
    if registry.get("status") != "PASS":
        blocking.append("authoritative site registry discovery did not pass")
    blocking.extend(
        f"{gate['site']}: {gate.get('reason')}"
        for gate in site_gates
        if gate.get("status") == "HOLD"
    )
    blocking.extend(
        f"{gate['artifact']}: {gate.get('reason')}"
        for gate in artifact_gates
        if gate.get("status") == "HOLD"
    )
    if request["requireEvidence"]:
        blocking.extend(
            f"{gate['module']}: {gate.get('reason')}"
            for gate in module_gates
            if gate.get("status") == "HOLD"
        )
    if request["includeLiveProbes"]:
        blocking.extend(
            f"{gate['site']}: {gate.get('reason')}"
            for gate in live_probe_gates
            if gate.get("status") == "HOLD"
        )

    # Deduplicate while preserving order.
    blocking = list(dict.fromkeys(item for item in blocking if item))

    execution_boundary = {
        "executed": False,
        "executionSurface": "registered runbook-executor only",
        "cardSurface": "validation/status/proposal boundary only",
        "confirmationRequired": "CONFIRM RUNBOOK EXECUTION: <runbookId>",
        "pnrPreflightRequired": True,
        "rollbackRequired": True,
        "noSyntheticPass": True,
    }

    if blocking:
        decision = "HOLD"
        success = True  # the evaluation succeeded; the release is held
    elif request["operation"] in {"validate", "load"}:
        decision = "VALIDATED"
        success = True
    elif request["operation"] == "prepare":
        decision = "PREPARED_NOT_DEPLOYED"
        success = True
    else:
        decision = "READY_FOR_RUNBOOK_PROPOSAL_NOT_EXECUTED"
        success = True

    timestamp = utc_now()
    response: Dict[str, Any] = {
        "success": success,
        "decision": decision,
        "status": decision,
        "eventType": "release777.orchestration.evaluated",
        "correlationId": request["correlationId"],
        "causationId": request["correlationId"],
        "timestampUtc": timestamp,
        "verb": request["verb"],
        "operation": request["operation"],
        "project": project_gate,
        "identityGate": identity_gate,
        "operationGate": operation_gate,
        "pnrGate": pnr_gate,
        "siteDiscovery": {
            "status": registry.get("status"),
            "errors": registry.get("errors"),
            "registryFiles": registry.get("registryFiles"),
            "registeredSiteCount": len(registry.get("entries") or {}),
        },
        "siteGates": site_gates,
        "artifactGates": artifact_gates,
        "moduleGates": module_gates,
        "liveProbeGates": live_probe_gates,
        "blockingReasons": blocking,
        "requiredActions": _required_actions(
            blocking, site_gates, artifact_gates, module_gates
        ),
        "executionBoundary": execution_boundary,
        "receipt": {
            "releaseClass": "777",
            "projectId": request.get("projectId"),
            "releaseId": request.get("releaseId"),
            "correlationId": request["correlationId"],
            "decision": decision,
            "evaluatedAt": timestamp,
            "evidencePreserved": True,
        },
    }
    signature = lick_sign(response)
    if signature:
        response["lick"] = signature

    _persist_best_effort(response)
    return response


def _persist_best_effort(response: Mapping[str, Any]) -> None:
    try:
        from korenet_infrastructure.api.business_module_base import persist_event

        persist_event(
            "release777-orchestration",
            "RELEASE777_EVALUATED",
            str(response.get("correlationId")),
            dict(response),
            seal=True,
            seal_type="RELEASE777_EVALUATION",
        )
    except (
        Exception
    ) as exc:  # noqa: BLE001 - persistence failure is routed, never hidden
        logger.error(
            "Release777 audit persistence failed correlationId=%s errorType=%s",
            response.get("correlationId"),
            type(exc).__name__,
        )
        emit_error_event(
            code="RELEASE777_AUDIT_PERSISTENCE_FAILED",
            message="Release777 evaluation receipt could not be persisted durably",
            category="infrastructure",
            correlation_id=str(response.get("correlationId") or "unknown"),
            source=_SOURCE,
            severity="CRITICAL",
            context={"errorType": type(exc).__name__},
        )


def _sas_matrix_path() -> Path:
    return (
        _REPO_ROOT
        / "config"
        / "evidence"
        / "korenet-sas-evidencepac-receipt-dependencies.json"
    )


def _load_sas_card() -> Dict[str, Any]:
    card_path = _REPO_ROOT / SAS_CARD_RELATIVE_PATH
    if not card_path.is_file():
        raise FileNotFoundError("Sovereign SAS Adaptive Card contract is missing")
    card = json.loads(card_path.read_text(encoding="utf-8"))
    if (
        not isinstance(card, dict)
        or card.get("type") != "AdaptiveCard"
        or card.get("version") != "1.5"
    ):
        raise ValueError("Sovereign SAS Adaptive Card contract is invalid")
    matrix = load_matrix(_sas_matrix_path())
    action_map = {
        str(action.get("verb")): action
        for action in card.get("actions", [])
        if isinstance(action, dict)
    }
    if set(action_map) != SUPPORTED_SAS_VERBS:
        raise ValueError(
            "Sovereign SAS Adaptive Card actions do not match the supported verbs"
        )
    for action in action_map.values():
        data = action.get("data")
        if (
            action.get("type") != "Action.Execute"
            or not isinstance(data, dict)
            or data.get("matrixId") != matrix["matrixId"]
            or data.get("matrixVersion") != matrix.get("version")
            or data.get("releaseClass") != matrix.get("releaseClass")
        ):
            raise ValueError(
                "Sovereign SAS Adaptive Card action metadata does not match the receipt matrix"
            )
    return card


def _sas_receipt_inputs(
    payload: Mapping[str, Any]
) -> tuple[list[Dict[str, Any]], list[str]]:
    discovered, discovery_issues = discover_receipts(
        _REPO_ROOT / "config" / "evidence" / "receipts"
    )
    combined = list(discovered)
    supplied = payload.get("receipts")
    if isinstance(supplied, Mapping):
        for receipt_or_list in supplied.values():
            if isinstance(receipt_or_list, list):
                combined.extend(
                    item for item in receipt_or_list if isinstance(item, Mapping)
                )
                if any(not isinstance(item, Mapping) for item in receipt_or_list):
                    discovery_issues.append("MALFORMED_RECEIPT_ENTRY")
            elif isinstance(receipt_or_list, Mapping):
                combined.append(dict(receipt_or_list))
            else:
                discovery_issues.append("MALFORMED_RECEIPT_ENTRY")
    elif isinstance(supplied, list):
        combined.extend(item for item in supplied if isinstance(item, Mapping))
        if any(not isinstance(item, Mapping) for item in supplied):
            discovery_issues.append("MALFORMED_RECEIPT_ENTRY")
    elif supplied is not None:
        discovery_issues.append("MALFORMED_RECEIPT_COLLECTION")
    return combined, discovery_issues


def _evaluate_sas_action(
    payload: Mapping[str, Any], auth: Optional[Mapping[str, Any]]
) -> Dict[str, Any]:
    merged = _merge_invoke_payload(payload)
    verb = str(merged.get("verb") or "")
    correlation_id = str(merged.get("correlationId") or "")
    try:
        correlation_id = str(uuid.UUID(correlation_id))
    except ValueError:
        correlation_id = str(uuid.uuid4())

    identity_request = {
        "requireIdentityMatch": True,
        "actorAadId": merged.get("actorAadId"),
        "actorUpn": merged.get("actorUpn"),
    }
    identity_gate = _identity_gate(identity_request, auth)
    matrix = load_matrix(_sas_matrix_path())
    receipts, discovery_issues = _sas_receipt_inputs(merged)
    runtime_digest = next(
        (
            str(receipt["digestValue"])
            for receipt in receipts
            if receipt.get("receiptType") == "RUNTIME_DIGEST"
            and isinstance(receipt.get("digestValue"), str)
        ),
        None,
    )
    config_digest = next(
        (
            str(receipt["digestValue"])
            for receipt in receipts
            if receipt.get("receiptType") == "CONFIG_DIGEST"
            and isinstance(receipt.get("digestValue"), str)
        ),
        None,
    )
    blockers: List[str] = []
    if verb not in SUPPORTED_SAS_VERBS:
        blockers.append("UNSUPPORTED_SAS_ACTION")
    if merged.get("matrixId") != matrix.get("matrixId"):
        blockers.append("MATRIX_ID_MISMATCH")
    if merged.get("matrixVersion") != matrix.get("version"):
        blockers.append("MATRIX_VERSION_MISMATCH")
    if merged.get("releaseClass") != matrix.get("releaseClass"):
        blockers.append("RELEASE_CLASS_MISMATCH")
    if identity_gate.get("status") != "PASS":
        blockers.append("IDENTITY_GATE_HOLD")

    required_flags: Dict[str, Any] = {"failClosed": True}
    if verb == "korenet.sas.evidencepac.evaluate":
        required_flags.update({"discoverNewEvidence": True, "reconcile": True})
    elif verb == "korenet.sas.evidencepac.go_live":
        required_flags.update(
            {
                "requireAllFunctionDependencies": True,
                "publishNewVersionOnPass": True,
                "immutablePublication": True,
                "requirePublicationDigest": True,
                "requireRuntimeReceipt": True,
                "noSyntheticPass": True,
            }
        )
    elif verb == "korenet.sas.transaction.execute":
        required_flags.update(
            {
                "requireReceiptDependencies": True,
                "rejectDuplicateTransactions": True,
                "ambiguousTransferAutoReplay": False,
            }
        )
    elif verb == "korenet.sas.transaction.receipt":
        required_flags.update(
            {
                "requireRuntimeReceipt": True,
                "requireTransactionCorrelation": True,
            }
        )
    for flag, expected in required_flags.items():
        if merged.get(flag) is not expected:
            blockers.append(f"REQUIRED_POLICY_FLAG_INVALID:{flag}")

    if verb == "korenet.sas.evidencepac.evaluate":
        dependency_result = evaluate_receipt_matrix(
            receipts=receipts,
            correlation_id=correlation_id,
            matrix_path=_sas_matrix_path(),
            discovery_issues=discovery_issues,
            runtime_digest=runtime_digest,
            config_digest=config_digest,
        )
        decision = (
            "EVIDENCE_MATRIX_PASS" if dependency_result["status"] == "PASS" else "HOLD"
        )
        blockers.extend(
            reason
            for function_result in dependency_result["functions"].values()
            for reason in function_result.get("blockingReasons", [])
        )
        selected_function = None
    else:
        function_name = {
            "korenet.sas.evidencepac.go_live": "korenet.sas.evidencepac.go_live",
            "korenet.sas.transaction.execute": "korenet.sas.transaction.execute",
            "korenet.sas.transaction.receipt": "korenet.sas.transaction.receipt",
        }[verb]
        dependency_result = evaluate_receipt_dependencies(
            function_name=function_name,
            receipts=receipts,
            runtime_digest=runtime_digest,
            config_digest=config_digest,
            correlation_id=correlation_id,
            matrix_path=_sas_matrix_path(),
            discovery_issues=discovery_issues,
        )
        selected_function = function_name
        blockers.extend(dependency_result.get("blockingReasons", []))
        decision = (
            "HOLD"
            if dependency_result["status"] != "PASS"
            else "EVIDENCE_PASS_RUNBOOK_REQUIRED"
        )

    pnr_gate: Dict[str, Any] = {
        "status": "NOT_EVALUATED",
        "reason": "PNR is checked only when evidence passes a gated handoff action",
    }
    if decision == "EVIDENCE_PASS_RUNBOOK_REQUIRED" and verb in {
        "korenet.sas.evidencepac.go_live",
        "korenet.sas.transaction.execute",
    }:
        try:
            pnr = pnr_preflight(correlation_id, source=_SOURCE)
            pnr_gate = {"status": "PASS", "preflight": pnr}
            decision = "READY_FOR_RUNBOOK_PROPOSAL_NOT_EXECUTED"
        except HTTPException as exc:
            pnr_gate = {"status": "HOLD", "detail": exc.detail}
            blockers.append("PNR_PREFLIGHT_HOLD")
            decision = "HOLD"

    blockers = list(dict.fromkeys(blockers))
    if blockers:
        decision = "HOLD"
    receipt_fingerprints = sorted(
        str(receipt.get("evidenceDigest") or "")
        for receipt in receipts
        if isinstance(receipt, Mapping)
    )
    idempotency_key = hashlib.sha256(
        json.dumps(
            {
                "verb": verb,
                "correlationId": correlation_id,
                "matrixId": matrix.get("matrixId"),
                "matrixVersion": matrix.get("version"),
                "releaseClass": matrix.get("releaseClass"),
                "actorAadId": identity_request["actorAadId"],
                "receiptDigests": receipt_fingerprints,
            },
            sort_keys=True,
            separators=(",", ":"),
        ).encode("utf-8")
    ).hexdigest()
    timestamp = utc_now()
    result: Dict[str, Any] = {
        "success": True,
        "status": decision,
        "decision": decision,
        "eventType": "release777.sas.action.evaluated",
        "correlationId": correlation_id,
        "causationId": str(merged.get("causationId") or correlation_id),
        "timestampUtc": timestamp,
        "idempotencyKey": idempotency_key,
        "verb": verb,
        "matrixId": matrix.get("matrixId"),
        "matrixVersion": matrix.get("version"),
        "releaseClass": matrix.get("releaseClass"),
        "identityGate": identity_gate,
        "receiptEvaluation": dependency_result,
        "selectedFunction": selected_function,
        "discoveredReceiptCount": len(receipts),
        "discoveryIssues": list(dict.fromkeys(discovery_issues)),
        "pnrGate": pnr_gate,
        "blockingReasons": blockers,
        "requiredActions": (
            [
                "Register and propose the applicable Release 777 runbook; execution remains separately confirmed and PNR-gated."
            ]
            if decision == "READY_FOR_RUNBOOK_PROPOSAL_NOT_EXECUTED"
            else []
        ),
        "runbookHandoff": {
            "status": "NOT_CREATED",
            "runbookId": None,
            "reason": "No SAS Release 777 runbook is registered by this card surface.",
        },
        "executionBoundary": {
            "executed": False,
            "activationPerformed": False,
            "publicationCreated": False,
            "transactionSubmitted": False,
            "ambiguousTransferAutoReplay": False,
            "executionAuthorized": False,
            "executionSurface": "registered runbook-executor only",
            "confirmationRequired": "CONFIRM RUNBOOK EXECUTION: <runbookId>",
            "pnrPreflightRequired": True,
            "noSyntheticPass": True,
        },
    }
    signature = lick_sign(result)
    if signature:
        result["lick"] = signature
    _persist_best_effort(result)
    return result


@release777_router.get("/health")
async def release777_health() -> Dict[str, Any]:
    return {
        "success": True,
        "service": "release777-orchestrator",
        "verbs": sorted(SUPPORTED_VERBS),
        "sasVerbs": sorted(SUPPORTED_SAS_VERBS),
        "operationChoices": sorted(OPERATION_CHOICES),
        "executionBoundary": "registered runbook-executor with PNR preflight and exact human confirmation",
        "mode": "EVIDENCE_GATED_NO_DIRECT_EXECUTION",
    }


@release777_router.get("/card")
async def release777_card_contract(
    auth: Dict[str, Any] = Depends(bearer_auth_dependency),
) -> Dict[str, Any]:
    correlation_id = f"R777-CARD-{uuid.uuid4().hex[:12].upper()}"
    try:
        card = _load_card_contract()
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        event = emit_error_event(
            code="RELEASE777_CARD_CONTRACT_INVALID",
            message=f"Release777 card contract is unavailable or invalid: {type(exc).__name__}",
            category="infrastructure",
            correlation_id=correlation_id,
            source=_SOURCE,
            severity="HIGH",
            context={"cardContract": str(CARD_CONTRACT_PATH)},
        )
        raise HTTPException(status_code=503, detail=event["error"]) from exc

    timestamp = utc_now()
    runtime_card, refresh_audience = _card_for_runtime(card)
    return {
        "success": True,
        "eventType": "release777.card.loaded",
        "correlationId": correlation_id,
        "causationId": correlation_id,
        "timestampUtc": timestamp,
        "cardContract": str(CARD_CONTRACT_PATH),
        "validation": "PASS",
        "refreshAudience": refresh_audience,
        "executionBoundary": "validation_status_and_runbook_proposal_only",
        "card": runtime_card,
    }


@release777_router.get("/sas/card")
async def release777_sas_card_contract(
    auth: Dict[str, Any] = Depends(bearer_auth_dependency),
) -> Dict[str, Any]:
    correlation_id = str(uuid.uuid4())
    try:
        card = _load_sas_card()
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        event = emit_error_event(
            code="RELEASE777_SAS_CARD_CONTRACT_INVALID",
            message="Sovereign SAS card contract is unavailable or invalid",
            category="infrastructure",
            correlation_id=correlation_id,
            source=_SOURCE,
            severity="HIGH",
            context={"errorType": type(exc).__name__},
        )
        raise HTTPException(status_code=503, detail=event["error"]) from exc

    for action in card["actions"]:
        action["data"]["correlationId"] = correlation_id
    response = {
        "success": True,
        "eventType": "release777.sas.card.loaded",
        "correlationId": correlation_id,
        "causationId": correlation_id,
        "timestampUtc": utc_now(),
        "matrixId": "korenet.sas.evidencepac.receipt-dependencies",
        "matrixVersion": "1.0.0",
        "releaseClass": "777",
        "executionBoundary": "evaluation_and_governed_handoff_only",
        "card": card,
    }
    _persist_best_effort(response)
    return response


@release777_router.post("/status")
async def release777_status(
    payload: Dict[str, Any] = Body(default_factory=dict),
    auth: Dict[str, Any] = Depends(bearer_auth_dependency),
) -> Dict[str, Any]:
    return _evaluate_release777(payload, auth)


@release777_router.post("/receipt-dependencies/evaluate")
async def release777_receipt_dependencies(
    payload: Dict[str, Any] = Body(default_factory=dict),
    auth: Dict[str, Any] = Depends(bearer_auth_dependency),
) -> Dict[str, Any]:
    """Evaluate signed receipts without creating, publishing, or replaying them."""
    try:
        correlation_id = str(uuid.UUID(str(payload.get("correlationId") or "")))
    except ValueError:
        correlation_id = str(uuid.uuid4())
    function_name = str(payload.get("function") or "")
    try:
        receipts, discovery_issues = _sas_receipt_inputs(payload)
        if function_name:
            result = evaluate_receipt_dependencies(
                function_name=function_name,
                receipts=receipts,
                runtime_digest=payload.get("runtimeDigest"),
                config_digest=payload.get("configDigest"),
                correlation_id=correlation_id,
                matrix_path=_sas_matrix_path(),
                discovery_issues=discovery_issues,
            )
        else:
            result = evaluate_receipt_matrix(
                receipts=receipts,
                correlation_id=correlation_id,
                matrix_path=_sas_matrix_path(),
                discovery_issues=discovery_issues,
            )
        response = {
            **result,
            "eventType": "release777.sas.receipt_dependencies.evaluated",
            "correlationId": correlation_id,
            "causationId": str(payload.get("causationId") or correlation_id),
            "timestampUtc": utc_now(),
            "executionAuthorized": False,
            "activationPerformed": False,
        }
        _persist_best_effort(response)
        return response
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        event = emit_error_event(
            code="RELEASE777_RECEIPT_DEPENDENCY_INVALID",
            message="Receipt dependency evaluation failed",
            category="compliance",
            correlation_id=correlation_id,
            source=_SOURCE,
            severity="HIGH",
            context={"errorType": type(exc).__name__},
        )
        return {
            "status": "HOLD",
            "decision": "HOLD",
            "matrixId": "korenet.sas.evidencepac.receipt-dependencies",
            "function": function_name or None,
            "correlationId": correlation_id,
            "causationId": correlation_id,
            "timestampUtc": utc_now(),
            "eventType": "release777.sas.receipt_dependencies.failed",
            "blockingReasons": ["RECEIPT_DEPENDENCY_EVALUATION_FAILED"],
            "executionAuthorized": False,
            "activationPerformed": False,
            "error": event["error"],
        }


@release777_router.post("/invoke")
async def release777_invoke(
    payload: Dict[str, Any] = Body(...),
    auth: Dict[str, Any] = Depends(bearer_auth_dependency),
) -> Dict[str, Any]:
    """Handle the bot-forwarded Teams invoke and return a Teams invoke body."""
    try:
        verb = str(_merge_invoke_payload(payload).get("verb") or "")
        if verb in SUPPORTED_SAS_VERBS:
            result = _evaluate_sas_action(payload, auth)
            facts = [
                {"title": "Decision", "value": result["decision"]},
                {"title": "Correlation", "value": result["correlationId"]},
                {"title": "Idempotency", "value": result["idempotencyKey"][:16]},
                {
                    "title": "Execution",
                    "value": "Not executed - governed runbook boundary preserved",
                },
            ]
            for reason in result.get("blockingReasons", [])[:6]:
                facts.append({"title": "Hold", "value": str(reason)[:180]})
            card = {
                "type": "AdaptiveCard",
                "version": "1.5",
                "body": [
                    {
                        "type": "TextBlock",
                        "text": "KoreNet Sovereign SAS - Release 777 evidence result",
                        "weight": "Bolder",
                        "size": "Medium",
                        "wrap": True,
                    },
                    {"type": "FactSet", "facts": facts},
                    {
                        "type": "TextBlock",
                        "text": "PASS means evidence eligibility only. This card did not publish, activate, upload, submit, or settle anything. Any state change requires a registered runbook, exact human confirmation, and passing PNR preflight.",
                        "wrap": True,
                    },
                ],
                "refresh": {
                    "action": {
                        "type": "Action.Execute",
                        "title": "Refresh SAS evidence status",
                        "verb": "korenet.sas.evidencepac.evaluate",
                        "data": {
                            "matrixId": result["matrixId"],
                            "matrixVersion": result["matrixVersion"],
                            "releaseClass": result["releaseClass"],
                            "discoverNewEvidence": True,
                            "reconcile": True,
                            "failClosed": True,
                            "correlationId": result["correlationId"],
                        },
                    }
                },
            }
            return {
                "statusCode": 200,
                "type": "application/vnd.microsoft.card.adaptive",
                "value": card,
                "orchestration": result,
            }
        result = _evaluate_release777(payload, auth)
    except Exception as exc:  # noqa: BLE001
        correlation_id = f"R777-ERR-{uuid.uuid4().hex[:12].upper()}"
        event = emit_error_event(
            code="RELEASE777_EVALUATION_FAILED",
            message=f"Release777 evaluation failed: {type(exc).__name__}",
            category="infrastructure",
            correlation_id=correlation_id,
            source=_SOURCE,
            severity="HIGH",
        )
        return {
            "statusCode": 500,
            "type": "application/vnd.microsoft.error",
            "value": {
                "code": "Release777EvaluationFailed",
                "message": "Release 777 evaluation failed; the error was routed for investigation.",
                "correlationId": correlation_id,
                "error": event["error"],
            },
        }

    facts = [
        {"title": "Decision", "value": result["decision"]},
        {"title": "Correlation", "value": result["correlationId"]},
        {"title": "Operation", "value": result["operation"]},
        {"title": "Execution", "value": "Not executed — runbook boundary preserved"},
    ]
    for reason in result.get("blockingReasons", [])[:6]:
        facts.append({"title": "Hold", "value": reason[:180]})

    return {
        "statusCode": 200,
        "type": "application/vnd.microsoft.card.adaptive",
        "value": {
            "type": "AdaptiveCard",
            "version": "1.5",
            "body": [
                {
                    "type": "TextBlock",
                    "text": "KoreNet 777 Orchestration — evidence-gated status",
                    "weight": "Bolder",
                    "size": "Medium",
                },
                {"type": "FactSet", "facts": facts},
                {
                    "type": "TextBlock",
                    "text": "No production publishing, site update, financial execution, or synthetic PASS was performed. Any go-live requires a registered runbook proposal, PNR preflight, rollback reference, evidence receipts, and the exact human confirmation phrase.",
                    "wrap": True,
                    "isSubtle": True,
                },
            ],
            "refresh": {
                "action": {
                    "type": "Action.Execute",
                    "verb": "korenet.777.status",
                    "data": {"releaseClass": "777", "scope": "all-sites"},
                }
            },
        },
        "orchestration": result,
    }
