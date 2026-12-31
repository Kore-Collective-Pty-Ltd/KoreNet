#!/usr/bin/env python3
"""Construct a fixed read-only registry count query and normalize its export.

An exported gateway envelope is unverified input. No networking, registry
writes, authentication, authorization or signature validation occur here.
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import UUID

import korefactory_nexus as nexus

IDS = tuple(f"{nexus.CAMPAIGN}-M{i:02}" for i in range(1, 11))
FIELDS = (
    "ProgramCount",
    "ProgramMissionCount",
    "ExactMissionCount",
    "RelatedDependencyCount",
    "RelatedWorkItemCount",
)
MAX_AGE = timedelta(minutes=5)
MAX_FUTURE_SKEW = timedelta(seconds=30)


def query(correlation_id: str) -> dict:
    """Use the discovered existing sql_query contract; never execute it."""
    nexus.require(isinstance(correlation_id, str), "correlation UUID required")
    nexus.require(
        str(UUID(correlation_id)) == correlation_id,
        "canonical correlation UUID required",
    )
    placeholders = ",".join("(?)" for _ in IDS)
    sql = f"""WITH TargetIds(MissionId) AS (
    SELECT v.MissionId FROM (VALUES {placeholders}) AS v(MissionId)
)
SELECT
    (SELECT COUNT_BIG(*) FROM missions.Programs WHERE ProgramId=?) AS ProgramCount,
    (SELECT COUNT_BIG(*) FROM missions.Missions
        WHERE ProgramId=?) AS ProgramMissionCount,
    (SELECT COUNT_BIG(*) FROM missions.Missions WHERE MissionId IN
        (SELECT MissionId FROM TargetIds)) AS ExactMissionCount,
    (SELECT COUNT_BIG(*) FROM missions.MissionDependencies WHERE MissionId IN
        (SELECT MissionId FROM TargetIds) OR DependsOnMissionId IN
        (SELECT MissionId FROM TargetIds)) AS RelatedDependencyCount,
    (SELECT COUNT_BIG(*) FROM prime.WorkItems WHERE MissionId IN
        (SELECT MissionId FROM TargetIds)) AS RelatedWorkItemCount"""
    return {
        "server": "sql",
        "toolName": "sql_query",
        "correlationId": correlation_id,
        "args": {
            "sql": sql,
            "params": [*IDS, nexus.CAMPAIGN, nexus.CAMPAIGN],
            "maxRows": 1,
            "correlationId": correlation_id,
        },
    }


def object_at(value: object, key: str) -> dict:
    nexus.require(isinstance(value, dict), "invalid response object")
    result = value.get(key)
    nexus.require(isinstance(result, dict), f"missing response object: {key}")
    return result


def parse_text_result(value: object) -> dict:
    nexus.require(isinstance(value, dict), "invalid tool result")
    nexus.require(value.get("isError", False) is False, "tool reported an error")
    blocks = value.get("content")
    nexus.require(
        isinstance(blocks, list)
        and len(blocks) == 1
        and isinstance(blocks[0], dict)
        and blocks[0].get("type") == "text"
        and isinstance(blocks[0].get("text"), str),
        "expected a single JSON text result",
    )
    nexus.require(len(blocks[0]["text"]) <= 64_000, "oversized result")
    return nexus.parse_json(blocks[0]["text"].encode())


def empty_snapshot(export: dict, correlation_id: str, now: datetime) -> dict:
    """Fail closed except for a complete, fresh, exact, all-zero count result.

    The envelope cannot independently prove the actual SQL, caller identity,
    authenticity or freshness. It remains a review-only operator export.
    A nonempty registry needs a separately authorized detailed read.
    """
    request = query(correlation_id)
    nexus.require(
        isinstance(now, datetime) and now.tzinfo is not None,
        "timezone-aware observation clock required",
    )
    outer = parse_text_result(export)
    provenance = object_at(outer, "provenance")
    nexus.require(
        provenance.get("sourceSystem") == "mcp-sql"
        and provenance.get("originClassification") == "LOCAL_IMPLEMENTATION"
        and provenance.get("policyDecision") == "DIRECT_FLEET_CALL"
        and provenance.get("verificationBasis")
        == "direct fleet-MCP tools/call sql_query"
        and provenance.get("authenticationMethod") == "entra-oauth"
        and nexus.nonblank(provenance.get("authenticatedPrincipal"), 2048)
        and provenance.get("fabricated") is False
        and provenance.get("correlationId") == correlation_id,
        "unexpected or uncorrelated source provenance",
    )
    stamp = provenance.get("timestampUtc")
    nexus.require(isinstance(stamp, str), "missing observation timestamp")
    timestamp = datetime.fromisoformat(stamp.replace("Z", "+00:00"))
    nexus.require(timestamp.tzinfo is not None, "timezone missing from observation")
    age = now - timestamp
    nexus.require(
        -MAX_FUTURE_SKEW <= age <= MAX_AGE, "stale or future-dated observation"
    )
    rpc = object_at(outer, "result")
    nexus.require(
        rpc.get("jsonrpc") == "2.0"
        and rpc.get("id") == correlation_id
        and "error" not in rpc,
        "unexpected or failed downstream RPC",
    )
    counts = parse_text_result(object_at(rpc, "result"))
    nexus.require(
        counts.get("correlationId") == correlation_id
        and counts.get("fields") == list(FIELDS)
        and type(counts.get("rowCount")) is int
        and counts["rowCount"] == 1
        and counts.get("truncated") is False,
        "incomplete or uncorrelated SQL count result",
    )
    rows = counts.get("rows")
    nexus.require(
        isinstance(rows, list)
        and len(rows) == 1
        and isinstance(rows[0], dict)
        and set(rows[0]) == set(FIELDS),
        "unexpected count row",
    )
    nexus.require(
        all(
            (type(rows[0][field]) is int and rows[0][field] == 0)
            or (type(rows[0][field]) is str and rows[0][field] == "0")
            for field in FIELDS
        ),
        "nonempty or invalid registry counts; detailed reconciliation required",
    )
    snapshot = {
        "program": None,
        "missions": dict.fromkeys(IDS),
        "programMissionIds": [],
    }
    evidence = {
        "kind": "FACTORY_EMPTY_REGISTRY_REVIEW_ONLY",
        "campaignId": nexus.CAMPAIGN,
        "correlationId": correlation_id,
        "observedAtUtc": timestamp.astimezone(timezone.utc).isoformat(),
        "counts": dict.fromkeys(FIELDS, 0),
        "expectedLocalRequestSha256": nexus.digest(request),
        "exportSha256": nexus.digest(export),
        "snapshotSha256": nexus.digest(snapshot),
        "snapshotTrust": "OPERATOR_EXPORT_UNVERIFIED",
        "submissionAuthorized": False,
        "snapshot": snapshot,
    }
    evidence["evidenceSha256"] = nexus.digest(evidence)
    return evidence


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--correlation-id", required=True)
    parser.add_argument("--export", type=Path, help="optional exported MCP tool result")
    args = parser.parse_args(argv)
    try:
        result = (
            empty_snapshot(
                nexus.parse_json(args.export.read_bytes()),
                args.correlation_id,
                datetime.now(timezone.utc),
            )
            if args.export
            else query(args.correlation_id)
        )
        print(json.dumps(result, indent=2, sort_keys=True))
        return 0
    except (nexus.InvalidInventory, OSError, ValueError, TypeError) as exc:
        print(f"Factory registry observation rejected: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
