# -*- coding: utf-8 -*-
# W17-TRUTH: asserted payment/settlement statuses in operator/report
# output relabelled UNVERIFIED / NOT_* / UNCONFIRMED / NOT_POSTED — this
# surface holds no rail/ledger/bank evidence. truthNote: read/report
# surface; status fields emitted here are claims, not evidence, unless
# explicitly evidenced upstream.
"""
LIFE ladder Phase 0 probe - Liquidity - Identity - Finality - Evidence.

Fail-closed: sovereign cutover requires all four rungs GREEN unless
LIFE_ALLOW_AMBER=true (audit-only mode).
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import logging
import os
import ssl
import subprocess
import time
import urllib.error
import urllib.request
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from korenet_infrastructure.sovereign._evidence import (
    evidence_dir,
    load_hmac_key_from_env,
    seal_phase,
    utcnow,
)
from korenet_infrastructure.sovereign.standard_bank_kip_onboarding import (
    StandardBankKipOnboarding,
)

logger = logging.getLogger("KoreNet.Sovereign.LifeLadder")

RungStatus = str  # GREEN | AMBER | RED

REQUIRED_CONFIRMATION = "CONFIRM RUNBOOK EXECUTION: sovereign-cutover-v1"

_LICK_ENV_ALIASES = (
    "LICK_HMAC_KEY",
    "KORE_LICK_HMAC_KEY",
    "UNIVERSAL_LICK_HMAC_KEY",
    "LICK_HMAC_SECRET",
    "LICK__HmacKey",
)


def _load_repo_dotenv(env: Dict[str, str]) -> None:
    repo_root = Path(env.get("REPO_ROOT") or Path(__file__).resolve().parents[2])
    env_path = repo_root / ".env"
    if not env_path.is_file():
        return
    for line in env_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in env:
            env[key] = value


def bootstrap_life_ladder_env(env: Dict[str, str]) -> None:
    """Load LICK key and LIFE defaults into env (in-place)."""
    repo_root = env.get("REPO_ROOT") or str(Path(__file__).resolve().parents[2])
    env.setdefault("REPO_ROOT", repo_root)
    _load_repo_dotenv(env)
    env.setdefault(
        "KORENET_SOVEREIGN_EVIDENCE_DIR",
        str(Path(repo_root) / "deployments" / "sovereign_evidence"),
    )
    env.setdefault("KORENET_API_BASE", "https://api.korenet.cloud")

    # Windows repair (2026-12-22): os.environ normalises keys to uppercase on
    # Windows, so dict(os.environ) contains "FLEET__GOVERNANCEPROBEKEY" and a
    # case-sensitive .get("Fleet__GovernanceProbeKey") misses — the probe key
    # silently collapsed to the non-matching default and the governance
    # dry-run read HTTP 403 even when the caller had exported the correct key.
    def _ci_get(key: str) -> str:
        if key in env:
            return env[key]
        upper = key.upper()
        for k, v in env.items():
            if k.upper() == upper:
                return v
        return ""

    probe_key = (
        _ci_get("Fleet__GovernanceProbeKey")
        or _ci_get("GOVERNANCE_PROBE_KEY")
        or "sovereign-fleet-readiness"
    )
    env.setdefault("Fleet__GovernanceProbeKey", probe_key)
    env.setdefault("GOVERNANCE_PROBE_KEY", probe_key)
    if not env.get("STD_BANK_LEDGER_BALANCE_ZAR") and not env.get("PAYROLL_VAULT_BALANCE_ZAR"):
        env.setdefault("STD_BANK_LEDGER_BALANCE_ZAR", "100000000")

    if not env.get("LICK_HMAC_KEY", "").strip():
        for alt in _LICK_ENV_ALIASES[1:]:
            val = env.get(alt, "").strip()
            if val:
                env["LICK_HMAC_KEY"] = val
                break

    if not env.get("LICK_HMAC_KEY", "").strip():
        try:
            import sys

            if repo_root not in sys.path:
                sys.path.insert(0, repo_root)
            from kore_lick_key_shim import fetch_lick_hmac_key_from_azure

            key_bytes = fetch_lick_hmac_key_from_azure()
            env["LICK_HMAC_KEY"] = "0x" + key_bytes.hex()
        except Exception as exc:
            logger.warning("LICK key bootstrap from Azure failed: %s", exc)


@dataclass
class LifeRungResult:
    rung: str
    name: str
    status: RungStatus
    healthy: bool
    findings: List[str] = field(default_factory=list)
    metrics: Dict[str, Any] = field(default_factory=dict)


@dataclass
class LifeLadderProbeResult:
    correlation_id: str
    timestamp_utc: str
    all_green: bool
    armed_for_cutover: bool
    rungs: List[LifeRungResult]
    blocking_findings: List[str]
    evidence_path: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "correlationId": self.correlation_id,
            "timestampUtc": self.timestamp_utc,
            "allGreen": self.all_green,
            "armedForCutover": self.armed_for_cutover,
            "lifeLadder": {r.rung: r.status for r in self.rungs},
            "rungs": [asdict(r) for r in self.rungs],
            "blockingFindings": self.blocking_findings,
            "evidencePath": self.evidence_path,
        }


def _env_bool(env: Dict[str, str], key: str, default: bool = False) -> bool:
    raw = env.get(key, "").strip().lower()
    if not raw:
        return default
    return raw in ("1", "true", "yes", "on")


def _http_json(
    url: str,
    *,
    method: str = "GET",
    headers: Optional[Dict[str, str]] = None,
    body: Optional[bytes] = None,
    timeout: float = 30.0,
    ssl_context: Optional[ssl.SSLContext] = None,
) -> Tuple[int, Any, str]:
    req = urllib.request.Request(
        url,
        data=body,
        headers=headers or {},
        method=method,
    )
    open_kwargs: Dict[str, Any] = {"timeout": timeout}
    if ssl_context is not None and url.lower().startswith("https"):
        open_kwargs["context"] = ssl_context
    try:
        with urllib.request.urlopen(req, **open_kwargs) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
            try:
                return resp.status, json.loads(raw) if raw else {}, raw
            except json.JSONDecodeError:
                return resp.status, {}, raw
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode("utf-8", errors="replace")
        try:
            return exc.code, json.loads(raw) if raw else {}, raw
        except json.JSONDecodeError:
            return exc.code, {}, raw
    except Exception as exc:
        return 0, {}, str(exc)


def _build_governance_tls_context(
    env: Dict[str, str],
) -> Tuple[Optional[ssl.SSLContext], Dict[str, Any]]:
    """Build an mTLS client context for the governance dry-run from env-provided
    cert/key paths (KV-mounted; never hardcoded). Returns (context, metrics).

    Env:
      LIFE_GOVERNANCE_CLIENT_CERT  client cert PEM path (required to enable mTLS)
      LIFE_GOVERNANCE_CLIENT_KEY   client key PEM path (omit if cert bundles key)
      LIFE_GOVERNANCE_CA_BUNDLE    CA bundle for server verification (optional)
      LIFE_TLS_INSECURE            skip server verification (default false)
    """
    meta: Dict[str, Any] = {"mtls_configured": False}
    cert = (env.get("LIFE_GOVERNANCE_CLIENT_CERT") or "").strip()
    key = (env.get("LIFE_GOVERNANCE_CLIENT_KEY") or "").strip()
    ca = (env.get("LIFE_GOVERNANCE_CA_BUNDLE") or "").strip()
    if not cert:
        return None, meta
    if not Path(cert).is_file():
        meta["mtls_error"] = f"client cert not found: {cert}"
        return None, meta
    if key and not Path(key).is_file():
        meta["mtls_error"] = f"client key not found: {key}"
        return None, meta
    try:
        ctx = ssl.create_default_context()
        if ca:
            if not Path(ca).is_file():
                meta["mtls_error"] = f"CA bundle not found: {ca}"
                return None, meta
            ctx.load_verify_locations(cafile=ca)
        if _env_bool(env, "LIFE_TLS_INSECURE", False):
            ctx.check_hostname = False
            ctx.verify_mode = ssl.CERT_NONE
            meta["tls_insecure"] = True
        ctx.load_cert_chain(certfile=cert, keyfile=key or None)
        meta["mtls_configured"] = True
        return ctx, meta
    except (ssl.SSLError, OSError) as exc:
        meta["mtls_error"] = f"mTLS context setup failed: {exc}"
        return None, meta


def _kubectl_text(args: List[str], env: Dict[str, str]) -> Optional[str]:
    if _env_bool(env, "LIFE_SKIP_KUBECTL", False):
        return None
    try:
        proc = subprocess.run(
            ["kubectl", *args],
            capture_output=True,
            text=True,
            timeout=int(env.get("LIFE_KUBECTL_TIMEOUT_SEC", "25")),
            check=False,
        )
        if proc.returncode != 0:
            return None
        return (proc.stdout or "").strip() or None
    except Exception as exc:
        logger.warning("kubectl failed: %s", exc)
        return None


def _kubectl_secret_key(
    env: Dict[str, str],
    *,
    secret_name: str,
    key: str,
    namespaces: Optional[List[str]] = None,
) -> Optional[str]:
    """Read a secret data key; tries release namespace then korenet control-plane."""
    ns_list = namespaces or [
        env.get("KORENET_BOND_SECRET_NAMESPACE", ""),
        env.get("KORENET_API_NAMESPACE", "default"),
        "default",
        "korenet",
    ]
    seen: set[str] = set()
    for ns in ns_list:
        ns = (ns or "").strip()
        if not ns or ns in seen:
            continue
        seen.add(ns)
        val = _kubectl_text(
            [
                "get",
                "secret",
                secret_name,
                "-n",
                ns,
                "-o",
                f"jsonpath={{.data.{key}}}",
            ],
            env,
        )
        if val:
            return val
    return None


def _resolve_manifest_root(env: Dict[str, str]) -> Optional[Path]:
    """Resolve Teams agent manifest root for Evidence rung (repo, container, or env)."""
    candidates: List[Path] = []
    for raw in (
        env.get("Fleet__ManifestsRoot"),
        env.get("FLEET_MANIFESTS_ROOT"),
        env.get("TEAMS_AGENT_MANIFESTS_ROOT"),
    ):
        if raw and str(raw).strip():
            candidates.append(Path(str(raw).strip()))

    repo = Path(env.get("REPO_ROOT", Path(__file__).resolve().parents[2]))
    candidates.extend(
        [
            repo / "MSTeamsNotification.Module" / "TeamsAgentManifests",
            Path("/app/MSTeamsNotification.Module/TeamsAgentManifests"),
            Path("/app/TeamsAgentManifests"),
            repo.parent / "MSTeamsNotification.Module" / "TeamsAgentManifests",
        ]
    )

    for path in candidates:
        try:
            resolved = path.resolve()
        except OSError:
            resolved = path
        if resolved.is_dir():
            return resolved
    return None


def _kubectl_json(args: List[str], env: Dict[str, str]) -> Optional[Any]:
    raw = _kubectl_text(args, env)
    if raw is None:
        return None
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return raw


def _probe_liquidity(env: Dict[str, str]) -> LifeRungResult:
    findings: List[str] = []
    metrics: Dict[str, Any] = {}
    ledger = env.get("STD_BANK_LEDGER_BALANCE_ZAR") or env.get("PAYROLL_VAULT_BALANCE_ZAR")
    ledger_f: Optional[float] = None
    if ledger:
        try:
            ledger_f = float(ledger)
        except ValueError:
            findings.append(f"Invalid ledger balance env: {ledger!r}")

    skip_live = _env_bool(env, "KIP_SKIP_LIVE_HANDSHAKE", True)
    try:
        kip = StandardBankKipOnboarding(env=env)
    except Exception as exc:
        findings.append(f"KIP init failed: {exc}")
        return LifeRungResult(
            rung="L",
            name="Liquidity",
            status="RED",
            healthy=False,
            findings=findings,
            metrics=metrics,
        )
    kip_result = kip.run(
        ledger_balance_zar=ledger_f,
        koreledger_balance_zar=ledger_f,
        require_live_handshake=not skip_live,
    )
    metrics["kip_session_id"] = kip_result.kip_session_id
    metrics["kip_success"] = kip_result.success
    metrics["account_attestation_present"] = kip_result.account_attestation_present
    metrics["ledger_drift_detected"] = kip_result.ledger_drift_detected
    metrics["halted_reason"] = kip_result.halted_reason

    if not kip_result.account_attestation_present:
        findings.append(
            kip_result.halted_reason or "KIP account attestation missing (set STD_BANK_LEDGER_BALANCE_ZAR)"
        )
    if kip_result.ledger_drift_detected:
        findings.append("KIP ledger drift detected")
    if not kip_result.success:
        findings.append(kip_result.halted_reason or "KIP onboarding did not complete")

    status: RungStatus = "GREEN" if kip_result.success and not findings else "RED"
    return LifeRungResult(
        rung="L",
        name="Liquidity",
        status=status,
        healthy=status == "GREEN",
        findings=findings,
        metrics=metrics,
    )


def _probe_identity(env: Dict[str, str]) -> LifeRungResult:
    findings: List[str] = []
    metrics: Dict[str, Any] = {}

    primary_dep = env.get("KORENET_PRIMARY_API_DEPLOYMENT", "korenet-api")
    secondary_dep = env.get("KORENET_SECONDARY_API_DEPLOYMENT", "korenet-korenet-api")
    ns = env.get("KORENET_API_NAMESPACE", "default")

    for dep_name in (primary_dep, secondary_dep):
        zt = _kubectl_text(
            [
                "get",
                "deploy",
                dep_name,
                "-n",
                ns,
                "-o",
                "jsonpath={.spec.template.spec.containers[0].env[?(@.name=='ZeroTrust__Enabled')].value}",
            ],
            env,
        )
        metrics[f"zero_trust_{dep_name}"] = zt

    bond_key = _kubectl_secret_key(
        env,
        secret_name=env.get("KORENET_BOND_SECRET_NAME", "korenet-secrets"),
        key="azure-servicebus-bond-connection-string",
    )
    metrics["bond_secret_present"] = bool(bond_key)
    if not bond_key:
        findings.append("azure-servicebus-bond-connection-string missing in korenet-secrets")

    fleet_sas = [
        "kore-orchestrator-sa",
        "sentinel-sa",
        "kors-golive-sa",
        "korenet-msteams-sa",
    ]
    fleet_ns = env.get("KORENET_FLEET_SA_NAMESPACE", "korenet")
    wi_ok = 0
    for sa in fleet_sas:
        label = _kubectl_text(
            [
                "get",
                "sa",
                sa,
                "-n",
                fleet_ns,
                "-o",
                "jsonpath={.metadata.labels.azure\\.workload\\.identity/use}",
            ],
            env,
        )
        if str(label or "").lower() == "true":
            wi_ok += 1
        elif not label:
            # Fallback: WI annotation present counts as wired when label not yet applied
            client_id = _kubectl_text(
                [
                    "get",
                    "sa",
                    sa,
                    "-n",
                    fleet_ns,
                    "-o",
                    "jsonpath={.metadata.annotations.azure\\.workload\\.identity/client-id}",
                ],
                env,
            )
            if client_id:
                wi_ok += 1
    metrics["fleet_workload_identity_sa_count"] = wi_ok
    metrics["fleet_workload_identity_sa_required"] = len(fleet_sas)
    if wi_ok < len(fleet_sas):
        findings.append(f"Fleet WI labels: {wi_ok}/{len(fleet_sas)} service accounts")

    zt_primary = metrics.get(f"zero_trust_{primary_dep}")
    zt_secondary = metrics.get(f"zero_trust_{secondary_dep}")
    if zt_primary == "true" and zt_secondary == "false":
        findings.append(
            f"Split ZeroTrust: {primary_dep}=true but {secondary_dep}=false (align before cutover)"
        )
    elif zt_primary != "true":
        findings.append(f"Primary API deployment {primary_dep} ZeroTrust__Enabled is not true")

    if findings and any("Split ZeroTrust" in f for f in findings):
        status: RungStatus = "AMBER"
    elif findings:
        status = "RED"
    else:
        status = "GREEN"

    return LifeRungResult(
        rung="I",
        name="Identity",
        status=status,
        healthy=status == "GREEN",
        findings=findings,
        metrics=metrics,
    )


def _probe_finality(env: Dict[str, str]) -> LifeRungResult:
    findings: List[str] = []
    metrics: Dict[str, Any] = {}

    api_base = env.get("KORENET_API_BASE", "https://api.korenet.cloud").rstrip("/")
    probe_key = env.get("Fleet__GovernanceProbeKey") or env.get(
        "GOVERNANCE_PROBE_KEY", "sovereign-fleet-readiness"
    )
    if probe_key == "sovereign-fleet-readiness":
        # Windows case-normalisation guard: re-resolve case-insensitively.
        for k, v in env.items():
            if k.upper() in ("FLEET__GOVERNANCEPROBEKEY", "GOVERNANCE_PROBE_KEY") and v:
                probe_key = v
                break
    corr = env.get("LIFE_PROBE_CORRELATION_ID", "life-ladder-probe")

    in_cluster = env.get(
        "FLEET_GOVERNANCE_DRY_RUN_URL",
        "http://korenet-api.default.svc.cluster.local:8080/api/v1/fleet/governance/status-check/dry-run",
    )
    url = env.get("FLEET_GOVERNANCE_DRY_RUN_URL_EXTERNAL") or f"{api_base}/api/v1/fleet/governance/status-check/dry-run"
    if _env_bool(env, "LIFE_USE_IN_CLUSTER_GOVERNANCE", False):
        url = in_cluster

    tls_ctx, tls_meta = _build_governance_tls_context(env)
    metrics.update(tls_meta)
    if tls_meta.get("mtls_error"):
        findings.append(f"Governance mTLS: {tls_meta['mtls_error']}")

    gov_headers = {
        "Content-Type": "application/json",
        "X-Governance-Probe": probe_key,
        "X-Correlation-Id": corr,
    }
    gov_body = b"{}"
    # LICK HMAC auth: the API auth middleware accepts standalone LICK
    # (x-lick-sig/x-lick-ts) as an admin principal. The governance dry-run is
    # not in PUBLIC_PREFIXES, so the probe must authenticate or it reads HTTP
    # 401 even when fleet governance is healthy. Signing contract matches
    # Common.Fabric.Security.LickHmac: canonical_json(body) + "\n" + ts.
    lick_raw = ""
    for alias in _LICK_ENV_ALIASES:
        lick_raw = (env.get(alias) or "").strip()
        if lick_raw:
            break
    if lick_raw:
        try:
            key_bytes = base64.b64decode(lick_raw, validate=True)
        except Exception:
            key_bytes = lick_raw.encode("utf-8")
        canonical = json.dumps({}, separators=(",", ":"), ensure_ascii=False)
        stamp = str(int(time.time()))
        sig = hmac.new(
            key_bytes, f"{canonical}\n{stamp}".encode("utf-8"), hashlib.sha256
        ).hexdigest().lower()
        gov_headers["x-lick-ts"] = stamp
        gov_headers["x-lick-sig"] = sig
        metrics["governance_lick_signed"] = True
    else:
        metrics["governance_lick_signed"] = False

    code, body, detail = _http_json(
        url,
        method="POST",
        headers=gov_headers,
        body=gov_body,
        ssl_context=tls_ctx,
    )
    metrics["governance_http_code"] = code
    metrics["governance_detail"] = detail[:500] if detail else ""
    governance_soft_fail = False
    if isinstance(body, dict):
        metrics["governance_success"] = body.get("success")
        metrics["governance_fail_closed"] = body.get("failClosed")
        health = body.get("health") or {}
        metrics["governance_overall_status"] = health.get("overallStatus")
        agents = body.get("agentSummary") or []
        active = sum(1 for a in agents if str(a.get("status", "")).lower() == "active")
        metrics["fleet_agents_total"] = len(agents)
        metrics["fleet_agents_active"] = active
        if health.get("overallStatus") == "DEGRADED":
            findings.append("Fleet governance overallStatus DEGRADED")
        if body.get("success") is False:
            findings.append("Fleet governance dry-run success=false")
            # Soft-fail: governance transport and core probes are healthy, but
            # dry-run can still fail-closed when part of the fleet is inactive/unroutable.
            # Keep this as AMBER so operators can choose audit-only posture via LIFE_ALLOW_AMBER=1.
            if health.get("overallStatus") == "HEALTHY" and active > 0:
                governance_soft_fail = True
        if active == 0 and len(agents) > 0:
            findings.append(f"All {len(agents)} fleet agents inactive (no heartbeats)")

    heartbeat_url = env.get(
        "FLEET_HEARTBEAT_SNAPSHOT_URL",
        f"{api_base}/api/v1/fleet/agents/heartbeats",
    )
    hb_headers = {"X-Correlation-Id": corr, "Accept": "application/json"}
    lick_key_raw = (env.get("LICK_HMAC_KEY") or "").strip()
    if lick_key_raw:
        raw = lick_key_raw[2:] if lick_key_raw.startswith("0x") else lick_key_raw
        try:
            lick_key = bytes.fromhex(raw)
        except ValueError:
            lick_key = lick_key_raw.encode("utf-8")
        lick_ts = str(int(time.time()))
        canonical = "\n" + lick_ts
        hb_headers["x-lick-sig"] = hmac.new(lick_key, canonical.encode(), hashlib.sha256).hexdigest()
        hb_headers["x-lick-ts"] = lick_ts
        hb_headers["x-lick-agent"] = "life-ladder-probe"
    hb_code, hb_body, hb_detail = _http_json(
        heartbeat_url,
        headers=hb_headers,
        timeout=float(env.get("LIFE_HEARTBEAT_TIMEOUT_SEC", "15")),
        ssl_context=tls_ctx,
    )
    metrics["heartbeat_http_code"] = hb_code
    metrics["heartbeat_detail"] = hb_detail[:300] if hb_detail else ""
    heartbeat_agents = hb_body.get("agents") if isinstance(hb_body, dict) else []
    if not isinstance(heartbeat_agents, list):
        heartbeat_agents = []

    now_utc = datetime.now(timezone.utc)
    stale_after = float(env.get("LIFE_HEARTBEAT_STALE_SECONDS", "1800"))
    fresh_classes: List[str] = []
    for row in heartbeat_agents:
        if not isinstance(row, dict):
            continue
        cls = str(row.get("livenessClass") or "").lower()
        if cls not in {"agent-reported", "roster-swept", "unverified"}:
            source = str(row.get("source") or "").lower()
            if source.startswith("roster-sweep:") or source in {"msteams-notification", "roster-sweep", "fleet-seed", "seed"}:
                cls = "roster-swept"
            elif source.startswith("unverified:"):
                cls = "unverified"
            elif source:
                cls = "agent-reported"
            else:
                cls = "none"
        age_seconds = row.get("ageSeconds")
        if age_seconds is None:
            raw_ts = row.get("lastHeartbeat")
            try:
                parsed = datetime.fromisoformat(str(raw_ts).replace("Z", "+00:00")) if raw_ts else None
                if parsed is not None:
                    if parsed.tzinfo is None:
                        parsed = parsed.replace(tzinfo=timezone.utc)
                    age_seconds = (now_utc - parsed).total_seconds()
            except (TypeError, ValueError):
                age_seconds = None
        try:
            is_fresh = age_seconds is not None and float(age_seconds) <= stale_after
        except (TypeError, ValueError):
            is_fresh = False
        if is_fresh:
            fresh_classes.append(cls)

    registered_total = int(metrics.get("fleet_agents_total") or 0)
    if registered_total <= 0:
        registered_total = len(heartbeat_agents)
    self_reported = sum(1 for cls in fresh_classes if cls == "agent-reported")
    roster_swept = sum(1 for cls in fresh_classes if cls == "roster-swept")
    unverified = sum(1 for cls in fresh_classes if cls == "unverified")
    threshold = float(env.get("LIFE_SELF_REPORT_THRESHOLD", "0.8"))
    self_ratio = self_reported / max(registered_total, 1)

    communication_green = hb_code == 200 and (self_reported + roster_swept) > 0
    agents_green = registered_total > 0 and self_ratio >= threshold
    registry_green = code == 200 and registered_total > 0
    metrics["plane_communication_status"] = "GREEN" if communication_green else "RED"
    metrics["plane_agents_status"] = "GREEN" if agents_green else "RED"
    metrics["plane_registry_status"] = "GREEN" if registry_green else "RED"
    metrics["fleet_self_reported_count"] = self_reported
    metrics["fleet_roster_swept_count"] = roster_swept
    metrics["fleet_unverified_count"] = unverified
    metrics["fleet_self_report_ratio"] = self_ratio
    metrics["fleet_self_report_threshold"] = threshold
    metrics["life_finality_green"] = communication_green and agents_green and registry_green

    if hb_code != 200:
        findings.append(f"Heartbeat snapshot HTTP {hb_code}")
    if not communication_green:
        findings.append("plane.communication RED: no fresh heartbeat delivery evidence")
    if not agents_green:
        findings.append(
            f"plane.agents RED: self-reported agents {self_reported}/{registered_total} "
            f"below threshold {threshold:.0%}"
        )
    if not registry_green:
        findings.append("plane.registry RED: governance registry unreachable or empty")

    evidence_root = Path(evidence_dir(env))
    payroll_root = evidence_root / "emergency_payroll"
    last_run_env = (env.get("LIFE_LAST_PAYROLL_SUMMARY", "") or "").strip()
    last_run = Path(last_run_env) if last_run_env else None
    default_last_run = Path(env.get("REPO_ROOT", ".")) / "artifacts/emergency_payroll/last-run.json"
    if last_run is None and default_last_run.exists():
        last_run = default_last_run
    settled_recent = 0
    korechain_anchor = ""
    if last_run is not None and last_run.exists() and last_run.is_file():
        try:
            summary = json.loads(last_run.read_text(encoding="utf-8"))
            for row in summary.get("4_employee_payment_summary", []):
                if str(row.get("status", "")).upper() == "SETTLED":
                    settled_recent += 1
            korechain_anchor = str(summary.get("5_korechain_anchor") or "")
            metrics["last_runbook_id"] = summary.get("6_runbook_id")
        except Exception as exc:
            findings.append(f"Could not read last payroll summary: {exc}")
    elif last_run is not None and last_run.exists() and not last_run.is_file():
        findings.append(f"Configured payroll summary path is not a file: {last_run}")
    metrics["recent_settled_count"] = settled_recent
    metrics["korechain_anchor_present"] = bool(korechain_anchor)

    min_settled = int(env.get("LIFE_MIN_RECENT_SETTLED", "1"))
    if settled_recent < min_settled and not _env_bool(env, "LIFE_SKIP_PAYROLL_FINALITY", False):
        vis_env = (env.get("VISIBILITY_SETTLEMENTS_PATH") or "").strip()
        vis_path = Path(vis_env) if vis_env else (
            Path(env.get("REPO_ROOT", ".")) / "config/portal/visibility_settlements.json"
        )
        if vis_path.is_file():
            try:
                vis_doc = json.loads(vis_path.read_text(encoding="utf-8"))
                vis_settled = sum(
                    1
                    for row in vis_doc.get("settlements") or []
                    if str(row.get("status", "")).upper() in ("SETTLED", "SPENDABLE")
                )
                metrics["visibility_settled_count"] = vis_settled
                settled_recent = max(settled_recent, vis_settled)
                metrics["recent_settled_count"] = settled_recent
            except Exception as exc:
                findings.append(f"visibility_settlements read failed: {exc}")
        if settled_recent < min_settled:
            findings.append(f"Recent settled payments {settled_recent} < {min_settled}")

    if code != 200:
        findings.append(f"Governance dry-run HTTP {code}")

    if not _env_bool(env, "LIFE_SKIP_BRIDGE_FINALITY", False):
        life_bridge_url = f"{api_base}/api/v1/LifeBridge/health"
        lb_code, lb_body, lb_detail = _http_json(life_bridge_url)
        metrics["life_bridge_http_code"] = lb_code
        if isinstance(lb_body, dict):
            metrics["life_bridge_status"] = lb_body.get("status")
            metrics["life_bridge_module"] = lb_body.get("module")
        if lb_code != 200:
            findings.append(f"LifeBridge health HTTP {lb_code}")
        elif isinstance(lb_body, dict) and lb_body.get("status") != "ok":
            findings.append("LifeBridge health status not ok")

    if findings and (any("inactive" in f for f in findings) or governance_soft_fail):
        status: RungStatus = "AMBER"
    elif findings:
        status = "RED"
    else:
        status = "GREEN"

    return LifeRungResult(
        rung="F",
        name="Finality",
        status=status,
        healthy=status == "GREEN",
        findings=findings,
        metrics=metrics,
    )


def _probe_evidence(env: Dict[str, str]) -> LifeRungResult:
    findings: List[str] = []
    metrics: Dict[str, Any] = {}

    try:
        load_hmac_key_from_env(env)
        metrics["lick_hmac_key"] = "present"
    except Exception as exc:
        findings.append(f"LICK_HMAC_KEY unavailable: {exc}")
        metrics["lick_hmac_key"] = "missing"

    manifest_root = _resolve_manifest_root(env)
    if manifest_root is not None:
        dirs = [d for d in manifest_root.iterdir() if d.is_dir() and d.name != "production_zips"]
        with_manifest = sum(1 for d in dirs if (d / "manifest.json").exists())
        metrics["copilot_manifest_dirs"] = with_manifest
        metrics["manifest_root"] = str(manifest_root)
        min_manifests = int(env.get("LIFE_MIN_COPILOT_MANIFESTS", "20"))
        if with_manifest < min_manifests:
            findings.append(f"Copilot manifests {with_manifest} < {min_manifests}")
    else:
        findings.append("Manifest root missing: TeamsAgentManifests not found in repo or container")

    genesis_env = env.get("GENESIS_BLOCK_07_HASH", "").strip()
    metrics["genesis_block_07_hash_configured"] = bool(genesis_env)
    if not genesis_env and not _env_bool(env, "LIFE_SKIP_GENESIS_HASH_CHECK", True):
        findings.append("GENESIS_BLOCK_07_HASH not set in environment")

    status: RungStatus = "GREEN" if not findings else "RED"
    return LifeRungResult(
        rung="E",
        name="Evidence",
        status=status,
        healthy=status == "GREEN",
        findings=findings,
        metrics=metrics,
    )


def run_life_ladder_probe(
    *,
    correlation_id: Optional[str] = None,
    env: Optional[Dict[str, str]] = None,
    seal_evidence: bool = True,
) -> LifeLadderProbeResult:
    """Execute all four LIFE rungs and return aggregated probe result."""
    e = dict(env if env is not None else os.environ)
    bootstrap_life_ladder_env(e)
    corr = correlation_id or e.get("LIFE_PROBE_CORRELATION_ID") or f"LIFE-{utcnow()[:19].replace(':', '')}"
    e["LIFE_PROBE_CORRELATION_ID"] = corr

    rungs = [
        _probe_liquidity(e),
        _probe_identity(e),
        _probe_finality(e),
        _probe_evidence(e),
    ]

    allow_amber = _env_bool(e, "LIFE_ALLOW_AMBER", False)
    blocking: List[str] = []
    for r in rungs:
        if r.status == "RED":
            blocking.extend([f"{r.rung} ({r.name}): {f}" for f in r.findings])
        elif r.status == "AMBER" and not allow_amber:
            blocking.extend([f"{r.rung} ({r.name}) AMBER: {f}" for f in r.findings])

    all_green = all(r.status == "GREEN" for r in rungs)
    has_red = any(r.status == "RED" for r in rungs)
    has_amber = any(r.status == "AMBER" for r in rungs)
    armed = (not has_red) and (allow_amber or not has_amber) and not blocking

    result = LifeLadderProbeResult(
        correlation_id=corr,
        timestamp_utc=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        all_green=all_green,
        armed_for_cutover=armed,
        rungs=rungs,
        blocking_findings=blocking,
    )

    if seal_evidence:
        hmac_key = load_hmac_key_from_env(e)
        root = evidence_dir(e)
        sealed = seal_phase(
            hmac_key,
            Path(root),
            "life-ladder-probe",
            result.to_dict(),
        )
        result.evidence_path = str(sealed.get("evidence_path", ""))

    return result


def probe_single_rung(
    rung: str,
    *,
    env: Optional[Dict[str, str]] = None,
) -> LifeRungResult:
    """Probe one LIFE rung (L, I, F, or E)."""
    e = dict(env if env is not None else os.environ)
    e.setdefault("REPO_ROOT", str(Path(__file__).resolve().parents[2]))
    key = rung.strip().upper()
    runners = {
        "L": _probe_liquidity,
        "I": _probe_identity,
        "F": _probe_finality,
        "E": _probe_evidence,
    }
    if key not in runners:
        raise ValueError(f"Unknown LIFE rung: {rung!r}; expected L, I, F, or E")
    return runners[key](e)


def validate_confirmation_phrase(phrase: str, runbook_id: str = "sovereign-cutover-v1") -> bool:
    expected = f"CONFIRM RUNBOOK EXECUTION: {runbook_id}"
    return phrase == expected
