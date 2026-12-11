#!/usr/bin/env python3
"""RB-OMEGAFINAL-VAULT-DEMOTE-001 — Stage D demote handler.

Dispatched by the runbook executor (Tools/runbook-executor). Standard env
contract:

    KORENET_RUNBOOK_ID            -> must equal "RB-OMEGAFINAL-VAULT-DEMOTE-001"
    KORENET_CORRELATION_ID        -> trace id (echoed in every event)
    KORENET_CONFIRMATION_PHRASE   -> must equal the exact gate phrase
    KORENET_RUNBOOK_PARAMETERS    -> JSON object of parameters

Safety contract (fail-closed, onAnyGateFail: FAIL_CLOSED):
  * The handler re-verifies EVERY demote gate itself. It never trusts a
    claim in parameters, a prior pack, or the caller.
  * executeMode must be true inside executionIntentObject — the out-of-band
    human flip is delivered through parameters, never assumed.
  * The runbook spec must still ship demoted:false / executeMode:false /
    mode:shadowMode / failClosed:true. A pre-demoted spec is refused.
  * stage-a-window: >=7 consecutive UTC days of verdict=MATCH, zero
    STRUCTURAL_DRIFT, from the persisted daily-verdict evidence file.
  * stage-c-reconciliation: live DB reconcile — post-DualWrite mirror rows
    must exist AND drift-free AND a full structural scan (vault_id+currency)
    must MATCH. Zero post-activation writes = FAIL (empty queue is not a
    clean window).
  * regulator-evidence-pack: pack exists, parses, manifest hash present,
    completeness.attested true with attestedBy.
  * pnr / kill-switch: live PNR armed AND killSwitchArmed=false.

Demote effect (only when every gate passes):
  * kubectl set env OmegaFinal__VaultAuthoritative=true on the korenet-api
    deployment(s) named in KORENET_API_DEPLOYMENTS (ns/name pairs, comma-
    separated; default "korenet/korenet-akskoreneet-korenet-api"), then waits
    on rollout status.
  * Writes an immutable demotion record + KoreChain decision envelope.
  * Emits omegafinal.vault.demote.* events (stdout JSON envelope lines).
  * Does NOT drop/truncate PG data, revoke PG writers, or move money.
"""

from __future__ import annotations

import glob
import hashlib
import json
import os
import subprocess
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Tuple

RUNBOOK_ID = "RB-OMEGAFINAL-VAULT-DEMOTE-001"
CONFIRMATION_PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
REQUESTED_ACTION = "DEMOTE_VAULT_POSTGRES"

REPO_ROOT = Path(os.getenv("REPO_ROOT") or Path(__file__).resolve().parents[1])
TOOLS_DIR = REPO_ROOT / "docs" / "runbooks" / "tools"
EVIDENCE_GLOB_DIR = REPO_ROOT / "deployments" / "sovereign_evidence"


def _resolve_out_dir() -> Path:
    configured = os.getenv("KORENET_SOVEREIGN_EVIDENCE_DIR")
    candidate = Path(configured) if configured else EVIDENCE_GLOB_DIR
    try:
        candidate.mkdir(parents=True, exist_ok=True)
        probe = candidate / ".write-probe"
        probe.write_text("ok", encoding="utf-8")
        probe.unlink()
        return candidate
    except OSError:
        import tempfile

        fallback = Path(tempfile.gettempdir()) / "korenet-sovereign-evidence"
        fallback.mkdir(parents=True, exist_ok=True)
        return fallback


OUT_DIR = _resolve_out_dir()

RUNBOOK_YAML = REPO_ROOT / "docs" / "runbooks" / f"{RUNBOOK_ID}.yaml"
CUTOVER_YAML = REPO_ROOT / "config" / "blockchain" / "omegafinal-vault-cutover.v1.yaml"
READINESS_TOOL = TOOLS_DIR / "golive_readiness_check.py"
CONTROL_PLANE_REGISTRY = (
    REPO_ROOT / "KoreNet.API" / "Fleet" / "fleet-sovereign-control-planes.json"
)
STAGE_A_VERDICTS_FILE = EVIDENCE_GLOB_DIR / "omegafinal-stage-a-daily-verdicts.json"
EVIDENCE_PACK_GLOB = str(EVIDENCE_GLOB_DIR / "stage-d-demote-evidence-pack-*.json")
STAGE_A_REQUIRED_DAYS = 7
# Stage C DualWrite went live 2026-09-29 ~10:33Z (commit 8a5d6d98e1, pin
# ca53e2b055). Post-activation mirror rows must reconcile drift-free.
STAGE_C_ACTIVATED_UTC = "2026-09-29T10:33:00Z"


class DemoteRefused(RuntimeError):
    """A gate failed — demotion is refused, fail-closed."""


def _utc() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def emit(severity: str, event: str, message: str, **data: Any) -> None:
    correlation_id = os.getenv("KORENET_CORRELATION_ID", "unknown")
    print(
        json.dumps(
            {
                "eventType": event,
                "timestampUtc": _utc(),
                "source": "rb-omegafinal-vault-demote",
                "correlationId": correlation_id,
                "causationId": correlation_id,
                "runbookId": RUNBOOK_ID,
                "severity": severity,
                "mode": "shadowMode",
                "movesMoney": False,
                "setsCustomerVisible": False,
                "message": message,
                **data,
            },
            sort_keys=True,
        ),
        flush=True,
    )


def load_parameters() -> Dict[str, Any]:
    try:
        value = json.loads(os.getenv("KORENET_RUNBOOK_PARAMETERS", "{}"))
    except json.JSONDecodeError as error:
        raise DemoteRefused("KORENET_RUNBOOK_PARAMETERS is not valid JSON") from error
    if not isinstance(value, dict):
        raise DemoteRefused("KORENET_RUNBOOK_PARAMETERS must be a JSON object")
    return value


def validate_env_and_intent(parameters: Dict[str, Any]) -> Dict[str, Any]:
    if os.getenv("KORENET_RUNBOOK_ID") != RUNBOOK_ID:
        raise DemoteRefused("KORENET_RUNBOOK_ID mismatch — refusing")
    if os.getenv("KORENET_CONFIRMATION_PHRASE") != CONFIRMATION_PHRASE:
        raise DemoteRefused("confirmation phrase mismatch — refusing")

    intent = parameters.get("executionIntentObject")
    if not isinstance(intent, dict):
        raise DemoteRefused("executionIntentObject must be a JSON object")
    allowed = {
        "runbookId",
        "requestedAction",
        "verificationOnly",
        "movesMoney",
        "executeMode",
    }
    unknown = set(intent) - allowed
    if unknown:
        raise DemoteRefused(
            f"executionIntentObject has unsupported keys: {sorted(unknown)}"
        )
    if intent.get("runbookId") != RUNBOOK_ID:
        raise DemoteRefused("intent.runbookId mismatch — refusing")
    if intent.get("requestedAction") != REQUESTED_ACTION:
        raise DemoteRefused(f"intent.requestedAction must be {REQUESTED_ACTION}")
    if intent.get("verificationOnly") is not False:
        raise DemoteRefused(
            "intent.verificationOnly must be false — this is a demote transition"
        )
    if intent.get("movesMoney") is not False:
        raise DemoteRefused("intent.movesMoney must be false — demotion moves no money")
    if intent.get("executeMode") is not True:
        raise DemoteRefused(
            "intent.executeMode must be true — the out-of-band human flip "
            "is delivered through this parameter"
        )
    return intent


def _deep_find(obj: Any, key: str) -> List[Any]:
    found: List[Any] = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k == key:
                found.append(v)
            found.extend(_deep_find(v, key))
    elif isinstance(obj, list):
        for item in obj:
            found.extend(_deep_find(item, key))
    return found


def gate_policy_parse() -> Tuple[bool, str]:
    """The spec must still ship un-demoted, shadow-mode, fail-closed."""
    if not RUNBOOK_YAML.is_file():
        return (False, f"spec missing: {RUNBOOK_YAML.name}")
    try:
        import yaml  # type: ignore
    except Exception:
        return (False, "PyYAML unavailable — cannot parse contract (fail-closed)")
    try:
        spec = yaml.safe_load(RUNBOOK_YAML.read_text(encoding="utf-8"))
    except Exception as exc:
        return (False, f"yaml parse error: {exc}")
    demoted_vals = _deep_find(spec, "demoted")
    ships_undemoted = bool(demoted_vals) and all(v is False for v in demoted_vals)
    fail_closed = any(v is True for v in _deep_find(spec, "failClosed"))
    exec_vals = _deep_find(spec, "executeMode")
    execute_ok = bool(exec_vals) and all(v is False for v in exec_vals)
    mode_ok = "shadowMode" in [str(m) for m in _deep_find(spec, "mode")]
    ok = ships_undemoted and fail_closed and execute_ok and mode_ok
    return (
        ok,
        f"demoted(all)={demoted_vals} failClosed={fail_closed} "
        f"executeMode(all)={exec_vals} shadowMode={mode_ok}",
    )


def gate_cutover_spec() -> Tuple[bool, str]:
    """Cutover spec must mark Stage D still gated (not already executed)."""
    if not CUTOVER_YAML.is_file():
        return (False, f"cutover spec missing: {CUTOVER_YAML.name}")
    try:
        text = CUTOVER_YAML.read_text(encoding="utf-8")
    except Exception as exc:
        return (False, f"cutover spec unreadable: {exc}")
    status_lines = [l for l in text.splitlines()[:6] if "status" in l.lower()]
    already_done = "stage d" in text.lower() and (
        "stage d complete" in text.lower()
        or "stage d: complete" in text.lower()
        or "d_demote" in text.lower()
        and "executed" in text.lower()
    )
    if already_done:
        return (False, "cutover spec already marks Stage D executed — refusing re-run")
    has_stages = all(
        s in text for s in ("A_SHADOW", "B_DUAL_SERVE", "C_DUAL_WRITE", "D_DEMOTE")
    )
    return (
        has_stages and not already_done,
        f"stages_present={has_stages} status={' '.join(status_lines)[:160]}",
    )


def gate_stage_a_window() -> Tuple[bool, str]:
    """Stage A exit: >=7 consecutive UTC days verdict=MATCH, zero drift.

    Evidence file: deployments/sovereign_evidence/
    omegafinal-stage-a-daily-verdicts.json — a list of
    {"date":"YYYY-MM-DD","verdict":"MATCH","drift":0,...} appended by the
    daily shadow-scan job. Missing/malformed/non-contiguous = FAIL.
    """
    # The daily-verdict file accumulates post-build on the writable evidence
    # mount; check OUT_DIR first, then the baked copy.
    candidates = [OUT_DIR / STAGE_A_VERDICTS_FILE.name, STAGE_A_VERDICTS_FILE]
    verdict_file = next((p for p in candidates if p.is_file()), None)
    if verdict_file is None:
        return (
            False,
            f"daily verdict evidence absent: {STAGE_A_VERDICTS_FILE.name} "
            "(fail-closed — the 7-day window cannot be asserted without it)",
        )
    try:
        doc = json.loads(verdict_file.read_text(encoding="utf-8"))
    except Exception as exc:
        return (False, f"verdict file unparseable: {exc}")
    entries = doc.get("dailyVerdicts") if isinstance(doc, dict) else doc
    if not isinstance(entries, list) or not entries:
        return (False, "dailyVerdicts empty — Stage A window has no recorded days")
    parsed = []
    for e in entries:
        try:
            parsed.append(
                (
                    datetime.strptime(e["date"], "%Y-%m-%d").date(),
                    e.get("verdict"),
                    int(e.get("drift", e.get("structuralDrift", 1))),
                )
            )
        except Exception:
            return (False, f"malformed verdict entry: {e}")
    parsed.sort(key=lambda t: t[0])
    streak = 1
    for i in range(1, len(parsed)):
        streak = streak + 1 if (parsed[i][0] - parsed[i - 1][0]).days == 1 else 1
    ok = (
        streak >= STAGE_A_REQUIRED_DAYS
        and all(v == "MATCH" for _, v, _ in parsed[-streak:])
        and all(d == 0 for _, _, d in parsed[-streak:])
    )
    return (
        ok,
        f"days={len(parsed)} consecutiveStreak={streak} "
        f"required={STAGE_A_REQUIRED_DAYS} "
        f"last={parsed[-1][0]} verdict={parsed[-1][1]} drift={parsed[-1][2]}",
    )


OMEGAFINAL_READ_URL = os.getenv(
    "OMEGAFINAL_READ_URL",
    "http://korenet-infrastructure-fastapi.default.svc.cluster.local:8000/internal/omegafinal/read",
)


def _omegafinal_read(
    query: str, parameters: Dict[str, Any], correlation_id: str
) -> Tuple[bool, Any, str]:
    """Governed read over omegafinal.* via the API's whitelisted internal
    endpoint — the executor image carries no SQL driver and needs none."""
    try:
        body = json.dumps(
            {
                "query": query,
                "parameters": parameters,
                "correlationId": correlation_id,
                "agentId": "rb-omegafinal-vault-demote-001",
            }
        ).encode("utf-8")
        headers = {"Content-Type": "application/json"}
        token = os.getenv("OMEGAFINAL_READ_TOKEN")
        if token:
            headers["Authorization"] = f"Bearer {token}"
        req = urllib.request.Request(
            OMEGAFINAL_READ_URL,
            data=body,
            headers=headers,
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=60) as resp:
            doc = json.loads(resp.read().decode("utf-8"))
    except Exception as exc:
        return (False, None, f"omegafinal read unreachable: {exc}")
    if not doc.get("success"):
        return (False, None, f"omegafinal read refused: {doc.get('error')}")
    return (True, doc.get("resultSets"), "")


def _dualwrite_row_hash(vault_id: str, currency: Any, balance: Any) -> str:
    """Recompute the mirror's sourceRowSha256 — byte-identical to
    OmegaFinalVaultMirrorInterceptor.RowHash:
    sha256('dualwrite|public.Vaults|{id}|{ccy}|{bal:0.########}').
    A vault_pair row whose stored hash equals this value was provably
    written by the Stage C dual-write interceptor (pack rows carry pack
    hashes instead)."""
    from decimal import ROUND_HALF_UP, Decimal

    b = Decimal(str(balance if balance is not None else 0))
    q = format(b.quantize(Decimal("0.00000001"), rounding=ROUND_HALF_UP), "f")
    if "." in q:
        q = q.rstrip("0").rstrip(".")
    if q in ("-0", ""):
        q = "0"
    canonical = f"dualwrite|public.Vaults|{vault_id}|{currency or ''}|{q}"
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def gate_stage_c_reconciliation(correlation_id: str) -> Tuple[bool, str]:
    """Live Stage C reconcile — verified at execution time, not asserted.

    Checks (all must pass):
      1. >=1 vault_pair row carries a recomputed dualwrite| sourceRowSha256 —
         proof that real dual-write traffic has landed since activation
         (an empty set is not a clean window)
      2. Every mirrored row reconciles against its public."Vaults" source row
         on vault_id + currency
      3. Full structural scan: every public."Vaults" id exists in
         vault_pair (korenetVaultRef='public.Vaults') with matching currency
    """
    pg_cs = _sql_connstr_opt("KORENET_SQL_CONNECTION_STRING")
    if not pg_cs:
        return (
            False,
            "KORENET_SQL_CONNECTION_STRING unset — cannot reconcile (fail-closed)",
        )

    try:
        import pathlib as _sqle_plib
        import sys as _sqle_sys

        for _sqle_d in [
            *_sqle_plib.Path(__file__).resolve().parents,
            _sqle_plib.Path.cwd(),
        ]:
            if (_sqle_d / "Scripts" / "_sql_env.py").exists():
                _sqle_sys.path.insert(0, str(_sqle_d / "Scripts"))
                break
        from _sql_env import connect as _sql_connect  # noqa: E402
        from _sql_env import sql_cmd as _sql_cmd
        from _sql_env import sql_connection_string as _sql_connstr
        from _sql_env import sql_errors as _sql_errors
        from _sql_env import try_sql_connection_string as _sql_connstr_opt

        pg = _sql_connect(pg_cs)
        cur = pg.cursor()
        cur.execute('SELECT "Id", "Currency", "Balance" FROM dbo."Vaults"')
        pg_rows = {str(r[0]): (r[1], r[2]) for r in cur.fetchall()}
        pg.close()
    except Exception as exc:
        return (False, f"postgres read failed: {exc} (fail-closed)")

    ok, index_sets, detail = _omegafinal_read(
        "vault_pair_index", {"korenetVaultRef": '"public"."Vaults"'}, correlation_id
    )
    if not ok:
        return (False, f"{detail} (fail-closed)")
    mirror = {
        str(r["vaultPairId"]): r for r in (index_sets or []) if r.get("vaultPairId")
    }

    mirrored: List[str] = []
    mirrored_drift: List[str] = []
    for vid, row in mirror.items():
        src = pg_rows.get(vid)
        if src is None:
            continue
        expected = _dualwrite_row_hash(vid, src[0], src[1])
        if str(row.get("sourceRowSha256") or "").lower() != expected:
            continue  # pack-loaded row — not dual-write traffic
        mirrored.append(vid)
        mccy = row.get("currency")
        if mccy and src[0] and str(mccy).upper() != str(src[0]).upper():
            mirrored_drift.append(vid)

    if not mirrored:
        return (
            False,
            "zero rows carry a dualwrite| sourceRowSha256 — no "
            "dual-write traffic has landed; an empty queue is not "
            "a clean Stage C window",
        )

    missing = [k for k in pg_rows if k not in mirror]
    ccy_drift = [
        k
        for k, v in pg_rows.items()
        if k in mirror
        and mirror[k].get("currency")
        and v[0]
        and str(mirror[k]["currency"]).upper() != str(v[0]).upper()
    ]
    ok = not mirrored_drift and not missing and not ccy_drift
    return (
        ok,
        f"mirroredRows={len(mirrored)} mirroredDrift={len(mirrored_drift)} "
        f"sourceRows={len(pg_rows)} mirrorRows={len(mirror)} "
        f"missingInMirror={len(missing)} currencyDrift={len(ccy_drift)} "
        f"sampleMissing={missing[:5]}",
    )


def gate_regulator_evidence_pack() -> Tuple[bool, str]:
    """The regulator-visible pack must exist, parse, and assert completeness.
    Search the baked evidence dir AND the writable out dir — a fresh pack
    dropped on the executor PVC supersedes the baked scaffold."""
    packs = sorted(
        set(
            glob.glob(EVIDENCE_PACK_GLOB)
            + glob.glob(str(OUT_DIR / "stage-d-demote-evidence-pack-*.json"))
        )
    )
    if not packs:
        return (False, "no stage-d-demote-evidence-pack-*.json found (fail-closed)")
    latest = Path(packs[-1])
    try:
        doc = json.loads(latest.read_text(encoding="utf-8"))
    except Exception as exc:
        return (False, f"pack unparseable: {latest.name}: {exc}")
    completeness = doc.get("completeness") or {}
    reqs = doc.get("gateRequirements") or {}
    blocking = doc.get("blockingItems") or []
    attested = completeness.get("attested") is True and bool(
        completeness.get("attestedBy")
    )
    manifest = bool(doc.get("migrationManifestSha256") or doc.get("manifestSha256"))
    all_pass = (
        all((r or {}).get("status") == "PASS" for r in reqs.values()) if reqs else False
    )
    ok = attested and manifest and all_pass and not blocking
    return (
        ok,
        f"pack={latest.name} attested={attested} manifestHash={manifest} "
        f"allGatesPass={all_pass} blockingItems={len(blocking)}",
    )


def gate_golive_readiness() -> Tuple[bool, str]:
    if not READINESS_TOOL.is_file():
        return (False, f"readiness tool missing: {READINESS_TOOL.name}")
    cmd = [sys.executable, str(READINESS_TOOL)]
    if CONTROL_PLANE_REGISTRY.is_file():
        cmd += ["--registry", str(CONTROL_PLANE_REGISTRY)]
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=240)
    except Exception as exc:
        return (False, f"readiness run error: {exc}")
    summary_lines = [
        l.strip()
        for l in proc.stdout.splitlines()
        if l.startswith(("Control planes:", "PNR preflight:"))
    ]
    return (proc.returncode == 0, f"exit={proc.returncode} {'; '.join(summary_lines)}")


def gate_pnr() -> Tuple[bool, str, Dict[str, Any]]:
    url = os.getenv("PNR_PREFLIGHT_URL", "").rstrip("/")
    if not url:
        return (False, "PNR_PREFLIGHT_URL not set — cannot verify (fail-closed)", {})
    token = os.getenv("PNR_PREFLIGHT_TOKEN", "")
    endpoint = f"{url}/api/v1/pnr/go-live/status"
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    try:
        req = urllib.request.Request(endpoint, headers=headers)
        with urllib.request.urlopen(req, timeout=10) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        return (False, f"PNR HTTP {exc.code} — UNVERIFIED (fail-closed)", {})
    except Exception as exc:
        return (False, f"PNR unreachable: {exc} — UNVERIFIED (fail-closed)", {})
    state = data.get("state")
    ksw = data.get("killSwitchArmed")
    armed = (state == 1) or (str(state).strip().lower() == "armed")
    ok = bool(armed) and (ksw is False)
    return (
        ok,
        f"state={state} armed={armed} killSwitchArmed={ksw}",
        {"state": state, "armed": armed, "killSwitchArmed": ksw},
    )


def demote_targets() -> List[Tuple[str, str]]:
    raw = os.getenv(
        "KORENET_API_DEPLOYMENTS", "korenet/korenet-akskoreneet-korenet-api"
    )
    out = []
    for seg in raw.split(","):
        seg = seg.strip()
        if not seg:
            continue
        ns, _, name = seg.partition("/")
        out.append((ns or "default", name or seg))
    return out


def perform_demote() -> Tuple[bool, str]:
    """Flip OmegaFinal__VaultAuthoritative=true on the korenet-api
    deployment(s) and wait for the rollout. kubectl runs with the executor
    pod's serviceaccount (rollout RBAC already scoped)."""
    results = []
    ok_all = True
    for ns, name in demote_targets():
        proc = subprocess.run(
            [
                "kubectl",
                "-n",
                ns,
                "set",
                "env",
                f"deployment/{name}",
                "OmegaFinal__VaultAuthoritative=true",
            ],
            capture_output=True,
            text=True,
            timeout=120,
        )
        if proc.returncode != 0:
            ok_all = False
            results.append(f"{ns}/{name}: set-env FAILED {proc.stderr.strip()[:200]}")
            continue
        roll = subprocess.run(
            [
                "kubectl",
                "-n",
                ns,
                "rollout",
                "status",
                f"deployment/{name}",
                "--timeout=300s",
            ],
            capture_output=True,
            text=True,
            timeout=330,
        )
        if roll.returncode != 0:
            ok_all = False
            results.append(f"{ns}/{name}: rollout FAILED {roll.stderr.strip()[:200]}")
        else:
            results.append(f"{ns}/{name}: {roll.stdout.strip()[:120]}")
    return (ok_all, " | ".join(results))


def write_demoted_state(
    correlation_id: str,
    gates: List[Dict[str, Any]],
    parameters_sha256: str,
    demote_detail: str,
) -> Path:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")

    record = {
        "schema": "korenet.demotion.record/v1",
        "runbookId": RUNBOOK_ID,
        "correlationId": correlation_id,
        "causationId": correlation_id,
        "demoted": True,
        "stage": "D_DEMOTE",
        "authoritative": "omegafinal.vault_pair (KoreNetLedgerDb/koresql0001)",
        "demotedSource": 'public."Vaults" (korenet_fabric) — read-replica/archive',
        "demotedAtUtc": _utc(),
        "parametersSha256": parameters_sha256,
        "gates": gates,
        "demoteMechanism": demote_detail,
        "rollback": "kubectl set env OmegaFinal__VaultAuthoritative- — PG was "
        "never write-starved; deeper demotion replays delta per "
        "omegafinal-vault-cutover.v1.yaml",
        "disarmAuthority": ["sovereign-signer", "gbcc-chair"],
    }
    record_bytes = json.dumps(record, indent=2, sort_keys=True).encode("utf-8")
    record_hash = hashlib.sha256(record_bytes).hexdigest()
    record["demotionRecordSha256"] = record_hash

    record_path = OUT_DIR / f"DEMOTION_RECORD_{RUNBOOK_ID}_DEMOTED_{stamp}.json"
    record_path.write_text(json.dumps(record, indent=2), encoding="utf-8")

    envelope = {
        "schema": "korechain.decision.envelope/v1",
        "runbookId": RUNBOOK_ID,
        "correlationId": correlation_id,
        "causationId": correlation_id,
        "decision": "DEMOTED",
        "demotionRecordSha256": record_hash,
        "anchor": {
            "chain": "KoreChain",
            "anchorType": "decision",
            "anchorId": f"PENDING-SCRIBE-ANCHOR:{record_hash[:16]}",
            "lickSignature": "PENDING-SCRIBE-LICK-SIGNATURE",
            "anchoredAt": "PENDING",
        },
        "fabricFirst": True,
        "irreversibleActions": False,
        "note": "Stage D demote decision anchor. Scribe anchors this hash on "
        "KoreChain; rollback is the VaultAuthoritative flag revert.",
    }
    envelope_path = OUT_DIR / f"KORECHAIN_DECISION_ENVELOPE_{RUNBOOK_ID}_DEMOTED.json"
    envelope_path.write_text(json.dumps(envelope, indent=2), encoding="utf-8")

    emit(
        "INFO",
        "omegafinal.vault.demote.demoted",
        f"DEMOTED — record {record_path.name}, anchor envelope {envelope_path.name}",
        demotionRecordSha256=record_hash,
        demotionRecord=str(record_path),
        anchorEnvelope=str(envelope_path),
    )
    return record_path


def main() -> int:
    correlation_id = os.getenv("KORENET_CORRELATION_ID", "unknown")
    emit(
        "INFO",
        "omegafinal.vault.demote.evaluate",
        "evaluating Stage D demote gates (fail-closed)",
        stage="start",
    )

    parameters = load_parameters()
    intent = validate_env_and_intent(parameters)
    parameters_sha256 = hashlib.sha256(
        json.dumps(parameters, separators=(",", ":"), sort_keys=True).encode("utf-8")
    ).hexdigest()

    gates: List[Dict[str, Any]] = []

    ok, detail = gate_policy_parse()
    gates.append({"id": "policy-parse", "pass": ok, "detail": detail})
    emit(
        "INFO" if ok else "ERROR",
        "omegafinal.vault.demote.gate",
        f"policy-parse {'PASS' if ok else 'FAIL'}: {detail}",
        gate="policy-parse",
        passed=ok,
    )

    ok, detail = gate_cutover_spec()
    gates.append({"id": "cutover-spec", "pass": ok, "detail": detail})
    emit(
        "INFO" if ok else "ERROR",
        "omegafinal.vault.demote.gate",
        f"cutover-spec {'PASS' if ok else 'FAIL'}: {detail}",
        gate="cutover-spec",
        passed=ok,
    )

    ok, detail = gate_stage_a_window()
    gates.append({"id": "stage-a-window", "pass": ok, "detail": detail})
    emit(
        "INFO" if ok else "ERROR",
        "omegafinal.vault.demote.gate",
        f"stage-a-window {'PASS' if ok else 'FAIL'}: {detail}",
        gate="stage-a-window",
        passed=ok,
    )

    ok, detail = gate_stage_c_reconciliation(correlation_id)
    gates.append({"id": "stage-c-reconciliation", "pass": ok, "detail": detail})
    emit(
        "INFO" if ok else "ERROR",
        "omegafinal.vault.demote.gate",
        f"stage-c-reconciliation {'PASS' if ok else 'FAIL'}: {detail}",
        gate="stage-c-reconciliation",
        passed=ok,
    )

    ok, detail = gate_regulator_evidence_pack()
    gates.append({"id": "regulator-evidence-pack", "pass": ok, "detail": detail})
    emit(
        "INFO" if ok else "ERROR",
        "omegafinal.vault.demote.gate",
        f"regulator-evidence-pack {'PASS' if ok else 'FAIL'}: {detail}",
        gate="regulator-evidence-pack",
        passed=ok,
    )

    ok, detail = gate_golive_readiness()
    gates.append({"id": "golive-readiness", "pass": ok, "detail": detail})
    emit(
        "INFO" if ok else "ERROR",
        "omegafinal.vault.demote.gate",
        f"golive-readiness {'PASS' if ok else 'FAIL'}: {detail}",
        gate="golive-readiness",
        passed=ok,
    )

    pnr_ok, pnr_detail, pnr_raw = gate_pnr()
    gates.append({"id": "pnr-armed", "pass": pnr_ok, "detail": pnr_detail})
    emit(
        "INFO" if pnr_ok else "ERROR",
        "omegafinal.vault.demote.gate",
        f"pnr-armed {'PASS' if pnr_ok else 'FAIL'}: {pnr_detail}",
        gate="pnr-armed",
        passed=pnr_ok,
    )

    ks_ok = pnr_raw.get("killSwitchArmed") is False if pnr_raw else False
    ks_detail = (
        f"killSwitchArmed={pnr_raw.get('killSwitchArmed')}"
        if pnr_raw
        else "kill-switch unverified (PNR unread) — fail-closed"
    )
    gates.append({"id": "kill-switch", "pass": ks_ok, "detail": ks_detail})
    emit(
        "INFO" if ks_ok else "ERROR",
        "omegafinal.vault.demote.gate",
        f"kill-switch {'PASS' if ks_ok else 'FAIL'}: {ks_detail}",
        gate="kill-switch",
        passed=ks_ok,
    )

    failed = [g["id"] for g in gates if not g["pass"]]
    if failed:
        emit(
            "ERROR",
            "omegafinal.vault.demote.refused",
            f"DEMOTE REFUSED — failed gates: {failed}",
            failedGates=failed,
            gates=gates,
        )
        return 2

    demoted_ok, demote_detail = perform_demote()
    if not demoted_ok:
        gates.append({"id": "demote-flip", "pass": False, "detail": demote_detail})
        emit(
            "ERROR",
            "omegafinal.vault.demote.refused",
            f"DEMOTE REFUSED — flag flip failed: {demote_detail}",
            failedGates=["demote-flip"],
            gates=gates,
        )
        return 2

    record_path = write_demoted_state(
        correlation_id, gates, parameters_sha256, demote_detail
    )
    emit(
        "INFO",
        "omegafinal.vault.demote.complete",
        "DEMOTE COMPLETE — omegafinal.vault_pair authoritative for vault domain",
        demotionRecord=str(record_path),
    )
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except DemoteRefused as exc:
        emit("ERROR", "omegafinal.vault.demote.refused", str(exc))
        sys.exit(2)
