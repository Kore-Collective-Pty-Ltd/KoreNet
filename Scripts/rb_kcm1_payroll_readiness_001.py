"""
READINESS-VERIFICATION-ONLY runbook for KCM1 payroll.

RB-KCM1-PAYROLL-READINESS-001

This script is intentionally INCAPABLE of executing payroll, moving money,
calculating/settling taxes, issuing Kore IDs, or authorizing any transaction.
It evaluates the readinessDependencies declared in
docs/runbooks/RB-KCM1-PAYROLL-READINESS-001.yaml and emits a PASS / BLOCKED
readiness verdict plus an audit receipt.

Hard guarantees (do not remove):
  - Read-only HTTP GETs only. No POST/PUT/DELETE, no ledger, no bank calls.
  - No payroll PII is emitted: only counts and status strings are recorded.
  - Fail-closed: a stopOnFailure dependency that cannot be proven READY
    counts toward a BLOCKED verdict.
  - The KCM1 stop condition applies: kcm1.korenet.cloud unavailable or
    returning 503 => verdict BLOCKED regardless of other checks.
"""

import argparse
import json
import os
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone

RUNBOOK_ID = "RB-KCM1-PAYROLL-READINESS-001"
KCM1_ORIGIN = "https://kcm1.korenet.cloud"
CRM_API_BASE_DEFAULT = "http://crm-portal.default.svc.cluster.local:8080/"
BLOCKED_TOPIC = "korenet-compliance-errors"
HTTP_TIMEOUT = 15


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _get(url: str, headers: dict | None = None) -> tuple[int | None, dict | None, str]:
    """Read-only GET. Returns (status_code, json_or_none, error_detail)."""
    req = urllib.request.Request(url, headers=headers or {}, method="GET")
    try:
        with urllib.request.urlopen(req, timeout=HTTP_TIMEOUT) as resp:
            body = resp.read().decode("utf-8", errors="replace")
            try:
                return resp.status, json.loads(body), ""
            except json.JSONDecodeError:
                return resp.status, None, "non-JSON body"
    except urllib.error.HTTPError as exc:
        return exc.code, None, f"HTTP {exc.code}"
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        return None, None, f"unreachable: {exc}"


def _service_key() -> str:
    for name in (
        "CRM_PAYROLL_SERVICE_KEY",
        "KORENET_SERVICE_SECRET",
        "KORENET_SERVICE_KEY",
    ):
        value = (os.environ.get(name) or "").strip()
        if value:
            return value
    return ""


def _crm_base() -> str:
    return (os.environ.get("CRM_PAYROLL_API_URL") or CRM_API_BASE_DEFAULT).rstrip(
        "/"
    ) + "/"


def _publish_blocked_verdict(verdict: dict) -> str:
    """Best-effort publish of the BLOCKED verdict to korenet-compliance-errors.

    Uses the shared benjii_eventbus helper when the azure-servicebus stack and
    SERVICE_BUS_NAMESPACE_FQDN are available. Never raises — the outcome is
    recorded in the receipt either way (no silent failure).
    """
    if not (os.getenv("SERVICE_BUS_NAMESPACE_FQDN") or "").strip():
        return "not-published: SERVICE_BUS_NAMESPACE_FQDN unset"
    shared = os.path.join(
        os.environ.get("REPO_ROOT", os.getcwd()), "services", "shared"
    )
    if shared not in sys.path:
        sys.path.append(shared)
    try:
        from benjii_eventbus import build_event_bus  # noqa: PLC0415
        from benjii_runtime_domain import EventEnvelope  # noqa: PLC0415
    except Exception as exc:  # azure-servicebus / helper import unavailable
        return f"not-published: bus helper unavailable ({exc})"
    try:
        bus = build_event_bus()
        bus.publish(
            EventEnvelope.create(
                topic=BLOCKED_TOPIC,
                event_type="PAYROLL_READINESS_BLOCKED",
                correlation_id=verdict["correlationId"],
                source=RUNBOOK_ID,
                severity="HIGH",
                payload={
                    "runbookId": RUNBOOK_ID,
                    "correlationId": verdict["correlationId"],
                    "failingDependencies": verdict["blockingDependencies"],
                    "kcm1Health": verdict["dependencies"]["kcm1-health"]["status"],
                },
            )
        )
        return "published"
    except Exception as exc:
        return f"not-published: {exc}"


def evaluate(correlation_id: str) -> dict:
    deps: dict[str, dict] = {}

    # ── kcm1-health (stop condition) ───────────────────────────────────────
    code, _, err = _get(f"{KCM1_ORIGIN}/health")
    health_ok = code == 200
    deps["kcm1-health"] = {
        "readyCondition": "KCM1 reachable AND not returning 503",
        "status": "READY" if health_ok else "NOT_READY",
        "detail": f"GET {KCM1_ORIGIN}/health -> {code or err}",
        "stopOnFailure": True,
    }

    # ── CRM payroll probes (payroll dependency set) ────────────────────────
    key = _service_key()
    base = _crm_base()
    headers = {"X-KoreNet-Service-Key": key, "Accept": "application/json"}
    probes_ok = True
    probe_results: dict[str, tuple[int | None, dict | None, str]] = {}
    if not key:
        probes_ok = False
    else:
        for name, rel in {
            "config": "api/payroll/config",
            "roster": "api/v1/payroll/roster/export?status=ACTIVE&limit=1&page=1",
            "benefits": "api/payroll/benefits/summary",
            "m365": "api/payroll/m365-status",
            "runs": "api/payroll/runs",
        }.items():
            probe_results[name] = _get(base + rel, headers)
            if probe_results[name][0] != 200 or probe_results[name][1] is None:
                probes_ok = False

    dep_detail = (
        "5/5 CRM payroll probes returned 200 JSON"
        if probes_ok
        else (
            "CRM service key unset"
            if not key
            else "one or more CRM payroll probes failed"
        )
    )
    deps["payroll-dependency"] = {
        "readyCondition": "KCM1 payroll dependency check passes OR approved contingency exists",
        "status": "READY" if probes_ok else "NOT_READY",
        "detail": dep_detail,
        "stopOnFailure": True,
    }

    def _crm(name: str) -> dict | None:
        return probe_results.get(name, (None, None, "not probed"))[1]

    # payroll-package: config locked means the payroll package/policy is
    # prepared and validated (taxes calculated/pending, not marked paid).
    config = _crm("config") or {}
    locked = bool(config.get("payroll_config_locked"))
    deps["payroll-package"] = {
        "readyCondition": "payroll package/paperwork prepared and validated; taxes calculated/pending",
        "status": (
            "READY" if locked else ("NOT_EVALUATED" if not probes_ok else "NOT_READY")
        ),
        "detail": (
            f"payroll_config_locked={locked}"
            if probes_ok
            else "config probe unavailable"
        ),
        "stopOnFailure": True,
    }

    roster = _crm("roster") or {}
    active = roster.get("total")
    deps["employee-records"] = {
        "readyCondition": "employee record checker passes for the payroll set",
        "status": (
            "READY"
            if isinstance(active, int) and active > 0
            else ("NOT_EVALUATED" if not probes_ok else "NOT_READY")
        ),
        "detail": (
            f"{active} active CRM payroll employee record(s)"
            if isinstance(active, int)
            else "roster probe unavailable"
        ),
        "stopOnFailure": True,
    }

    benefits = _crm("benefits") or {}
    schemes = benefits.get("schemes")
    scheme_count = len(schemes) if isinstance(schemes, list) else None
    deps["benefits-links"] = {
        "readyCondition": "benefits link checker passes; benefits verified before payroll",
        "status": (
            "READY"
            if scheme_count and scheme_count > 0
            else ("NOT_EVALUATED" if not probes_ok else "NOT_READY")
        ),
        "detail": (
            f"{scheme_count} active CRM benefit scheme(s)"
            if scheme_count is not None
            else "benefits probe unavailable"
        ),
        "stopOnFailure": True,
    }

    # insurance-verification: no dedicated readiness endpoint exists. A scheme
    # whose code/name/category references insurance counts as evidence.
    insurance_hit = False
    if isinstance(schemes, list):
        for s in schemes:
            if not isinstance(s, dict):
                continue
            blob = " ".join(str(v) for v in s.values()).lower()
            if "insurance" in blob or "medical" in blob or "risk" in blob:
                insurance_hit = True
                break
    deps["insurance-verification"] = {
        "readyCondition": "insurance verified before payroll where applicable",
        "status": "READY" if insurance_hit else "NOT_EVALUATED",
        "detail": (
            "insurance scheme present in benefits summary"
            if insurance_hit
            else "no insurance signal in benefits summary; no dedicated endpoint"
        ),
        "stopOnFailure": True,
    }

    m365 = _crm("m365") or {}
    m_total = m365.get("total")
    m_pending = m365.get("pending")
    mailer_ready = (
        isinstance(m_total, int)
        and isinstance(m_pending, int)
        and m_total > 0
        and m_pending == 0
    )
    deps["mailer-readiness"] = {
        "readyCondition": "mailer readiness validated before payroll communication",
        "status": (
            "READY"
            if mailer_ready
            else ("NOT_EVALUATED" if not probes_ok else "NOT_READY")
        ),
        "detail": (
            f"{(m_total or 0) - (m_pending or 0)} provisioned, {m_pending} pending in CRM M365 status"
            if isinstance(m_total, int) and isinstance(m_pending, int)
            else "M365 status probe unavailable"
        ),
        "stopOnFailure": True,
    }

    runs = _crm("runs") or {}
    run_list = runs.get("runs")
    run_count = len(run_list) if isinstance(run_list, list) else None
    deps["audit-receipt-chain"] = {
        "readyCondition": "audit, receipts, and correlation IDs generated for payroll workflow records",
        "status": (
            "READY"
            if run_count and run_count > 0
            else ("NOT_EVALUATED" if not probes_ok else "NOT_READY")
        ),
        "detail": (
            f"{run_count} CRM payroll run audit record(s) retained"
            if run_count is not None
            else "runs probe unavailable"
        ),
        "stopOnFailure": True,
    }

    # fabric-reporting-backend: warn-only; no unauthenticated probe exists.
    deps["fabric-reporting-backend"] = {
        "readyCondition": "Fabric reporting backbone verified when relied upon",
        "status": "NOT_EVALUATED",
        "detail": "no unauthenticated Fabric health probe configured; warn-only per spec",
        "stopOnFailure": False,
    }

    blocking = [
        dep_id
        for dep_id, dep in deps.items()
        if dep["stopOnFailure"] and dep["status"] != "READY"
    ]
    verdict = "PASS" if not blocking else "BLOCKED"
    return {
        "runbookId": RUNBOOK_ID,
        "mode": "READINESS_VERIFICATION_ONLY",
        "moneyMoved": False,
        "payrollExecuted": False,
        "correlationId": correlation_id,
        "ranAt": _now(),
        "verdict": verdict,
        "blockingDependencies": blocking,
        "dependencies": deps,
        "stopCondition": {
            "kcm1UnavailableOr503": not health_ok,
            "rule": "KCM1 unavailable or 503 => payroll readiness BLOCKED until restore or approved contingency",
        },
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=RUNBOOK_ID)
    parser.add_argument(
        "--correlation-id", default=os.environ.get("KORENET_RUNBOOK_CORRELATION_ID", "")
    )
    parser.add_argument("--confirmation-phrase", default="")
    parser.add_argument("--execute", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    if (
        os.environ.get("KORENET_DRY_RUN") != "1"
        or os.environ.get("KORENET_VERIFICATION_ONLY") != "1"
    ):
        print(
            json.dumps(
                {
                    "runbookId": RUNBOOK_ID,
                    "status": "REFUSED",
                    "reason": "Readiness verification only — must run with "
                    "KORENET_DRY_RUN=1 and KORENET_VERIFICATION_ONLY=1. It cannot "
                    "execute payroll, move money, or change any state.",
                }
            )
        )
        return 2
    if args.execute:
        print(
            json.dumps(
                {
                    "runbookId": RUNBOOK_ID,
                    "status": "REFUSED",
                    "reason": "--execute has no meaning here: this runbook performs no "
                    "state change and there is deliberately no live mode.",
                }
            )
        )
        return 2

    correlation_id = (
        args.correlation_id
        or os.environ.get("KORENET_RUNBOOK_CORRELATION_ID")
        or "unknown"
    )
    verdict = evaluate(correlation_id)

    # Container root filesystem is read-only in the executor deployment; the
    # mounted evidence volume is the durable receipt location.
    evidence_dir = (
        os.environ.get("KORENET_SOVEREIGN_EVIDENCE_DIR")
        or os.environ.get("RUNBOOK_EVIDENCE_DIR")
        or ""
    ).strip()
    if evidence_dir:
        receipt_dir = os.path.join(evidence_dir, "payroll-readiness")
    else:
        receipt_dir = os.path.join(
            os.environ.get("REPO_ROOT", os.getcwd()), "Receipts", "health"
        )
    try:
        os.makedirs(receipt_dir, exist_ok=True)
        stamp = datetime.now(timezone.utc).strftime("%Y%m%d")
        receipt_path = os.path.join(
            receipt_dir, f"{stamp}-kcm1-payroll-readiness-{correlation_id[:8]}.json"
        )
        with open(receipt_path, "w", encoding="utf-8") as fh:
            json.dump(verdict, fh, indent=2)
        verdict["receipt"] = os.path.relpath(
            receipt_path, os.environ.get("REPO_ROOT", os.getcwd())
        )
    except OSError as exc:
        verdict["receipt"] = f"not-written: {exc}"

    if verdict["verdict"] == "BLOCKED":
        verdict["complianceEvent"] = _publish_blocked_verdict(verdict)

    # A completed evaluation — PASS or BLOCKED — exits 0 (verdict is the
    # payload, not a script failure). Only refusals/infra errors exit non-zero.
    print(json.dumps(verdict, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
