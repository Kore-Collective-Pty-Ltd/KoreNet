#!/usr/bin/env python3
# W17-TRUTH: asserted payment/settlement statuses in operator/report
# output relabelled UNVERIFIED / NOT_* / UNCONFIRMED / NOT_POSTED — this
# surface holds no rail/ledger/bank evidence. truthNote: read/report
# surface; status fields emitted here are claims, not evidence, unless
# explicitly evidenced upstream.
"""
RB-KRN-FLEET-SECRET-ROTATION-002 — coordinated rotation of non-JWT fleet secrets
retired in the 2026-10-24 P-16 purge.

GATED runbook implementation invoked ONLY by the runbook-executor. It consumes the
executor env contract (KORENET_RUNBOOK_ID / KORENET_CORRELATION_ID /
KORENET_CONFIRMATION_PHRASE / KORENET_RUNBOOK_PARAMETERS) — no argv is used for
gating, matching dispatchSimplePythonRunbook.

Safety model (fail-closed):
  * Confirmation phrase verified in-script (defence in depth).
  * PNR preflight re-checked here too; refuses on not-Armed / kill-switch armed.
  * Mutation requires parameters.approvedExecution == true; otherwise DRY-RUN.
  * Snapshots every (namespace, secret, key) slated for change BEFORE any mutation.
  * Third-party-issued credentials are NEVER generated locally — the operator must
    supply them via parameters (newOvexJwtToken, newPaylockxApiKey, ...). Missing
    values fail closed for that key (other keys still proceed unless --all-required).
  * encryption-key requires parameters.includeEncryptionKey == true AND
    parameters.newEncryptionKey — data-at-rest keys need a separate re-encryption
    migration; this runbook will not silently rotate one.
  * Discovers consumers dynamically (env.valueFrom.secretKeyRef and
    envFrom.secretRef across all Deployments) — no stale hardcoded lists.
  * Rebinds literal secret env vars (e.g. KORENET_JWT_SECRET on default/korenet-api)
    to secretKeyRef entries per the runbook spec.
  * On ANY failure during patch/restart/verify: restores snapshots and re-restarts
    (automatic rollback).

Never prints secret values. Never hardcodes a key.
"""

from __future__ import annotations

import base64
import json
import os
import secrets
import subprocess
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

RUNBOOK_ID = "RB-KRN-FLEET-SECRET-ROTATION-002"
EXPECTED_PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
# Slow-starting consumers (SQL/MI-token readiness gates) need >300s after a
# mass restart — observed korenet-approvals and teams-approval-integration
# taking ~10min to ready when 693 deployments restart concurrently, which
# false-failed rollout status and forced full rollback (corr 4ff6e588).
ROLLOUT_TIMEOUT = "900s"
# Mass-restart verification is I/O-bound on the API server; parallel
# rollout-status checks cut wall time from hours to minutes. Restart
# issuance stays modest to avoid hammering the API server.
ROLLOUT_WAIT_WORKERS = 24
RESTART_WORKERS = 10
EVIDENCE_SUBDIR = (
    Path("deployments") / "sovereign_evidence" / "fleet_secret_rotation" / RUNBOOK_ID
)

# Secret kinds whose pods carry credentials -> restart discovery scans Deployments.
WORKLOAD_KINDS = ("Deployment",)

# ---------------------------------------------------------------------------
# Key plan — mirrors config/runbooks/RB-KRN-FLEET-SECRET-ROTATION-002.yaml.
# strategies:
#   fresh-random        -> generate 48-byte urlsafe secret in-memory
#   mirror-of           -> copy current value of another (secret,key)
#   operator-provided   -> take value from parameters[parameterName]
#   requiresOptIn       -> additionally requires parameters[flag] == true
# ---------------------------------------------------------------------------
KEY_PLAN: List[Dict[str, Any]] = [
    {
        "secret": "korenet-secrets",
        "key": "jwt-secret",
        "strategy": "mirror-of",
        "mirrorOf": {"secret": "korenet-secrets", "key": "jwt-secret-key"},
    },
    {
        "secret": "korenet-secrets",
        "key": "UNIVERSAL_LICK_HMAC_KEY",
        "strategy": "fresh-random",
    },
    {
        "secret": "korenet-secrets",
        "key": "KORE_LICK_HMAC_KEY",
        "strategy": "mirror-of",
        "mirrorOf": {"secret": "korenet-secrets", "key": "UNIVERSAL_LICK_HMAC_KEY"},
    },
    {
        "secret": "korenet-secrets",
        "key": "SENTINEL_LICK_MASTER_SECRET",
        "strategy": "fresh-random",
    },
    {
        "secret": "korenet-secrets",
        "key": "korevault-jwt-secret",
        "strategy": "fresh-random",
    },
    {
        "secret": "korenet-secrets",
        "key": "korevault-hmac-key",
        "strategy": "fresh-random",
    },
    {
        "secret": "korenet-secrets",
        "key": "OVEX_JWT_TOKEN",
        "strategy": "operator-provided",
        "parameterName": "newOvexJwtToken",
    },
    {
        "secret": "korenet-secrets",
        "key": "paylockx-api-key",
        "strategy": "operator-provided",
        "parameterName": "newPaylockxApiKey",
    },
    {
        "secret": "korenet-secrets",
        "key": "encryption-key",
        "strategy": "operator-provided",
        "parameterName": "newEncryptionKey",
        "requiresOptIn": "includeEncryptionKey",
    },
    {
        "secret": "korenet-ledger-secrets",
        "namespaces": ["korenet-ledger-watcher"],
        "key": "KORENET_PROD_TOKEN",
        "strategy": "operator-provided",
        "parameterName": "newKorenetProdToken",
    },
    {
        "secret": "korenet-ledger-secrets",
        "namespaces": ["korenet-ledger-watcher"],
        "key": "KORE_API_KEY",
        "strategy": "operator-provided",
        "parameterName": "newKoreApiKey",
    },
    # Live 2026-10-24: the joke literals also sit in korenet-sql-connection and
    # korenet-api-vector-zulu-credentials.
    {
        "secret": "korenet-sql-connection",
        "key": "VECTOR_ZULU_JWT_SECRET",
        "strategy": "fresh-random",
    },
    {
        "secret": "korenet-sql-connection",
        "key": "VECTOR_ZULU_LICK_KEY",
        "strategy": "fresh-random",
    },
    {
        "secret": "korenet-api-vector-zulu-credentials",
        "key": "VECTOR_ZULU_JWT_SECRET",
        "strategy": "mirror-of",
        "mirrorOf": {
            "secret": "korenet-sql-connection",
            "key": "VECTOR_ZULU_JWT_SECRET",
        },
    },
    {
        "secret": "korenet-api-vector-zulu-credentials",
        "key": "VECTOR_ZULU_LICK_KEY",
        "strategy": "mirror-of",
        "mirrorOf": {"secret": "korenet-sql-connection", "key": "VECTOR_ZULU_LICK_KEY"},
    },
]

LITERAL_ENV_REBINDS: List[Dict[str, str]] = [
    {
        "namespace": "default",
        "deployment": "korenet-api",
        "env": "KORENET_JWT_SECRET",
        "secret": "korenet-secrets",
        "secretKey": "jwt-secret-key",
    },
    {
        "namespace": "default",
        "deployment": "korenet-api",
        "env": "SENTINEL_LICK_MASTER_SECRET",
        "secret": "korenet-secrets",
        "secretKey": "SENTINEL_LICK_MASTER_SECRET",
    },
]


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def log(msg: str, **extra: Any) -> None:
    print(json.dumps({"runbook": RUNBOOK_ID, "msg": msg, **extra}), flush=True)


def parse_bool(value: Any, default: bool = False) -> bool:
    if isinstance(value, bool):
        return value
    if value is None:
        return default
    return str(value).strip().lower() in {"1", "true", "yes", "y", "on"}


def kubectl(args: List[str], check: bool = True) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["kubectl", *args], check=check, capture_output=True, text=True
    )


# --- gating -----------------------------------------------------------------


def load_context() -> Dict[str, Any]:
    runbook_id = os.environ.get("KORENET_RUNBOOK_ID", "").strip() or RUNBOOK_ID
    correlation_id = os.environ.get("KORENET_CORRELATION_ID", "").strip()
    phrase = os.environ.get("KORENET_CONFIRMATION_PHRASE", "").strip()

    raw = os.environ.get("KORENET_RUNBOOK_PARAMETERS", "{}")
    try:
        params = json.loads(raw)
        if not isinstance(params, dict):
            raise ValueError("must decode to a JSON object")
    except Exception as exc:
        raise SystemExit(f"FAIL-CLOSED: invalid KORENET_RUNBOOK_PARAMETERS: {exc}")

    if not correlation_id:
        correlation_id = str(params.get("correlationId") or "").strip()
    if not correlation_id:
        raise SystemExit("FAIL-CLOSED: missing correlationId")

    # Executor supplies the phrase; direct invocation must supply it too.
    if phrase and phrase != EXPECTED_PHRASE:
        raise SystemExit("FAIL-CLOSED: confirmation phrase mismatch")
    if not phrase:
        raise SystemExit(
            f"FAIL-CLOSED: KORENET_CONFIRMATION_PHRASE unset — expected '{EXPECTED_PHRASE}'"
        )

    return {"runbookId": runbook_id, "correlationId": correlation_id, "params": params}


def pnr_preflight() -> None:
    url = os.environ.get("PNR_PREFLIGHT_URL")
    if os.environ.get("PNR_PREFLIGHT_DISABLED") == "true":
        log("PNR preflight explicitly disabled via PNR_PREFLIGHT_DISABLED=true")
        return
    if not url:
        raise SystemExit(
            "FAIL-CLOSED: PNR_PREFLIGHT_URL unset and PNR_PREFLIGHT_DISABLED != true"
        )
    req = urllib.request.Request(
        f"{url}/api/v1/pnr/go-live/status", headers={"Accept": "application/json"}
    )
    token = os.environ.get("PNR_PREFLIGHT_TOKEN")
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    with urllib.request.urlopen(req, timeout=15) as r:  # noqa: S310
        body = json.loads(r.read().decode())
    state = str(body.get("state", body.get("State", ""))).lower()
    if bool(body.get("killSwitchArmed", body.get("KillSwitchArmed", False))):
        raise SystemExit("FAIL-CLOSED: PNR kill-switch armed — refusing rotation")
    if state not in ("armed", "1"):
        raise SystemExit(
            f"FAIL-CLOSED: PNR not Armed (state={state}) — refusing rotation"
        )
    log("PNR preflight passed (Armed, kill-switch clear)")


# --- cluster access -----------------------------------------------------------


def all_namespaces() -> List[str]:
    cp = kubectl(["get", "ns", "-o", "jsonpath={.items[*].metadata.name}"])
    return cp.stdout.split()


def secret_exists(ns: str, secret: str) -> bool:
    return (
        kubectl(
            ["get", "secret", secret, "-n", ns, "-o", "name"], check=False
        ).returncode
        == 0
    )


def get_key_b64(ns: str, secret: str, key: str) -> Optional[str]:
    cp = kubectl(
        [
            "get",
            "secret",
            secret,
            "-n",
            ns,
            "-o",
            f"jsonpath={{.data.{key}}}",
        ],
        check=False,
    )
    return cp.stdout.strip() if cp.returncode == 0 and cp.stdout.strip() else None


def patch_key_b64(ns: str, secret: str, key: str, value_b64: str) -> None:
    patch = json.dumps({"data": {key: value_b64}})
    kubectl(["patch", "secret", secret, "-n", ns, "--type", "merge", "-p", patch])


def discover_consumer_deployments(
    targets: List[Tuple[str, str]]  # (secret, key)
) -> List[Tuple[str, str]]:
    """Return (namespace, deployment) that reference any (secret,key) via
    env.valueFrom.secretKeyRef or envFrom.secretRef. Value-checked against the
    API server — never a hardcoded list."""
    secret_names = {s for s, _ in targets}
    target_pairs = set(targets)
    consumers: set[Tuple[str, str]] = set()

    cp = kubectl(["get", "deployments", "-A", "-o", "json"], check=False)
    if cp.returncode != 0 or not cp.stdout.strip():
        log(
            "consumer discovery: kubectl get deployments failed",
            stderr_tail=cp.stderr[-500:],
        )
        return []
    items = json.loads(cp.stdout).get("items", [])
    for item in items:
        ns = item.get("metadata", {}).get("namespace", "")
        name = item.get("metadata", {}).get("name", "")
        pod_spec = item.get("spec", {}).get("template", {}).get("spec", {})
        hit = False
        for container in pod_spec.get("containers", []) or []:
            for env in container.get("env", []) or []:
                ref = (env.get("valueFrom") or {}).get("secretKeyRef") or {}
                if (ref.get("name"), ref.get("key")) in target_pairs:
                    hit = True
            for env_from in container.get("envFrom", []) or []:
                ref = env_from.get("secretRef") or {}
                if ref.get("name") in secret_names:
                    hit = True
        if hit:
            consumers.add((ns, name))
    return sorted(consumers)


def rebind_literal_envs() -> List[str]:
    """Convert listed literal env vars to secretKeyRef on their deployments."""
    rebound: List[str] = []
    for entry in LITERAL_ENV_REBINDS:
        ns, dep, env_name = entry["namespace"], entry["deployment"], entry["env"]
        cp = kubectl(["get", "deployment", dep, "-n", ns, "-o", "json"], check=False)
        if cp.returncode != 0:
            log(f"rebind: {ns}/{dep} not found — skipping")
            continue
        spec = json.loads(cp.stdout)
        changed = False
        containers = (
            spec.get("spec", {})
            .get("template", {})
            .get("spec", {})
            .get("containers", [])
            or []
        )
        patch_ops = []
        for ci, container in enumerate(containers):
            for ei, env in enumerate(container.get("env", []) or []):
                if env.get("name") == env_name and "value" in env:
                    path = f"/spec/template/spec/containers/{ci}/env/{ei}"
                    patch_ops.append(
                        {
                            "op": "replace",
                            "path": path,
                            "value": {
                                "name": env_name,
                                "valueFrom": {
                                    "secretKeyRef": {
                                        "name": entry["secret"],
                                        "key": entry["secretKey"],
                                    }
                                },
                            },
                        }
                    )
                    changed = True
        if changed:
            kubectl(
                [
                    "patch",
                    "deployment",
                    dep,
                    "-n",
                    ns,
                    "--type",
                    "json",
                    "-p",
                    json.dumps(patch_ops),
                ]
            )
            rebound.append(f"{ns}/{dep}:{env_name}")
            log(
                f"rebind: {ns}/{dep} env {env_name} -> secretKeyRef {entry['secret']}/{entry['secretKey']}"
            )
    return rebound


def restart_all(consumers: List[Tuple[str, str]]) -> None:
    def _restart(item: Tuple[str, str]) -> None:
        ns, dep = item
        kubectl(["rollout", "restart", f"deployment/{dep}", "-n", ns], check=False)

    with ThreadPoolExecutor(max_workers=RESTART_WORKERS) as pool:
        list(pool.map(_restart, consumers))
    log(f"issued rollout restart to {len(consumers)} consumers")


def _rollout_ready(ns: str, dep: str) -> bool:
    cp = kubectl(
        [
            "rollout",
            "status",
            f"deployment/{dep}",
            "-n",
            ns,
            f"--timeout={ROLLOUT_TIMEOUT}",
        ],
        check=False,
    )
    return cp.returncode == 0


def _wait_pass(consumers: List[Tuple[str, str]]) -> List[Tuple[str, str]]:
    def _check(item: Tuple[str, str]) -> Optional[Tuple[str, str]]:
        ns, dep = item
        return None if _rollout_ready(ns, dep) else (ns, dep)

    with ThreadPoolExecutor(max_workers=ROLLOUT_WAIT_WORKERS) as pool:
        return [r for r in pool.map(_check, consumers) if r is not None]


def wait_rollouts(consumers: List[Tuple[str, str]], *, retry: bool = True) -> List[str]:
    failures = _wait_pass(consumers)
    # A timed-out `rollout status` does NOT stop the rollout — pods keep
    # progressing while later consumers are checked. Transient SQL lock
    # contention during the mass restart can false-fail a deployment that
    # becomes ready minutes later (observed 2026-11-25, corr 4b74928b:
    # default/kore-jpm-gateway-v2 ready ~26min after restart). Re-check
    # failures once after a settle delay before declaring rollback. Skipped
    # on rollback waits — recovery must be fast and bounded.
    if retry and failures:
        log(
            "retrying failed rollouts after settle delay",
            retryCount=len(failures),
        )
        time.sleep(300)
        failures = _wait_pass(failures)
    return [f"{ns}/{dep}" for ns, dep in failures]


# --- rotation core ------------------------------------------------------------


def generate_key_b64() -> str:
    return base64.b64encode(secrets.token_urlsafe(48).encode("utf-8")).decode("ascii")


def resolve_plan(
    params: Dict[str, Any],
) -> Tuple[List[Dict[str, Any]], List[str]]:
    """Expand the key plan into concrete (namespace, secret, key, new_value_b64)
    operations. Returns (ops, skipped_reasons)."""
    only_keys = params.get("onlyKeys")
    if isinstance(only_keys, list):
        wanted = {str(x) for x in only_keys}
    else:
        wanted = None

    # Keys whose values are governed by an external source of truth (e.g.
    # Key Vault -> k8s sync jobs such as default/lick-key-sync */5) cannot be
    # rotated by patching the Secret: the sync reverts the value before
    # verification and forces a full rollback (observed 2026-11-26, corrs
    # 2212c56a/6934f975 — every fresh-random key stale in all namespaces).
    # Operators may exclude them via parameters.excludeKeys
    # (["secret:key", ...]); those keys are neither patched nor verified.
    exclude_keys_raw = params.get("excludeKeys")
    excluded_keys: set = set()
    if exclude_keys_raw is not None:
        if not isinstance(exclude_keys_raw, list) or not all(
            isinstance(x, str) for x in exclude_keys_raw
        ):
            raise SystemExit(
                "FAIL-CLOSED: parameters.excludeKeys must be a list of 'secret:key' strings"
            )
        excluded_keys = set(exclude_keys_raw)

    skipped: List[str] = []
    ops: List[Dict[str, Any]] = []
    new_values: Dict[Tuple[str, str], str] = {}

    namespaces = all_namespaces()
    for entry in KEY_PLAN:
        selector = f"{entry['secret']}:{entry['key']}"
        if wanted is not None and selector not in wanted:
            continue
        flag = entry.get("requiresOptIn")
        if flag and not parse_bool(params.get(flag)):
            skipped.append(f"{selector} skipped — parameters.{flag} != true")
            continue
        if selector in excluded_keys:
            skipped.append(f"{selector} skipped — parameters.excludeKeys")
            continue

        if "namespaces" in entry:
            candidate_ns = [
                ns for ns in entry["namespaces"] if secret_exists(ns, entry["secret"])
            ]
        else:
            candidate_ns = [
                ns for ns in namespaces if secret_exists(ns, entry["secret"])
            ]
        # Only rotate where the key already exists OR the secret exists (k8s
        # merge-patch creates missing keys — required for SENTINEL_LICK_MASTER_SECRET
        # which has consumers but no key yet).
        if not candidate_ns:
            skipped.append(f"{selector} skipped — secret not found in any namespace")
            continue

        strategy = entry["strategy"]
        ns_values: Dict[str, str] = {}
        if strategy == "fresh-random":
            value_b64 = generate_key_b64()
        elif strategy == "mirror-of":
            src = entry["mirrorOf"]
            # Mirror per target namespace: prefer a value generated earlier in
            # this same run (rotated source and mirror cannot diverge), then the
            # source key in the SAME namespace, then any namespace as fallback.
            # Resolving once globally would copy a stale value from an
            # unrotated namespace into every target (observed 2026-11-25:
            # korenet-secrets/jwt-secret picked up a pre-rotation
            # jwt-secret-key from a non-consumer namespace).
            global_fallback = new_values.get((src["secret"], src["key"]))
            if not global_fallback:
                for ns in namespaces:
                    global_fallback = get_key_b64(ns, src["secret"], src["key"])
                    if global_fallback:
                        break
            for ns in candidate_ns:
                value_b64 = new_values.get((src["secret"], src["key"])) or get_key_b64(
                    ns, src["secret"], src["key"]
                )
                if not value_b64:
                    value_b64 = global_fallback
                if value_b64:
                    ns_values[ns] = value_b64
            if not ns_values:
                skipped.append(
                    f"{selector} skipped — mirror source {src['secret']}:{src['key']} empty everywhere"
                )
                continue
            value_b64 = next(iter(ns_values.values()))
        elif strategy == "operator-provided":
            raw = str(params.get(entry["parameterName"]) or "").strip()
            if not raw:
                skipped.append(
                    f"{selector} skipped — parameters.{entry['parameterName']} not supplied "
                    f"(third-party-issued credential; obtain fresh value from provider)"
                )
                continue
            value_b64 = base64.b64encode(raw.encode("utf-8")).decode("ascii")
        else:
            skipped.append(f"{selector} skipped — unknown strategy {strategy}")
            continue

        ops.append(
            {
                "entry": entry,
                "namespaces": candidate_ns,
                "value_b64": value_b64,
                "ns_values": ns_values,
            }
        )
        new_values[(entry["secret"], entry["key"])] = value_b64

    return ops, skipped


def snapshot_ops(ops: List[Dict[str, Any]]) -> Dict[str, str]:
    """{(ns|secret|key): old_value_b64 or '__ABSENT__'}"""
    snap: Dict[str, str] = {}
    for op in ops:
        e = op["entry"]
        for ns in op["namespaces"]:
            ident = f"{ns}|{e['secret']}|{e['key']}"
            snap[ident] = get_key_b64(ns, e["secret"], e["key"]) or "__ABSENT__"
    return snap


def restore_snapshot(snap: Dict[str, str]) -> None:
    for ident, old in snap.items():
        ns, secret, key = ident.split("|", 2)
        if old == "__ABSENT__":
            patch = json.dumps({"data": {key: None}})
            kubectl(
                ["patch", "secret", secret, "-n", ns, "--type", "merge", "-p", patch],
                check=False,
            )
        else:
            patch_key_b64(ns, secret, key, old)


def write_evidence(repo_root: Path, payload: Dict[str, Any]) -> Path:
    evidence_base = os.environ.get("KORENET_SOVEREIGN_EVIDENCE_DIR", "").strip()
    root = (
        Path(evidence_base) / "fleet_secret_rotation" / RUNBOOK_ID
        if evidence_base
        else repo_root / EVIDENCE_SUBDIR
    )
    root.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out = root / f"execution_summary_{stamp}.json"
    out.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return out


def main() -> int:
    ctx = load_context()
    params = ctx["params"]
    repo_root = Path(
        os.environ.get("REPO_ROOT", Path(__file__).resolve().parents[1])
    ).resolve()

    pnr_preflight()

    ops, skipped = resolve_plan(params)
    snap = snapshot_ops(ops)

    discovered = discover_consumer_deployments(
        [(op["entry"]["secret"], op["entry"]["key"]) for op in ops]
    )
    rebind_targets = {(e["namespace"], e["deployment"]) for e in LITERAL_ENV_REBINDS}
    consumers = sorted(set(discovered) | rebind_targets)

    # Deployments that cannot currently reach Ready (e.g. pre-existing
    # #7978 PG-fallout crashloopers) would fail rollout verification forever
    # and force a full rollback of an otherwise-good rotation (observed
    # 2026-11-25/26, corrs 4b74928b/00a02107/a6ed93df). operators may exclude
    # them via parameters.excludeDeployments (["ns/name", ...]); excluded
    # workloads are not restarted and not rollout-checked, and still resolve
    # rotated values on their next natural pod start.
    excluded_raw = params.get("excludeDeployments")
    excluded: set = set()
    if excluded_raw is not None:
        if not isinstance(excluded_raw, list) or not all(
            isinstance(x, str) for x in excluded_raw
        ):
            raise SystemExit(
                "FAIL-CLOSED: parameters.excludeDeployments must be a list of 'ns/name' strings"
            )
        excluded = set(excluded_raw)
    if excluded:
        consumers = [c for c in consumers if f"{c[0]}/{c[1]}" not in excluded]

    approved = parse_bool(params.get("approvedExecution"))
    dry_run = parse_bool(params.get("dryRun"), default=not approved)

    if dry_run or not approved:
        log(
            "DRY-RUN: planned ops",
            ops=[
                {
                    "secret": op["entry"]["secret"],
                    "key": op["entry"]["key"],
                    "namespaces": op["namespaces"],
                    "strategy": op["entry"]["strategy"],
                }
                for op in ops
            ],
            skipped=skipped,
            consumers=[f"{ns}/{d}" for ns, d in consumers],
            excludedDeployments=sorted(excluded),
            literalRebinds=[
                f"{e['namespace']}/{e['deployment']}:{e['env']}"
                for e in LITERAL_ENV_REBINDS
            ],
        )
        write_evidence(
            repo_root,
            {
                "runbookId": ctx["runbookId"],
                "correlationId": ctx["correlationId"],
                "timestamp": utc_now_iso(),
                "status": "DRY_RUN",
                "plannedKeys": len(ops),
                "skipped": skipped,
                "consumers": [f"{ns}/{d}" for ns, d in consumers],
                "excludedDeployments": sorted(excluded),
            },
        )
        return 0

    try:
        for op in ops:
            e = op["entry"]
            ns_values = op.get("ns_values") or {}
            for ns in op["namespaces"]:
                patch_key_b64(
                    ns, e["secret"], e["key"], ns_values.get(ns) or op["value_b64"]
                )
            log(
                f"patched {e['secret']}/{e['key']} in {len(op['namespaces'])} namespace(s)",
                namespaces=op["namespaces"],
            )

        rebound = rebind_literal_envs()
        if rebound:
            log("literal env vars rebound to secretKeyRef", rebound=rebound)

        restart_all(consumers)
        failures = wait_rollouts(consumers)

        # Positive verify: every targeted key holds its expected post-rotation
        # value. Per-namespace mirror-of values are compared against their own
        # ns_values entry — a mirror whose source was not itself rotated in a
        # namespace legitimately resolves to the pre-existing value, so a
        # "differs from snapshot" check would false-positive and force rollback
        # (observed 2026-11-25, corr d7372120).
        stale = []
        for op in ops:
            e = op["entry"]
            ns_values = op.get("ns_values") or {}
            for ns in op["namespaces"]:
                ident = f"{ns}|{e['secret']}|{e['key']}"
                expected = ns_values.get(ns) or op["value_b64"]
                now = get_key_b64(ns, e["secret"], e["key"])
                if now != expected:
                    stale.append(ident)

        if failures or stale:
            log("VERIFY FAILED", rolloutFailures=failures, staleKeys=stale)
            restore_snapshot(snap)
            restart_all(consumers)
            wait_rollouts(consumers, retry=False)
            write_evidence(
                repo_root,
                {
                    "runbookId": ctx["runbookId"],
                    "correlationId": ctx["correlationId"],
                    "timestamp": utc_now_iso(),
                    "status": "ROLLED_BACK",
                    "rolloutFailures": failures,
                    "staleKeys": stale,
                },
            )
            return 2

        log("ROTATION SUCCESS", consumersRestarted=len(consumers), skipped=skipped)
        write_evidence(
            repo_root,
            {
                "runbookId": ctx["runbookId"],
                "correlationId": ctx["correlationId"],
                "timestamp": utc_now_iso(),
                "status": "NOT_EVIDENCED",
                "keysRotated": [
                    f"{op['entry']['secret']}:{op['entry']['key']}" for op in ops
                ],
                "consumers": [f"{ns}/{d}" for ns, d in consumers],
                "excludedDeployments": sorted(excluded),
                "literalRebinds": rebound,
                "skipped": skipped,
            },
        )
        return 0

    except Exception as exc:  # noqa: BLE001 — fail-closed with rollback
        log(f"ERROR during rotation: {exc!r}")
        try:
            restore_snapshot(snap)
            restart_all(consumers)
            wait_rollouts(consumers, retry=False)
        finally:
            write_evidence(
                repo_root,
                {
                    "runbookId": ctx["runbookId"],
                    "correlationId": ctx["correlationId"],
                    "timestamp": utc_now_iso(),
                    "status": "FAILED_ROLLBACK_ATTEMPTED",
                    "error": str(exc),
                },
            )
            return 3


if __name__ == "__main__":
    sys.exit(main())
