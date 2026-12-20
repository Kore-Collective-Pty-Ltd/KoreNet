#!/usr/bin/env python3
# W19-COMPLETED truthNote: "status": "COMPLETED" literals migrated per
# W18-BOOL-CLAIMS section10 - local bookkeeping/infra records relabelled
# COMPLETED_LOCAL, unevidenced money-rail claims UNCONFIRMED, and
# records superseded by an in-file NOT_PERFORMED sweep set to
# NOT_PERFORMED. Same-file status consumers updated atomically; labels
# assert local completion or unconfirmed rail state only.

"""RB-ONE-KORE-BLUEPRINT-VALIDATE-001 — ONE KORE blueprint integrity + no-stub validator.

READ + PUBLISH ONLY. This runbook evaluates the ONE KORE sovereign blueprint for
completeness (Step 1), enforces the no-stub 5-tier policy (Step 2), applies the
readiness gate (Step 9) and final validation (Step 12), then publishes exactly
ONE verdict event: ``one_kore.go`` (everything verified) or ``one_kore.no_go``
(anything missing / unverified / failing).

Doctrine (KoreNet MACHINE LAW):
- READ + PUBLISH only. This runbook NEVER moves money, NEVER deploys, NEVER
  merges, NEVER cuts over, and NEVER arms/disarms the GO-LIVE gate. It reads the
  repository + optional live status endpoints and publishes a verdict event.
- Fail-CLOSED: a component that cannot be positively confirmed at a required
  tier (blueprint artifact missing, or a required bind/deploy/monitor/audit
  status endpoint unreachable / not-ok) is treated as NOT ready. The verdict is
  ``one_kore.go`` only when every component passes every required tier. An
  unattended run with no live evidence supplied therefore emits ``one_kore.no_go``
  by design.
- Phrase gate: requires ``KORENET_CONFIRMATION_PHRASE`` ==
  ``"CONFIRM RUNBOOK EXECUTION: RB-ONE-KORE-BLUEPRINT-VALIDATE-001"`` (supplied
  by the runbook-executor after its own confirmation + PNR-preflight checks).
- No credentials hardcoded. Service Bus uses an explicit connection string
  (``KORENET_SERVICEBUS_CONNECTION``) or Workload Identity
  (``DefaultAzureCredential``). Optional status-endpoint bearer comes from
  ``parameters.authToken`` / ``KORENET_API_TOKEN`` only.
- Immutable evidence written under
  ``deployments/sovereign_evidence/one_kore_blueprint/<runbookId>/``.

The five no-stub tiers evaluated per component (Step 2):
    defined    — blueprint artifact present in the repository (git-tracked).
    bound      — an optional ``bound`` status URL reports {"ok": true}.
    deployed   — an optional ``deployed`` status URL reports {"ok": true}.
    monitored  — an optional ``monitored`` status URL reports {"ok": true}.
    audited    — an optional ``audited`` status URL reports {"ok": true}.

Parameters (KORENET_RUNBOOK_PARAMETERS JSON object):
    requiredTiers      : list of tiers that must PASS for a GO verdict.
                         Default: ["defined","bound","deployed","monitored","audited"]
                         (strict / fail-closed). Set to ["defined"] for a
                         blueprint-presence-only audit.
    componentEndpoints : { "<componentKey>": { "bound": url, "deployed": url,
                         "monitored": url, "audited": url } } — optional live
                         status URLs per component. Missing URLs => UNVERIFIED.
    authToken          : optional bearer token for the status endpoints.
    dryRun             : optional bool (default false) — evaluate + write
                         evidence, do NOT publish the verdict event.
    approvedExecution  : required true for a non-dry-run publish.
    namespace          : optional Service Bus namespace (default korenet-servicebus-premium).
    topic              : optional topic name (default one.kore.readiness).
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

RUNBOOK_ID = "RB-ONE-KORE-BLUEPRINT-VALIDATE-001"
DEFAULT_NAMESPACE = "korenet-servicebus-premium"
DEFAULT_TOPIC = "one.kore.readiness"
GO_EVENT = "one_kore.go"
NO_GO_EVENT = "one_kore.no_go"
HTTP_TIMEOUT_SECONDS = 10
ALL_TIERS = ["defined", "bound", "deployed", "monitored", "audited"]

# ONE KORE blueprint components (Step 1). Each maps to case-insensitive regex
# patterns matched against git-tracked repository paths to establish the
# "defined" tier. Presence proves the blueprint artifact exists; it does NOT
# prove the component is bound/deployed/monitored/audited — those tiers require
# live status endpoints and default to UNVERIFIED (fail-closed).
BLUEPRINT_COMPONENTS: dict[str, dict[str, Any]] = {
    "genesis_block07": {
        "label": "Genesis Block07 (immutable origin)",
        "patterns": [r"genesis.?block", r"genesis"],
    },
    "koreid_chain": {
        "label": "KoreID Chain (identity + lineage + authority)",
        "patterns": [r"kore.?id"],
    },
    "vault": {
        "label": "Vault (truth/evidence/audit/governance repositories)",
        "patterns": [r"vault"],
    },
    "gov_afra": {"label": "Governance — AFRA", "patterns": [r"afra"]},
    "gov_acb": {
        "label": "Governance — ACB",
        "patterns": [r"[/_\-]acb[/_\-]", r"\bacb\b"],
    },
    "gov_ifich": {"label": "Governance — IFICH", "patterns": [r"ifich"]},
    "gov_srb": {
        "label": "Governance — Sovereign Reserve Bank",
        "patterns": [r"sovereign.?reserve", r"reserve.?bank"],
    },
    "gov_uak": {
        "label": "Governance — UAK",
        "patterns": [r"[/_\-]uak[/_\-]", r"\buak\b"],
    },
    "monetary_layer": {
        "label": "Accounting + Monetary Layer (Layer 2, M1)",
        "patterns": [r"monetary", r"layer.?2", r"\bm1\b"],
    },
    "foundation_accounts": {
        "label": "Infinity + Foundation Accounts + AFRA-AID",
        "patterns": [r"infinity.?account", r"foundation.?account", r"afra.?aid"],
    },
    "royal_dragon_vaults": {
        "label": "Royal Dragon Vaults (liquidity control)",
        "patterns": [r"royal.?dragon", r"dragon.?vault"],
    },
    "cap_bpm": {
        "label": "Capability — BPM (business-process / workflow orchestration)",
        "patterns": [
            r"[/_\-]bpm[/_\-]",
            r"\bbpm\b",
            r"workflow.?engine",
            r"koreorchestrator",
            r"process.?orchestrat",
        ],
    },
    "cap_kore": {
        "label": "Capability — Kore",
        "patterns": [r"[/_\-]kore[/_\-]", r"korenet"],
    },
    "cap_korenext": {"label": "Capability — KoreNext", "patterns": [r"korenext"]},
    "cap_korepay": {"label": "Capability — KorePay", "patterns": [r"korepay"]},
    "cap_koreup": {"label": "Capability — KoreUp", "patterns": [r"koreup"]},
    "cap_koreops": {"label": "Capability — KoreOps", "patterns": [r"koreops"]},
    "cap_sentinel": {"label": "Capability — Sentinel", "patterns": [r"sentinel"]},
    "cap_watchdog": {"label": "Capability — Watchdog", "patterns": [r"watchdog"]},
    "cap_grc": {
        "label": "Capability — GRC (governance / risk / compliance)",
        "patterns": [
            r"[/_\-]grc[/_\-]",
            r"\bgrc\b",
            r"governance",
            r"compliance.?module",
            r"korecompliance",
            r"[/_\-]compliance[/_\-]",
        ],
    },
    "cap_legal": {"label": "Capability — Legal", "patterns": [r"legal"]},
    "cap_alie": {
        "label": "Capability — ALIE",
        "patterns": [r"[/_\-]alie[/_\-]", r"\balie\b"],
    },
    "cap_nexus_quantum": {
        "label": "Capability — Nexus Quantum",
        "patterns": [
            r"nexus.?quantum",
            r"quantum.?nexus",
            r"quantum.?sovereign",
            r"quantum.?satellite",
            r"quantum.?mesh",
        ],
    },
    "cap_global_stability": {
        "label": "Capability — Global Stability",
        "patterns": [
            r"global.?stability",
            r"[/_\-]gssc[/_\-]",
            r"\bgssc\b",
            r"systemic.?stability",
        ],
    },
    "commodity_sahara": {"label": "Commodity — Sahara", "patterns": [r"sahara"]},
    "commodity_rrr": {
        "label": "Commodity — RRR",
        "patterns": [r"[/_\-]rrr[/_\-]", r"\brrr\b"],
    },
    "commodity_afri_nexus": {
        "label": "Commodity — Afri Commodity Nexus",
        "patterns": [r"afri.?commodity", r"commodity.?nexus"],
    },
    "orchestration_benjii_prime": {
        "label": "Orchestration — Benjii Prime control plane",
        "patterns": [r"benjii.?prime", r"benjii"],
    },
    "validation_cycle": {
        "label": "Validation Cycle + Certification + Readiness Gate",
        "patterns": [
            r"readiness.?gate",
            r"certification",
            r"golive_readiness",
            r"validation.?cycle",
        ],
    },
    "nat_multi_egress": {
        "label": "NAT multi-egress + infrastructure policies",
        "patterns": [r"multi.?egress", r"nat.?gateway", r"nat.?multi"],
        # Tight content tokens: only genuine NAT-gateway infra
        # declarations (Terraform / Bicep / ARM), never docs/stubs.
        "content_patterns": [
            r"nat_gateway",
            r"natgateway",
            r"azurerm_nat_gateway",
            r"Microsoft\.Network/natGateways",
        ],
    },
    "sharepoint_mapping": {"label": "SharePoint mapping", "patterns": [r"sharepoint"]},
}


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def parse_bool(value: Any, default: bool = False) -> bool:
    if isinstance(value, bool):
        return value
    if value is None:
        return default
    text = str(value).strip().lower()
    if text in {"1", "true", "yes", "y", "on"}:
        return True
    if text in {"0", "false", "no", "n", "off"}:
        return False
    return default


@dataclass
class RunbookContext:
    runbook_id: str
    correlation_id: str
    confirmation_phrase: str
    repo_root: Path
    parameters: dict[str, Any] = field(default_factory=dict)

    def _param(self, *names: str) -> Any:
        for name in names:
            if name in self.parameters and self.parameters[name] not in (None, ""):
                return self.parameters[name]
        return None

    @property
    def dry_run(self) -> bool:
        return parse_bool(self._param("dryRun", "dry_run"), False)

    @property
    def approved_execution(self) -> bool:
        return parse_bool(self._param("approvedExecution", "approved_execution"), False)

    @property
    def content_scan(self) -> bool:
        # When True (default), a component whose artifact is not found by path is
        # re-checked against file CONTENT via `git grep` (fast, tracked-only). This
        # catches infra/config defined inside files (e.g. Terraform nat_gateway)
        # rather than as a dedicated filename. Set contentScan=false to restrict to
        # path-only matching.
        return parse_bool(self._param("contentScan", "content_scan"), True)

    @property
    def required_tiers(self) -> list[str]:
        raw = self._param("requiredTiers", "required_tiers")
        if isinstance(raw, list) and raw:
            tiers = [
                str(t).strip().lower()
                for t in raw
                if str(t).strip().lower() in ALL_TIERS
            ]
            if tiers:
                return tiers
        return list(ALL_TIERS)

    @property
    def component_endpoints(self) -> dict[str, Any]:
        raw = self._param("componentEndpoints", "component_endpoints")
        return raw if isinstance(raw, dict) else {}

    @property
    def auth_token(self) -> str:
        return str(
            self._param("authToken", "auth_token")
            or os.environ.get("KORENET_API_TOKEN")
            or ""
        ).strip()

    @property
    def namespace(self) -> str:
        return str(
            self._param("namespace")
            or os.environ.get("KORENET_SERVICEBUS_NAMESPACE")
            or DEFAULT_NAMESPACE
        ).strip()

    @property
    def topic(self) -> str:
        return str(self._param("topic") or DEFAULT_TOPIC).strip()


def load_context() -> RunbookContext:
    runbook_id = os.environ.get("KORENET_RUNBOOK_ID", "").strip()
    correlation_id = os.environ.get("KORENET_CORRELATION_ID", "").strip()
    confirmation_phrase = os.environ.get("KORENET_CONFIRMATION_PHRASE", "").strip()
    repo_root = Path(
        os.environ.get("REPO_ROOT", Path(__file__).resolve().parents[1])
    ).resolve()

    raw_parameters = os.environ.get("KORENET_RUNBOOK_PARAMETERS", "{}")
    try:
        parameters = json.loads(raw_parameters)
        if not isinstance(parameters, dict):
            raise ValueError("KORENET_RUNBOOK_PARAMETERS must decode to a JSON object")
    except Exception as exc:
        raise RuntimeError(
            f"Invalid KORENET_RUNBOOK_PARAMETERS payload: {exc}"
        ) from exc

    if not runbook_id:
        raise RuntimeError("Missing KORENET_RUNBOOK_ID")
    if not correlation_id:
        raise RuntimeError("Missing KORENET_CORRELATION_ID")
    if not confirmation_phrase:
        raise RuntimeError("Missing KORENET_CONFIRMATION_PHRASE")

    expected_phrase = f"CONFIRM RUNBOOK EXECUTION: {runbook_id}"
    if confirmation_phrase != expected_phrase:
        raise RuntimeError(
            "Confirmation phrase mismatch. "
            f"Expected '{expected_phrase}', got '{confirmation_phrase}'."
        )

    return RunbookContext(
        runbook_id=runbook_id,
        correlation_id=correlation_id,
        confirmation_phrase=confirmation_phrase,
        repo_root=repo_root,
        parameters=parameters,
    )


def list_tracked_paths(repo_root: Path) -> list[str]:
    """Return git-tracked repository paths (lower-cased). Falls back to rglob."""
    try:
        out = subprocess.run(
            ["git", "ls-files"],
            cwd=str(repo_root),
            capture_output=True,
            text=True,
            timeout=120,
            check=True,
        )
        paths = [
            line.strip().lower() for line in out.stdout.splitlines() if line.strip()
        ]
        if paths:
            return paths
    except Exception:
        pass
    # Fallback: bounded rglob (may include untracked files).
    paths = []
    for p in repo_root.rglob("*"):
        try:
            if p.is_file():
                paths.append(str(p.relative_to(repo_root)).replace("\\", "/").lower())
        except Exception:
            continue
    return paths


def http_get_json(
    url: str, token: str = ""
) -> tuple[dict[str, Any] | None, str | None]:
    """Best-effort GET returning (json_or_none, error_or_none). Never raises."""
    req = urllib.request.Request(url, method="GET")
    req.add_header("Accept", "application/json")
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    try:
        with urllib.request.urlopen(req, timeout=HTTP_TIMEOUT_SECONDS) as resp:
            body = resp.read().decode("utf-8", errors="replace")
        data = json.loads(body)
        if not isinstance(data, dict):
            return None, "response was not a JSON object"
        return data, None
    except urllib.error.HTTPError as exc:
        return None, f"HTTP {exc.code}"
    except (urllib.error.URLError, TimeoutError) as exc:
        return None, f"unreachable: {exc}"
    except (ValueError, json.JSONDecodeError) as exc:
        return None, f"malformed JSON: {exc}"
    except Exception as exc:
        return None, f"read error: {exc}"


def evaluate_defined(patterns: list[str], tracked: list[str]) -> tuple[bool, list[str]]:
    """Return (found, sample_matches) for the 'defined' tier."""
    compiled = [re.compile(p, re.IGNORECASE) for p in patterns]
    matches: list[str] = []
    for path in tracked:
        if any(rx.search(path) for rx in compiled):
            matches.append(path)
            if len(matches) >= 3:
                break
    return (len(matches) > 0), matches


def git_grep_files(repo_root: Path, patterns: list[str], limit: int = 3) -> list[str]:
    """Return tracked files whose CONTENT matches any pattern (case-insensitive).

    Uses ``git grep`` (fast, searches only tracked files, ``-I`` skips binary).
    Never raises. Returns up to ``limit`` matching file paths.
    """
    joined = "|".join(f"({p})" for p in patterns)
    # Exclude vendored / generated / publish-artifact trees so content matches
    # reflect real KoreNet source, not third-party stubs or build output. Without
    # this, loose patterns false-match ML stubs (e.g. .stubs/pyspark34/...).
    exclude_globs = [
        ":(exclude).stubs/**",
        ":(exclude)node_modules/**",
        ":(exclude)**/node_modules/**",
        ":(exclude)_publish*/**",
        ":(exclude)dist/**",
        ":(exclude)**/dist/**",
        ":(exclude).venv/**",
        ":(exclude)artifacts/**",
        ":(exclude)**/*.min.js",
        ":(exclude)**/*.lock",
    ]
    try:
        out = subprocess.run(
            ["git", "grep", "-lI", "-iE", joined, "--", *exclude_globs],
            cwd=str(repo_root),
            capture_output=True,
            text=True,
            timeout=120,
        )
        # git grep exit: 0 = matches found, 1 = no matches, >1 = error.
        if out.returncode not in (0, 1):
            return []
        files = [line.strip() for line in out.stdout.splitlines() if line.strip()]
        return files[:limit]
    except Exception:
        return []


def evaluate_live_tier(ctx: RunbookContext, url: Any) -> tuple[str, str]:
    """Grade a live tier from an optional status URL. Returns (status, detail).

    status is PASS / FAIL / UNVERIFIED. Missing URL => UNVERIFIED (fail-closed).
    """
    if not url:
        return "UNVERIFIED", "no status endpoint supplied"
    data, err = http_get_json(str(url), ctx.auth_token)
    if err is not None:
        return "UNVERIFIED", f"status endpoint not readable ({err})"
    ok = parse_bool(data.get("ok"), False)
    return (
        ("PASS", "status endpoint reported ok")
        if ok
        else ("FAIL", f"status endpoint reported not-ok: {data}")
    )


def evaluate_components(ctx: RunbookContext) -> list[dict[str, Any]]:
    tracked = list_tracked_paths(ctx.repo_root)
    endpoints = ctx.component_endpoints
    results: list[dict[str, Any]] = []

    for key, spec in BLUEPRINT_COMPONENTS.items():
        found, sample = evaluate_defined(spec["patterns"], tracked)
        method = "path"
        # Content fallback only for components that declare a TIGHT content_patterns
        # set (curated tokens). Path patterns are too broad for content grep across
        # a large repo, so we never reuse them for content matching.
        content_pats = spec.get("content_patterns")
        if not found and ctx.content_scan and content_pats:
            content_hits = git_grep_files(ctx.repo_root, content_pats)
            if content_hits:
                found, sample, method = True, content_hits, "content"
        tiers: dict[str, dict[str, str]] = {
            "defined": {
                "status": "PASS" if found else "FAIL",
                "detail": (
                    f"{len(sample)}+ {method}-matched artifact(s) e.g. {sample[0]}"
                    if found
                    else "no blueprint artifact found in repository (path or content)"
                ),
            }
        }
        comp_urls = endpoints.get(key, {}) if isinstance(endpoints, dict) else {}
        comp_urls = comp_urls if isinstance(comp_urls, dict) else {}
        for tier in ("bound", "deployed", "monitored", "audited"):
            status, detail = evaluate_live_tier(ctx, comp_urls.get(tier))
            tiers[tier] = {"status": status, "detail": detail}

        # Component verdict across the REQUIRED tiers only.
        required = ctx.required_tiers
        req_statuses = [tiers[t]["status"] for t in required]
        if "FAIL" in req_statuses:
            comp_status = "FAIL"
        elif "UNVERIFIED" in req_statuses:
            comp_status = "UNVERIFIED"
        else:
            comp_status = "PASS"

        results.append(
            {
                "component": key,
                "label": spec["label"],
                "status": comp_status,
                "tiers": tiers,
            }
        )
    return results


def build_verdict(
    ctx: RunbookContext, components: list[dict[str, Any]]
) -> dict[str, Any]:
    missing = [
        c["component"] for c in components if c["tiers"]["defined"]["status"] == "FAIL"
    ]
    failing = [c["component"] for c in components if c["status"] == "FAIL"]
    unverified = [c["component"] for c in components if c["status"] == "UNVERIFIED"]
    go = not failing and not unverified and not missing
    event_type = GO_EVENT if go else NO_GO_EVENT
    return {
        "eventType": event_type,
        "go": go,
        "verdict": "GO" if go else "NO_GO",
        "requiredTiers": ctx.required_tiers,
        "componentsTotal": len(components),
        "missingBlueprint": missing,
        "failing": failing,
        "unverified": unverified,
        "components": components,
        "evaluatedAt": utc_now_iso(),
        "runbookId": ctx.runbook_id,
        "correlationId": ctx.correlation_id,
        "source": ctx.runbook_id,
        "movesMoney": False,
        "deploys": False,
        "armsGoLive": False,
    }


def publish_verdict(ctx: RunbookContext, verdict: dict[str, Any]) -> dict[str, Any]:
    """Publish the single GO/NO-GO verdict event. Fail-closed on any error."""
    from azure.servicebus import ServiceBusClient, ServiceBusMessage

    conn = os.environ.get("KORENET_SERVICEBUS_CONNECTION", "").strip()
    if conn:
        client = ServiceBusClient.from_connection_string(conn)
    else:
        from azure.identity import DefaultAzureCredential

        fqns = f"{ctx.namespace}.servicebus.windows.net"
        client = ServiceBusClient(
            fully_qualified_namespace=fqns, credential=DefaultAzureCredential()
        )

    with client:
        sender = client.get_topic_sender(topic_name=ctx.topic)
        with sender:
            msg = ServiceBusMessage(
                json.dumps(verdict, ensure_ascii=False),
                content_type="application/json",
                subject=verdict["eventType"],
                correlation_id=ctx.correlation_id,
                application_properties={
                    "eventType": verdict["eventType"],
                    "verdict": verdict["verdict"],
                    "runbookId": ctx.runbook_id,
                },
            )
            sender.send_messages(msg)

    return {
        "namespace": ctx.namespace,
        "topic": ctx.topic,
        "published": 1,
        "eventType": verdict["eventType"],
    }


def resolve_evidence_dir(context: RunbookContext) -> Path:
    leaf = Path("one_kore_blueprint") / context.runbook_id
    candidates: list[Path] = []
    env_dir = os.environ.get("KORENET_EVIDENCE_DIR", "").strip()
    if env_dir:
        candidates.append(Path(env_dir) / leaf)
    candidates.append(context.repo_root / "deployments" / "sovereign_evidence" / leaf)
    candidates.append(Path(tempfile.gettempdir()) / "korenet_evidence" / leaf)
    for candidate in candidates:
        try:
            candidate.mkdir(parents=True, exist_ok=True)
            probe = candidate / ".write_test"
            probe.write_text("ok", encoding="utf-8")
            probe.unlink()
            return candidate
        except OSError:
            continue
    raise RuntimeError("no writable evidence directory available")


def main() -> int:
    context = load_context()
    components = evaluate_components(context)
    verdict = build_verdict(context, components)

    if context.dry_run:
        mode = "DRY_RUN"
        publish_result: dict[str, Any] = {"published": 0, "skipped": "dryRun"}
    else:
        if not context.approved_execution:
            raise RuntimeError(
                "Non-dry-run publish requires parameters.approvedExecution=true "
                "(set dryRun=true to evaluate without publishing the verdict)."
            )
        mode = "PUBLISHED"
        publish_result = publish_verdict(context, verdict)

    evidence_root = resolve_evidence_dir(context)
    payload = {
        "runbookId": context.runbook_id,
        "correlationId": context.correlation_id,
        "timestamp": utc_now_iso(),
        "status": "COMPLETED_LOCAL",
        "mode": mode,
        "movesMoney": False,
        "deploys": False,
        "armsGoLive": False,
        "verdict": verdict["verdict"],
        "go": verdict["go"],
        "emitted": verdict["eventType"],
        "requiredTiers": verdict["requiredTiers"],
        "missingBlueprint": verdict["missingBlueprint"],
        "failing": verdict["failing"],
        "unverified": verdict["unverified"],
        "publish": publish_result,
        "verdictDetail": verdict,
    }
    evidence_file = evidence_root / f"{context.correlation_id}.json"
    evidence_file.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    summary = {
        k: payload[k]
        for k in (
            "runbookId",
            "correlationId",
            "status",
            "mode",
            "verdict",
            "go",
            "emitted",
            "missingBlueprint",
            "failing",
            "unverified",
        )
    }
    summary["evidenceFile"] = str(evidence_file)
    print(json.dumps(summary, ensure_ascii=False, indent=2))

    # Fail-closed exit: non-zero when the verdict is NO_GO so the executor and
    # any CI wrapper treat "not ready" as a failed gate, never a silent pass.
    return 0 if verdict["go"] else 2


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as exc:  # surface as a clean fail-closed error
        print(
            json.dumps(
                {
                    "runbookId": RUNBOOK_ID,
                    "status": "FAILED",
                    "error": str(exc),
                    "timestamp": utc_now_iso(),
                },
                ensure_ascii=False,
            ),
            file=sys.stderr,
        )
        sys.exit(1)
