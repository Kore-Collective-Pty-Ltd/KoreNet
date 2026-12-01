"""CLI for the 7.7.7 install engine.

  python -m korenet_infrastructure.release777 validate
  python -m korenet_infrastructure.release777 status  --store DIR [--require-go]
  python -m korenet_infrastructure.release777 ingest  --store DIR --request FILE [--trigger EVIDENCE_ADDED]
  python -m korenet_infrastructure.release777 revoke  --store DIR --receipt-id ID --reason TEXT
  python -m korenet_infrastructure.release777 probe   --store DIR --site NCD [--path /health] [--record]
  python -m korenet_infrastructure.release777 advance --workflow treasury|payroll --from S --to S --evidence FILE
  python -m korenet_infrastructure.release777 finality --route ISO20022 --evidence FILE
  python -m korenet_infrastructure.release777 approval --amount 6000000.00 [--approvals FILE]

Exit codes: 0 success, 1 validation/controller failure, 3 --require-go not satisfied.
Nothing here deploys, enables traffic or moves money; gated steps print proposals.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from datetime import timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional

from korenet_infrastructure.release777.approvals import (
    ApprovalPolicyError,
    load_policy,
    required_approval,
    verify_approvals,
)
from korenet_infrastructure.release777.controller import (
    ControllerError,
    EvidenceController,
)
from korenet_infrastructure.release777.domain import evaluate_settlement
from korenet_infrastructure.release777.manifest import (
    DEFAULT_MANIFEST_PATH,
    ManifestError,
    has_errors,
    load_manifest,
    validate_manifest,
)
from korenet_infrastructure.release777.receipts import (
    FAIL,
    PASS,
    ReceiptError,
    ReceiptStore,
    build_receipt,
)
from korenet_infrastructure.release777.stages import READBACK_STAGE
from korenet_infrastructure.release777.workflows import WorkflowError, advance

PROBE_SOURCE = "release777-cli-probe"


def _print(payload: Any) -> None:
    print(json.dumps(payload, indent=2, default=str))


def _read_json(path: str) -> Dict[str, Any]:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"{path} must contain a JSON object")
    return data


def _eventbus_publisher(topic: str, event: Dict[str, Any]) -> bool:
    from korenet_infrastructure.middleware.event_bus_singleton import _publish

    return _publish(topic, {"event_id": event["eventId"], **event})


def _controller(
    args: argparse.Namespace, manifest: Dict[str, Any]
) -> EvidenceController:
    return EvidenceController(
        manifest,
        ReceiptStore(args.store),
        base_dir=str(Path(args.manifest).parent),
        publisher=_eventbus_publisher if args.publish else None,
        max_evidence_age=timedelta(hours=args.max_age_hours),
        approval_policy=_policy(args),
    )


def _policy(args: argparse.Namespace):
    return load_policy(Path(args.manifest).parent / "approval-policy.json")


def _head_id(
    store: ReceiptStore, kind: str, scope: str, stage: str, item: Optional[str]
) -> Optional[str]:
    key = (
        (kind, scope, "*", item or "")
        if kind == "external-evidence"
        else (kind, scope, stage, "")
    )
    head = store.head(key)
    return head.receiptId if head else None


def cmd_validate(args: argparse.Namespace, manifest: Dict[str, Any]) -> int:
    findings = validate_manifest(manifest, Path(args.manifest).parent)
    try:
        policy = _policy(args)
        policy_summary: Dict[str, Any] = {
            "policyId": policy.policy_id,
            "valid": True,
            "bands": [
                {
                    "tier": b.tier,
                    "above": f"{b.above:.2f}",
                    "approvers": b.approvers,
                    "ownerRequired": b.owner_required,
                }
                for b in policy.bands
            ],
        }
    except ApprovalPolicyError as exc:
        policy_summary = {"valid": False, "error": str(exc)}
    valid = not has_errors(findings) and policy_summary["valid"]
    _print(
        {
            "manifest": str(args.manifest),
            "valid": valid,
            "findings": [f.to_dict() for f in findings],
            "approvalPolicy": policy_summary,
        }
    )
    return 0 if valid else 1


def cmd_approval(args: argparse.Namespace, manifest: Dict[str, Any]) -> int:
    policy = _policy(args)
    requirement = required_approval(
        policy, args.amount, moves_money=not args.non_money, currency=args.currency
    )
    result: Dict[str, Any] = {
        "correlationId": args.correlation_id,
        "requirement": requirement,
    }
    if args.approvals:
        approvals = json.loads(Path(args.approvals).read_text(encoding="utf-8"))
        if not isinstance(approvals, list):
            raise ValueError("--approvals must contain a JSON array")
        problems = verify_approvals(requirement, approvals)
        result.update(satisfied=not problems, problems=problems)
    _print(result)
    return 1 if result.get("satisfied") is False else 0


def cmd_status(args: argparse.Namespace, manifest: Dict[str, Any]) -> int:
    controller = _controller(args, manifest)
    report = controller.report(args.correlation_id)
    _print(report)
    if args.require_go and report["goNoGo"]["bundleDecision"] != "GO":
        return 3
    return 0


def _run_controller(
    args: argparse.Namespace, manifest: Dict[str, Any], trigger: str, receipt
) -> int:
    result = _controller(args, manifest).handle(
        trigger, correlation_id=args.correlation_id, receipt=receipt
    )
    summary = {k: v for k, v in result.items() if k != "report"}
    summary["bundleDecision"] = result["report"]["goNoGo"]["bundleDecision"]
    summary["nextStage"] = result["report"]["plan"]["nextStage"]
    summary["proposals"] = result["report"]["plan"]["proposals"]
    _print(summary)
    return 0


def cmd_ingest(args: argparse.Namespace, manifest: Dict[str, Any]) -> int:
    req = _read_json(args.request)
    store = ReceiptStore(args.store)
    evidence = req.get("evidence")
    if not isinstance(evidence, dict):
        raise ValueError("request.evidence must be a JSON object")
    predecessor = req.get("predecessorReceiptId") or _head_id(
        store,
        req.get("kind", ""),
        req.get("scope", ""),
        req.get("stage", ""),
        evidence.get("item"),
    )
    receipt = build_receipt(
        kind=req.get("kind", ""),
        scope=req.get("scope", ""),
        stage=req.get("stage", ""),
        status=req.get("status", ""),
        evidence=evidence,
        correlation_id=req.get("correlationId") or args.correlation_id,
        idempotency_key=req.get("idempotencyKey", ""),
        source=req.get("source", ""),
        issued_at_utc=req.get("issuedAtUtc"),
        predecessor_receipt_id=predecessor,
        reason=req.get("reason"),
    )
    return _run_controller(args, manifest, args.trigger, receipt)


def cmd_revoke(args: argparse.Namespace, manifest: Dict[str, Any]) -> int:
    store = ReceiptStore(args.store)
    receipt = store.build_revocation(
        args.receipt_id,
        reason=args.reason,
        correlation_id=args.correlation_id,
        source=args.source,
    )
    return _run_controller(args, manifest, "SOURCE_UPDATED", receipt)


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """A probe measures the target itself; a redirect is reported, never followed."""

    def redirect_request(self, *args: Any, **kwargs: Any) -> None:
        return None


def _probe_url(host: str, path: str) -> str:
    if (
        not path.startswith("/")
        or path.startswith("//")
        or any(c in path for c in ("@", "\\", "#", " "))
    ):
        raise ValueError("--path must be an absolute path such as /ready")
    url = f"https://{host}{path}"
    parsed = urllib.parse.urlsplit(url)
    if parsed.hostname != host or parsed.username or parsed.port:
        raise ValueError(f"--path would leave the target host {host}")
    return url


def cmd_probe(args: argparse.Namespace, manifest: Dict[str, Any]) -> int:
    target = manifest["targets"].get(args.site)
    if target is None:
        raise ValueError(
            f"unknown site {args.site!r}; expected one of {list(manifest['targets'])}"
        )
    url = _probe_url(target["host"], args.path)
    opener = urllib.request.build_opener(_NoRedirect)
    started = time.monotonic()
    status_code: Optional[int] = None
    error: Optional[str] = None
    try:
        request = urllib.request.Request(
            url, method="GET", headers={"X-Correlation-Id": args.correlation_id}
        )
        with opener.open(request, timeout=args.timeout) as response:
            status_code = response.status
    except urllib.error.HTTPError as exc:
        status_code = exc.code
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        error = f"{type(exc).__name__}: {exc}"
    latency_ms = int((time.monotonic() - started) * 1000)
    ready = status_code is not None and 200 <= status_code < 300
    evidence = {
        "url": url,
        "host": target["host"],
        "path": args.path,
        "httpStatus": status_code,
        "latencyMs": latency_ms,
        "ready": ready,
    }
    if error:
        evidence["error"] = error
    if not args.record:
        _print({"site": args.site, "recorded": False, **evidence})
        return 0
    store = ReceiptStore(args.store)
    receipt = build_receipt(
        kind="runtime-health",
        scope=args.site,
        stage=READBACK_STAGE,
        status=PASS if ready else FAIL,
        evidence=evidence,
        correlation_id=args.correlation_id,
        idempotency_key=f"probe:{args.site}:{args.correlation_id}",
        source=PROBE_SOURCE,
        predecessor_receipt_id=_head_id(
            store, "runtime-health", args.site, READBACK_STAGE, None
        ),
        reason=None if ready else (error or f"HTTP {status_code}"),
    )
    return _run_controller(args, manifest, "post_deploy_reconcile", receipt)


def cmd_advance(args: argparse.Namespace, manifest: Dict[str, Any]) -> int:
    findings = validate_manifest(manifest, Path(args.manifest).parent)
    if has_errors(findings):
        raise ValueError(
            "package failed validation; refusing to step workflows: "
            + "; ".join(f"{f.code} {f.path}" for f in findings)
        )
    ref = manifest[f"{args.workflow}WorkflowArtifact"]
    doc = _read_json(str(Path(args.manifest).parent / ref["file"]))
    _print(
        advance(
            doc,
            args.from_state,
            args.to_state,
            _read_json(args.evidence),
            args.correlation_id,
            _policy(args),
        )
    )
    return 0


def cmd_finality(args: argparse.Namespace, manifest: Dict[str, Any]) -> int:
    result = evaluate_settlement(args.route, _read_json(args.evidence), manifest)
    _print(
        {"route": args.route, "correlationId": args.correlation_id, **result.to_dict()}
    )
    return 0 if result.final else 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="python -m korenet_infrastructure.release777")
    parser.add_argument("--manifest", default=str(DEFAULT_MANIFEST_PATH))
    parser.add_argument("--correlation-id", default=str(uuid.uuid4()))
    sub = parser.add_subparsers(dest="command", required=True)

    def with_store(p: argparse.ArgumentParser) -> argparse.ArgumentParser:
        p.add_argument("--store", required=True, help="receipt store directory")
        p.add_argument(
            "--publish",
            action="store_true",
            help="publish events via the KoreNet EventBus singleton",
        )
        p.add_argument("--max-age-hours", type=float, default=24.0)
        return p

    sub.add_parser("validate")
    status = with_store(sub.add_parser("status"))
    status.add_argument("--require-go", action="store_true")
    ingest = with_store(sub.add_parser("ingest"))
    ingest.add_argument("--request", required=True)
    ingest.add_argument("--trigger", default="EVIDENCE_ADDED")
    revoke = with_store(sub.add_parser("revoke"))
    revoke.add_argument("--receipt-id", required=True)
    revoke.add_argument("--reason", required=True)
    revoke.add_argument("--source", default="release777-cli")
    probe = with_store(sub.add_parser("probe"))
    probe.add_argument("--site", required=True)
    probe.add_argument(
        "--path", required=True, help="readiness path on the site host, e.g. /ready"
    )
    probe.add_argument("--timeout", type=float, default=15.0)
    probe.add_argument("--record", action="store_true")
    adv = sub.add_parser("advance")
    adv.add_argument("--workflow", choices=("treasury", "payroll"), required=True)
    adv.add_argument("--from", dest="from_state", required=True)
    adv.add_argument("--to", dest="to_state", required=True)
    adv.add_argument("--evidence", required=True)
    fin = sub.add_parser("finality")
    fin.add_argument(
        "--route", choices=("DLT_TO_WALLET", "DLT_TO_BANK", "ISO20022"), required=True
    )
    fin.add_argument("--evidence", required=True)
    appr = sub.add_parser("approval")
    appr.add_argument(
        "--amount", help="instruction total as a DECIMAL_STRING, e.g. 6000000.00"
    )
    appr.add_argument("--currency")
    appr.add_argument("--non-money", action="store_true")
    appr.add_argument(
        "--approvals", help='JSON array of {"approverId": "...", "automated": false}'
    )
    return parser


COMMANDS = {
    "validate": cmd_validate,
    "status": cmd_status,
    "ingest": cmd_ingest,
    "revoke": cmd_revoke,
    "probe": cmd_probe,
    "advance": cmd_advance,
    "finality": cmd_finality,
    "approval": cmd_approval,
}


def main(argv: Optional[List[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        uuid.UUID(args.correlation_id)
        manifest = load_manifest(args.manifest)
        return COMMANDS[args.command](args, manifest)
    except (
        ManifestError,
        ReceiptError,
        ControllerError,
        WorkflowError,
        ValueError,
        TypeError,
        AttributeError,
        KeyError,
        OSError,
    ) as exc:
        _print(
            {
                "error": type(exc).__name__,
                "message": str(exc),
                "correlationId": args.correlation_id,
            }
        )
        return 1


if __name__ == "__main__":
    sys.exit(main())
