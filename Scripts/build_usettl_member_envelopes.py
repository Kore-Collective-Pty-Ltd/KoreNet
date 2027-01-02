#!/usr/bin/env python3
"""Build KoreNet 777.1.1 ecosystem envelopes for every canonical USETTL member.

Sources (read-only):
  config/usettl/member-bank-roots.json          canonical member registry
  config/usettl/pairing-manifests/*.json        KSSCP pairing manifests
  config/desired-state/cluster-*.banks.json     bank agent-node desk manifests

Output:
  config/usettl/envelopes/<bankNodeId>.json     one envelope per member
  config/usettl/envelopes/index.json            deterministic summary

The member-node state is derived only from evidence on disk:
  * MEMBER_NODE_SIGNED_OFF needs an unexpired pairing manifest that carries a
    bank signature field. The signature is recorded as present, not verified.
  * BANK_VERIFIED and LIVE are never emitted: no source in the repository
    attests bank verification or bank runtime connectivity.
  * Conflicting pairing documents are quarantined per member. Both source
    hashes remain visible; no document is selected or treated as signoff.
    Offline generation is allowed but publication of the batch is refused.
  * Everything else is BLOCKED with explicit blockedReasons.

Rebuilds are idempotent: an envelope whose member content is unchanged is left
byte-for-byte untouched (same eventId, eventTimeUtc and correlationId).

Usage:
  python Scripts/build_usettl_member_envelopes.py            # build / update
  python Scripts/build_usettl_member_envelopes.py --check    # verify, exit 1 on drift
  python Scripts/build_usettl_member_envelopes.py --publish  # send in-sync envelopes to usettl-member-events
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator, FormatChecker

ROOT = Path(__file__).resolve().parents[1]
SCHEMA_REL = "config/usettl/ecosystem-envelope.777.1.1.schema.json"
REGISTRY_REL = "config/usettl/member-bank-roots.json"
MANIFEST_DIR_REL = "config/usettl/pairing-manifests"
DSM_DIR_REL = "config/desired-state"
DSM_GLOB = "cluster-*.banks.json"
OUT_DIR_REL = "config/usettl/envelopes"
SB_NAMESPACE = "korenet-servicebus"
SB_FQDN = f"{SB_NAMESPACE}.servicebus.windows.net"
MEMBER_TOPIC = "usettl-member-events"
PUBLISH_RECEIPTS_DIR_REL = "artifacts/usettl/member-envelope-publish"

SCHEMA_VERSION = "777.1.1"
EVENT_TYPE = "usettl.member.node.state"
EVENT_VERSION = 1
PROJECT_ID = "usettl-member-registry"
SOURCE = "build_usettl_member_envelopes"
ENVELOPE_NAMESPACE = uuid.uuid5(
    uuid.NAMESPACE_URL, "https://korenet.cloud/usettl/envelopes/777.1.1"
)
SIGNATURE_FIELDS = ("bankSignature", "signature", "signatures", "signedBy")
LIVE_INVENTORY_PATTERN = re.compile(
    r"verified 1/1 live|live-inventory|live kubectl", re.IGNORECASE
)


class EnvelopeBuildError(RuntimeError):
    """Raised when a source is missing, malformed or ambiguous. Never swallowed."""


def log(
    severity: str, message: str, correlation_id: str | None = None, **context: Any
) -> None:
    print(
        json.dumps(
            {
                "timestamp": datetime.now(timezone.utc)
                .isoformat()
                .replace("+00:00", "Z"),
                "severity": severity,
                "source": SOURCE,
                "correlationId": correlation_id,
                "message": message,
                "context": context,
            },
            sort_keys=True,
        ),
        file=sys.stderr,
    )


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def canonical(obj: Any) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def render(obj: Any) -> str:
    return json.dumps(obj, indent=2, ensure_ascii=False) + "\n"


def load_json(path: Path) -> tuple[Any, str]:
    try:
        raw = path.read_bytes()
    except OSError as exc:
        raise EnvelopeBuildError(f"cannot read {path}: {exc}") from exc
    try:
        return json.loads(raw.decode("utf-8-sig")), sha256_bytes(raw)
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise EnvelopeBuildError(f"malformed JSON in {path}: {exc}") from exc


def _is_rfc3339_datetime(instance: object) -> bool:
    if not isinstance(instance, str):
        return True
    text = instance.strip()
    if not text:
        return False
    if text.endswith(("Z", "z")):
        text = text[:-1] + "+00:00"
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError:
        return False
    return parsed.tzinfo is not None


def build_validator(schema: dict[str, Any]) -> Draft202012Validator:
    Draft202012Validator.check_schema(schema)
    checker = FormatChecker()
    checker.checkers = dict(Draft202012Validator.FORMAT_CHECKER.checkers)
    checker.checkers["date-time"] = (_is_rfc3339_datetime, ())
    return Draft202012Validator(schema, format_checker=checker)


def validation_errors(
    validator: Draft202012Validator, envelope: dict[str, Any]
) -> list[str]:
    return sorted(
        f"{'/'.join(str(p) for p in err.absolute_path) or '<root>'}: {err.message}"
        for err in validator.iter_errors(envelope)
    )


@dataclass(frozen=True)
class SourceFile:
    rel: str
    sha256: str
    data: Any


@dataclass(frozen=True)
class Desk:
    name: str
    namespace: str
    cluster: str
    dsm: SourceFile
    deployment_evidence: str


@dataclass
class Sources:
    schema: SourceFile
    registry: SourceFile
    manifests: dict[str, SourceFile] = field(default_factory=dict)
    ambiguous_manifests: dict[str, list[SourceFile]] = field(default_factory=dict)
    dsms: list[SourceFile] = field(default_factory=list)


def rel_path(root: Path, path: Path) -> str:
    return path.relative_to(root).as_posix()


def load_sources(root: Path) -> Sources:
    schema_data, schema_hash = load_json(root / SCHEMA_REL)
    registry_data, registry_hash = load_json(root / REGISTRY_REL)
    members = registry_data.get("members") if isinstance(registry_data, dict) else None
    if not isinstance(members, list) or not members:
        raise EnvelopeBuildError(f"{REGISTRY_REL} has no 'members' list")

    sources = Sources(
        schema=SourceFile(SCHEMA_REL, schema_hash, schema_data),
        registry=SourceFile(REGISTRY_REL, registry_hash, registry_data),
    )

    manifest_dir = root / MANIFEST_DIR_REL
    if manifest_dir.is_dir():
        for path in sorted(manifest_dir.glob("*.json")):
            data, digest = load_json(path)
            node_id = data.get("bankNodeId") if isinstance(data, dict) else None
            if not node_id and isinstance(data, dict) and data.get("documentType"):
                # Non-manifest companion documents (e.g. activation addenda) live in
                # this directory next to the manifests; they are evidence for the
                # base manifest, not manifests themselves. Skip rather than fail.
                log(
                    "INFO",
                    f"skipping non-manifest document {rel_path(root, path)}",
                    documentType=data.get("documentType"),
                )
                continue
            if not node_id:
                raise EnvelopeBuildError(f"pairing manifest {path} has no bankNodeId")
            source = SourceFile(rel_path(root, path), digest, data)
            if node_id in sources.ambiguous_manifests:
                sources.ambiguous_manifests[node_id].append(source)
            elif node_id in sources.manifests:
                sources.ambiguous_manifests[node_id] = [
                    sources.manifests.pop(node_id),
                    source,
                ]
            else:
                sources.manifests[node_id] = source

    for node_id, candidates in sorted(sources.ambiguous_manifests.items()):
        log(
            "HIGH",
            "Ambiguous pairing manifests quarantined; publication blocked",
            bankNodeId=node_id,
            refs=[candidate.rel for candidate in candidates],
        )

    dsm_dir = root / DSM_DIR_REL
    if dsm_dir.is_dir():
        for path in sorted(dsm_dir.glob(DSM_GLOB)):
            data, digest = load_json(path)
            if not isinstance(data, dict) or not isinstance(
                data.get("Components"), list
            ):
                raise EnvelopeBuildError(
                    f"desired-state manifest {path} has no Components list"
                )
            sources.dsms.append(SourceFile(rel_path(root, path), digest, data))
    return sources


def find_desk(member: dict[str, Any], dsms: list[SourceFile]) -> Desk | None:
    """Exact deployment-name match wins over BIC-namespace match."""
    by_name = f"{member['bankNodeId']}-agent-node"
    by_namespace = f"bank-{member['bic'].lower()}"
    namespace_hit: Desk | None = None
    for dsm in dsms:
        for comp in dsm.data["Components"]:
            name, namespace = comp.get("Name", ""), comp.get("Namespace", "")
            if name != by_name and namespace != by_namespace:
                continue
            baseline = str((comp.get("Baseline") or {}).get("baselineSource", ""))
            evidence = (
                "LIVE_INVENTORY_RECORDED"
                if LIVE_INVENTORY_PATTERN.search(baseline)
                else "DECLARED_ONLY"
            )
            desk = Desk(
                name, namespace, str(dsm.data.get("ScopeKey", "")), dsm, evidence
            )
            if name == by_name:
                return desk
            namespace_hit = namespace_hit or desk
    return namespace_hit


def parse_utc(value: Any) -> datetime | None:
    if not isinstance(value, str) or not value:
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)


def signature_present(manifest: dict[str, Any]) -> bool:
    return any(manifest.get(key) not in (None, "", [], {}) for key in SIGNATURE_FIELDS)


def assess(
    member: dict[str, Any],
    manifest: SourceFile | None,
    desk: Desk | None,
    as_of: datetime,
) -> tuple[str, str, list[str], list[str], dict[str, Any]]:
    """Return (evidenceState, memberNodeState, signoffRefs, blockedReasons, manifestSummary)."""
    reasons: list[str] = []
    manifest_summary: dict[str, Any] = {"present": manifest is not None}
    signed = False

    if manifest is None:
        reasons.append("NO_PAIRING_MANIFEST_ON_DISK")
    else:
        data = manifest.data
        expires = parse_utc(data.get("expiresAt"))
        signed = signature_present(data)
        manifest_summary.update(
            {
                "ref": manifest.rel,
                "pairingId": data.get("pairingId"),
                "issuedAt": data.get("issuedAt"),
                "expiresAt": data.get("expiresAt"),
                "bankSignaturePresent": signed,
                "bankSignatureVerification": (
                    "PRESENT_UNVERIFIED" if signed else "ABSENT"
                ),
            }
        )
        if data.get("pairingId") != member["pairingId"]:
            reasons.append("PAIRING_MANIFEST_PAIRING_ID_MISMATCH")
        if expires is None:
            reasons.append("PAIRING_MANIFEST_EXPIRY_UNREADABLE")
        elif expires <= as_of:
            reasons.append("PAIRING_MANIFEST_EXPIRED")
        if not signed:
            reasons.append("PAIRING_MANIFEST_HAS_NO_BANK_SIGNATURE")

    if desk is None:
        reasons.append("NO_AGENT_NODE_DESK_DECLARED")
    elif desk.deployment_evidence != "LIVE_INVENTORY_RECORDED":
        reasons.append("AGENT_NODE_DESK_DECLARED_NOT_OBSERVED")

    if manifest is not None and signed and not reasons:
        return (
            "MEMBER_NODE_SIGNED_OFF",
            "MEMBER_NODE_SIGNED_OFF",
            [manifest.rel],
            [],
            manifest_summary,
        )

    reasons.append("BANK_RUNTIME_CONNECTIVITY_NOT_VERIFIED")
    return "WAITING_FOR_SOURCE", "BLOCKED", [], reasons, manifest_summary


def member_body(
    member: dict[str, Any],
    index: int,
    sources: Sources,
    as_of: datetime,
    environment: str,
) -> dict[str, Any]:
    """Envelope content that defines the member's state; excludes per-run identifiers."""
    for key in ("bankNodeId", "bic", "pairingId", "membership"):
        if not member.get(key):
            raise EnvelopeBuildError(
                f"member at {REGISTRY_REL}/members/{index} is missing '{key}'"
            )

    manifest = sources.manifests.get(member["bankNodeId"])
    desk = find_desk(member, sources.dsms)
    evidence_state, node_state, signoff_refs, reasons, manifest_summary = assess(
        member, manifest, desk, as_of
    )
    ambiguous = sources.ambiguous_manifests.get(member["bankNodeId"], [])
    if ambiguous:
        # No candidate can become the authoritative manifest by filename,
        # chronology, matching pairingId, or signature-field presence.
        reasons = [
            "AMBIGUOUS_PAIRING_MANIFESTS",
            *(reason for reason in reasons if reason != "NO_PAIRING_MANIFEST_ON_DISK"),
        ]
        manifest_summary = {
            "present": True,
            "resolution": "AMBIGUOUS_QUARANTINED",
            "candidates": [
                {"ref": candidate.rel, "sha256": candidate.sha256}
                for candidate in ambiguous
            ],
        }

    evidence_refs = [
        {
            "ref": sources.registry.rel,
            "sha256": sources.registry.sha256,
            "kind": "usettl-member-registry",
            "pointer": f"/members/{index}",
        }
    ]
    if manifest is not None:
        evidence_refs.append(
            {
                "ref": manifest.rel,
                "sha256": manifest.sha256,
                "kind": "ksscp-pairing-manifest",
            }
        )
    for candidate in ambiguous:
        evidence_refs.append(
            {
                "ref": candidate.rel,
                "sha256": candidate.sha256,
                "kind": "ksscp-pairing-manifest",
            }
        )
    if desk is not None:
        evidence_refs.append(
            {
                "ref": desk.dsm.rel,
                "sha256": desk.dsm.sha256,
                "kind": "desired-state-bank-desk",
                "pointer": f"Components[Name={desk.name}]",
            }
        )

    member_node: dict[str, Any] = {
        "state": node_state,
        "institutionId": member["bic"],
        "nodeId": member["bankNodeId"],
        "pairingId": member["pairingId"],
        "signoffEvidenceRefs": signoff_refs,
        "runtimeConnectivityVerified": False,
        "live": False,
    }
    if reasons:
        member_node["blockedReasons"] = reasons
    if desk is not None:
        member_node["agentNode"] = desk.name

    return {
        "schemaVersion": SCHEMA_VERSION,
        "eventType": EVENT_TYPE,
        "eventVersion": EVENT_VERSION,
        "sourceSystem": "usettl",
        "sourceRecordId": f"{member['bankNodeId']}:{member['pairingId']}",
        "sourceRecordType": "usettl-member-bank-root",
        "category": "usettl-membership",
        "subcategory": "member-node-state",
        "entityOrCustomerId": member["bic"],
        "koreId": None,
        "relationshipIds": [member["pairingId"], member["bic"]],
        "projectId": PROJECT_ID,
        "releaseId": SCHEMA_VERSION,
        "releaseClass": "777",
        "environment": environment,
        "causationId": None,
        "status": member["membership"],
        "evidenceState": evidence_state,
        "memberNode": member_node,
        "payload": {
            "member": {
                "bankNodeId": member["bankNodeId"],
                "bic": member["bic"],
                "bankName": member.get("bankName"),
                "jurisdiction": member.get("jurisdiction"),
                "membership": member["membership"],
                "pairingId": member["pairingId"],
                "routes": member.get("routes", []),
                "registryEvidenceLabel": member.get("evidence"),
            },
            "pairingManifest": manifest_summary,
            "agentNodeDesk": {
                "declared": desk is not None,
                "name": desk.name if desk else None,
                "namespace": desk.namespace if desk else None,
                "cluster": desk.cluster if desk else None,
                "deploymentEvidence": desk.deployment_evidence if desk else "NONE",
                "note": "KoreNet-side agent node; does not imply bank control or bank runtime connectivity.",
            },
        },
        "evidenceRefs": evidence_refs,
        "receiptRefs": [],
        "security": {
            "classification": "CONFIDENTIAL",
            "containsSecrets": False,
            "containsPii": False,
            "signatureState": "UNSIGNED",
        },
        "routing": {
            "subject": EVENT_TYPE,
            "partitionKey": member["bankNodeId"],
            "namespace": SB_NAMESPACE,
            "topic": MEMBER_TOPIC,
            "messageIdSource": "eventId",
            "publishState": (
                "BLOCKED_AMBIGUOUS_PAIRING_MANIFESTS" if ambiguous else "PUBLISHABLE"
            ),
            "topicNote": "Provisioned by infra/bicep/usettl-member-servicebus.bicep; publish receipts are recorded under "
            + PUBLISH_RECEIPTS_DIR_REL
            + ".",
        },
    }


@dataclass
class BuildResult:
    envelopes: dict[str, str]  # filename -> rendered content
    stale: list[str]  # envelope files on disk with no registry member
    correlation_id: str
    ambiguous_members: tuple[str, ...] = ()


def plan(root: Path, as_of: datetime, environment: str) -> BuildResult:
    sources = load_sources(root)
    validator = build_validator(sources.schema.data)
    out_dir = root / OUT_DIR_REL
    members = sources.registry.data["members"]

    batch_hash = sha256_bytes(
        canonical(
            {
                "schema": sources.schema.sha256,
                "registry": sources.registry.sha256,
                "manifests": {
                    k: v.sha256 for k, v in sorted(sources.manifests.items())
                },
                **(
                    {
                        "ambiguousManifests": {
                            k: [candidate.sha256 for candidate in candidates]
                            for k, candidates in sorted(
                                sources.ambiguous_manifests.items()
                            )
                        }
                    }
                    if sources.ambiguous_manifests
                    else {}
                ),
                "dsms": {d.rel: d.sha256 for d in sources.dsms},
                "environment": environment,
            }
        ).encode()
    )
    correlation_id = str(uuid.uuid5(ENVELOPE_NAMESPACE, f"correlation:{batch_hash}"))
    run_id = str(uuid.uuid5(ENVELOPE_NAMESPACE, f"run:{batch_hash}"))
    event_time = (
        as_of.astimezone(timezone.utc)
        .replace(microsecond=0)
        .isoformat()
        .replace("+00:00", "Z")
    )

    seen: set[str] = set()
    envelopes: dict[str, str] = {}
    index_rows: list[dict[str, Any]] = []

    for i, member in enumerate(members):
        body = member_body(member, i, sources, as_of, environment)
        node_id = member["bankNodeId"]
        if node_id in seen:
            raise EnvelopeBuildError(f"duplicate bankNodeId in registry: {node_id}")
        seen.add(node_id)

        idempotency_key = sha256_bytes(canonical(body).encode())
        filename = f"{node_id}.json"
        existing_path = out_dir / filename
        envelope: dict[str, Any] | None = None

        if existing_path.is_file():
            existing, _ = load_json(existing_path)
            if (
                isinstance(existing, dict)
                and existing.get("idempotencyKey") == idempotency_key
            ):
                envelope = existing

        if envelope is None:
            envelope = {
                **body,
                "eventId": str(
                    uuid.uuid5(ENVELOPE_NAMESPACE, f"event:{idempotency_key}")
                ),
                "eventTimeUtc": event_time,
                "correlationId": correlation_id,
                "runId": run_id,
                "idempotencyKey": idempotency_key,
            }

        errors = validation_errors(validator, envelope)
        if errors:
            raise EnvelopeBuildError(f"envelope for {node_id} fails schema: {errors}")

        envelopes[filename] = render(envelope)
        node = envelope["memberNode"]
        index_rows.append(
            {
                "bankNodeId": node_id,
                "bic": member["bic"],
                "membership": member["membership"],
                "file": filename,
                "eventId": envelope["eventId"],
                "evidenceState": envelope["evidenceState"],
                "memberNodeState": node["state"],
                "agentNode": node.get("agentNode"),
                "deskDeploymentEvidence": envelope["payload"]["agentNodeDesk"][
                    "deploymentEvidence"
                ],
                "blockedReasons": node.get("blockedReasons", []),
            }
        )

    def count(key: str) -> dict[str, int]:
        out: dict[str, int] = {}
        for row in index_rows:
            out[row[key]] = out.get(row[key], 0) + 1
        return dict(sorted(out.items()))

    envelopes["index.json"] = render(
        {
            "schemaVersion": SCHEMA_VERSION,
            "schemaRef": {"ref": sources.schema.rel, "sha256": sources.schema.sha256},
            "registryRef": {
                "ref": sources.registry.rel,
                "sha256": sources.registry.sha256,
            },
            "environment": environment,
            "memberCount": len(index_rows),
            "byMembership": count("membership"),
            "byMemberNodeState": count("memberNodeState"),
            "byDeskDeploymentEvidence": count("deskDeploymentEvidence"),
            "members": index_rows,
        }
    )

    stale: list[str] = []
    if out_dir.is_dir():
        stale = sorted(
            p.name for p in out_dir.glob("*.json") if p.name not in envelopes
        )
    return BuildResult(
        envelopes, stale, correlation_id, tuple(sorted(sources.ambiguous_manifests))
    )


def write(root: Path, result: BuildResult) -> list[str]:
    out_dir = root / OUT_DIR_REL
    out_dir.mkdir(parents=True, exist_ok=True)
    changed: list[str] = []
    for name, content in result.envelopes.items():
        path = out_dir / name
        if path.is_file() and path.read_text(encoding="utf-8") == content:
            continue
        path.write_text(content, encoding="utf-8", newline="\n")
        changed.append(name)
    for name in result.stale:
        (out_dir / name).unlink()
        changed.append(f"-{name}")
    return changed


def check(root: Path, result: BuildResult) -> list[str]:
    out_dir = root / OUT_DIR_REL
    problems = [f"stale envelope file: {name}" for name in result.stale]
    for name, content in result.envelopes.items():
        path = out_dir / name
        if not path.is_file():
            problems.append(f"missing: {name}")
        elif path.read_text(encoding="utf-8") != content:
            problems.append(f"out of date: {name}")
    return problems


def envelope_message(envelope: dict[str, Any]) -> dict[str, Any]:
    """Transport-neutral description of the Service Bus message for one envelope."""
    node = envelope["memberNode"]
    return {
        "body": json.dumps(envelope, sort_keys=True, ensure_ascii=False),
        "message_id": envelope["eventId"],
        "subject": envelope["eventType"],
        "correlation_id": envelope["correlationId"],
        "content_type": "application/json",
        "application_properties": {
            "schemaVersion": envelope["schemaVersion"],
            "bankNodeId": node["nodeId"],
            "institutionId": node["institutionId"],
            "evidenceState": envelope["evidenceState"],
            "memberNodeState": node["state"],
            "idempotencyKey": envelope["idempotencyKey"],
        },
    }


def servicebus_sender_factory():  # pragma: no cover - exercised against live Service Bus only
    from azure.identity import DefaultAzureCredential
    from azure.servicebus import ServiceBusClient, ServiceBusMessage

    def send(messages: list[dict[str, Any]]) -> None:
        credential = DefaultAzureCredential(exclude_interactive_browser_credential=True)
        with (
            ServiceBusClient(SB_FQDN, credential) as client,
            client.get_topic_sender(MEMBER_TOPIC) as sender,
        ):
            for m in messages:
                msg = ServiceBusMessage(
                    m["body"],
                    message_id=m["message_id"],
                    subject=m["subject"],
                    correlation_id=m["correlation_id"],
                    content_type=m["content_type"],
                )
                msg.application_properties = m["application_properties"]
                sender.send_messages(msg)

    return send


def require_publishable(result: BuildResult) -> None:
    if result.ambiguous_members:
        raise EnvelopeBuildError(
            "refusing to publish while pairing manifests are ambiguous: "
            + ", ".join(result.ambiguous_members)
        )


def publish(root: Path, result: BuildResult, send) -> dict[str, Any]:
    """Publish only current envelopes from unambiguous pairing sources."""
    require_publishable(result)
    problems = check(root, result)
    if problems:
        raise EnvelopeBuildError(
            f"refusing to publish out-of-sync envelopes: {problems}"
        )
    out_dir = root / OUT_DIR_REL
    index = json.loads((out_dir / "index.json").read_text(encoding="utf-8"))
    envelopes = [
        json.loads((out_dir / row["file"]).read_text(encoding="utf-8"))
        for row in index["members"]
    ]
    messages = [envelope_message(e) for e in envelopes]
    try:
        send(messages)
    except Exception as exc:
        raise EnvelopeBuildError(
            f"publish to {MEMBER_TOPIC} failed: {type(exc).__name__}: {exc}"
        ) from exc
    sent_at = (
        datetime.now(timezone.utc)
        .replace(microsecond=0)
        .isoformat()
        .replace("+00:00", "Z")
    )
    receipt = {
        "namespace": SB_NAMESPACE,
        "topic": MEMBER_TOPIC,
        "correlationId": result.correlation_id,
        "sentAtUtc": sent_at,
        "messageCount": len(messages),
        "deduplication": "messageId=eventId; topic requiresDuplicateDetection (PT10M window)",
        "messages": [
            {
                "messageId": m["message_id"],
                "bankNodeId": m["application_properties"]["bankNodeId"],
            }
            for m in messages
        ],
    }
    path = (
        root
        / PUBLISH_RECEIPTS_DIR_REL
        / f"{result.correlation_id}-{sent_at.replace(':', '')}.json"
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(render(receipt), encoding="utf-8", newline="\n")
    receipt["receiptRef"] = path.relative_to(root).as_posix()
    return receipt


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="verify committed envelopes; exit 1 on drift",
    )
    parser.add_argument(
        "--publish",
        action="store_true",
        help=f"publish in-sync envelopes to {SB_NAMESPACE}/{MEMBER_TOPIC} via DefaultAzureCredential",
    )
    parser.add_argument(
        "--environment",
        default="production",
        choices=["production", "staging", "development"],
    )
    parser.add_argument(
        "--as-of",
        help="ISO-8601 UTC instant for expiry checks and new eventTimeUtc (default: now)",
    )
    parser.add_argument("--root", default=str(ROOT), help=argparse.SUPPRESS)
    args = parser.parse_args(argv)

    root = Path(args.root).resolve()
    as_of = parse_utc(args.as_of) if args.as_of else datetime.now(timezone.utc)
    if as_of is None:
        log("HIGH", "invalid --as-of value", value=args.as_of)
        return 2

    try:
        result = plan(root, as_of, args.environment)
    except EnvelopeBuildError as exc:
        log(
            "HIGH",
            "USETTL envelope build failed",
            error={"code": "USETTL_ENVELOPE_BUILD", "message": str(exc)},
        )
        return 1

    if args.publish:
        try:
            require_publishable(result)
            receipt = publish(root, result, servicebus_sender_factory())
        except EnvelopeBuildError as exc:
            log(
                "HIGH",
                "USETTL envelope publish failed",
                result.correlation_id,
                topic="korenet-infrastructure-errors",
                error={"code": "USETTL_ENVELOPE_PUBLISH", "message": str(exc)},
            )
            return 1
        log(
            "INFO",
            "USETTL envelopes published",
            result.correlation_id,
            messages=receipt["messageCount"],
            receiptRef=receipt["receiptRef"],
        )
        return 0

    if args.check:
        problems = check(root, result)
        if problems:
            log(
                "MEDIUM",
                "USETTL envelopes out of sync",
                result.correlation_id,
                problems=problems,
            )
            return 1
        log(
            "INFO",
            "USETTL envelopes in sync",
            result.correlation_id,
            members=len(result.envelopes) - 1,
        )
        return 0

    changed = write(root, result)
    log(
        "INFO",
        "USETTL envelopes built",
        result.correlation_id,
        members=len(result.envelopes) - 1,
        changed=changed,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
