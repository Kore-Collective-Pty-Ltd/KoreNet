#!/usr/bin/env python3
"""Verify an independent MQSGA release handoff; never certify or mutate production."""
import argparse
import hashlib
import json
import os
import re
import subprocess
from datetime import datetime, timedelta, timezone
from pathlib import Path

GATES = {
    "BUILD",
    "UNIT",
    "INTEGRATION",
    "SECURITY",
    "CRYPTO",
    "POLICY",
    "AUTHORIZATION",
    "RECONCILIATION",
    "FAILURE",
    "CHAOS",
    "RECOVERY",
    "SBOM",
    "CONTAINER_SCAN",
    "DEPLOYMENT",
    "POST_DEPLOYMENT",
    "AUDIT",
}
POST_ONLY = {"DEPLOYMENT", "POST_DEPLOYMENT"}
SHA = re.compile(r"[a-f0-9]{64}")
COMMIT = re.compile(r"[a-f0-9]{40}")
MAX_FILE = 64 * 1024 * 1024


def require(condition, message):
    if not condition:
        raise ValueError(message)


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, "duplicate JSON key")
        result[key] = value
    return result


def read_json(path):
    require(path.is_file() and path.stat().st_size <= MAX_FILE, "invalid JSON file")
    return json.loads(path.read_bytes(), object_pairs_hook=unique_object)


def fingerprint(key):
    der = subprocess.run(
        ["openssl", "pkey", "-pubin", "-in", str(key), "-outform", "DER"],
        check=True,
        capture_output=True,
    ).stdout
    return hashlib.sha256(der).hexdigest()


def signed_json(root, name, key):
    document = safe_file(root, name + ".json")
    signature = safe_file(root, name + ".sig")
    subprocess.run(
        [
            "openssl",
            "dgst",
            "-sha256",
            "-verify",
            str(key),
            "-signature",
            str(signature),
            str(document),
        ],
        check=True,
        capture_output=True,
    )
    return read_json(document)


def safe_file(root, relative):
    require(isinstance(relative, str) and relative, "invalid file path")
    path = root / relative
    require(not Path(relative).is_absolute(), "absolute path rejected")
    require(path.resolve().is_relative_to(root.resolve()), "path escapes package")
    require(path.is_file() and not path.is_symlink(), "missing or unsafe file")
    require(path.stat().st_size <= MAX_FILE, "evidence file too large")
    return path


def digest_file(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def instant(value):
    date = datetime.fromisoformat(value.replace("Z", "+00:00"))
    require(date.tzinfo is not None, "timestamp must have timezone")
    return date.astimezone(timezone.utc)


def validate_time(item, now):
    issued = instant(item["issued_at"])
    expires = instant(item["expires_at"])
    require(issued <= now < expires, "receipt expired or future-dated")
    require(
        expires - issued <= timedelta(days=7), "receipt lifetime exceeds seven days"
    )
    return issued


def indexed(rows, field):
    require(isinstance(rows, list), "expected list")
    result = {}
    for row in rows:
        key = row[field]
        require(
            isinstance(key, str) and key and key not in result, "duplicate/empty ID"
        )
        result[key] = row
    return result


def load_subjects(repo):
    base = repo / "config" / "supernodes"
    caps = read_json(base / "omega-capability-certification.v1.json")
    nodes = read_json(base / "certification-matrix.v1.json")
    cap_ids = set(indexed(caps["capabilities"], "catalogueId"))
    node_ids = set(indexed(nodes["nodes"], "id"))
    require(len(cap_ids) == 77 and len(node_ids) == 33, "canonical scope drift")
    require(not cap_ids & node_ids, "overlapping canonical IDs")
    return cap_ids | node_ids


def check_artifact(root, record):
    digest = record["sha256"]
    require(
        isinstance(digest, str) and SHA.fullmatch(digest), "invalid evidence digest"
    )
    path = safe_file(root, record["file"])
    require(path.stat().st_size > 0, "empty evidence artifact")
    require(digest_file(path) == digest, "evidence digest mismatch")
    ref = record["source_ref"]
    require(
        isinstance(ref, str) and ref.startswith("https://"), "source reference required"
    )


def validate_phase(
    root, package, scope, expected, phase, now, auditor, authority, key_id
):
    issued = validate_time(package, now)
    require(package["schema"] == "korenet.mqsga-independent-review/v1", "review schema")
    require(package["phase"] == phase, "wrong audit phase")
    require(package["release_id"] == scope["release_id"], "release ID mismatch")
    require(package["commit"] == scope["commit"], "commit mismatch")
    require(
        package["scope_sha256"] == digest_file(root / "scope.json"), "scope mismatch"
    )
    require(package["auditor_id"] == auditor, "unexpected auditor")
    require(package["auditor_key_sha256"] == key_id, "auditor key mismatch")
    require(auditor != authority, "auditor equals release authority")
    require(issued >= instant(scope["issued_at"]), "review predates scope")
    rows = indexed(package["subjects"], "subject_id")
    require(set(rows) == expected, "missing or extra subjects")
    receipts = set()
    for subject_id, row in rows.items():
        subject = scope["by_subject"][subject_id]
        require(
            row["image_digest"] == subject["image_digest"], "subject digest mismatch"
        )
        require(
            auditor not in subject["excluded_identities"], "auditor not independent"
        )
        require(row["open_findings"] == [], "unresolved findings")
        gates = indexed(row["gates"], "gate")
        require(set(gates) == GATES, "missing or extra audit gate")
        for gate, result in gates.items():
            if phase == "pre" and gate in POST_ONLY:
                require(
                    result["verdict"] == "NOT_RUN", "pre audit cannot claim deployment"
                )
                require(result["evidence"] == [], "post-only gate has pre evidence")
                continue
            require(result["verdict"] == "PASS", "gate not passed")
            require(
                isinstance(result["evidence"], list) and result["evidence"],
                "no evidence",
            )
            require(result["findings"] == [], "gate findings outstanding")
            for artifact in result["evidence"]:
                check_artifact(root, artifact)
        if phase == "post":
            require(
                row["runtime_digest"] == subject["image_digest"],
                "runtime digest mismatch",
            )
        # Canonical MQSGA audit references are claims signed by the auditor.
        # The workflow does not treat them as independently queried service state.
        audit = row["audit_record"]
        require(audit["persistence"] == "mssql:omega_mqsga", "non-durable audit claim")
        audit_id = audit["audit_id"]
        require(
            isinstance(audit_id, str) and audit_id.strip() and audit_id not in receipts,
            "missing or reused audit ID",
        )
        receipts.add(audit_id)
        check_artifact(root, audit["receipt"])
        require(audit["seal_verified"] is True, "auditor has not verified seal")
        require(
            audit["outcome"]
            == ("AuditIncomplete" if phase == "pre" else "ControlsVerified"),
            "audit outcome inconsistent with phase",
        )
    return receipts, issued


def verify(
    root, repo, release_commit, phase, release_key, auditor_key, authority, auditor
):
    now = datetime.now(timezone.utc)
    require(COMMIT.fullmatch(release_commit), "invalid commit")
    require(
        authority and auditor and authority != auditor,
        "distinct trusted identities required",
    )
    require(
        authority == authority.strip().casefold()
        and auditor == auditor.strip().casefold(),
        "trusted identities must be normalized",
    )
    authority_key_id, auditor_key_id = fingerprint(release_key), fingerprint(
        auditor_key
    )
    require(authority_key_id != auditor_key_id, "same signing key")
    expected = load_subjects(repo)
    scope = signed_json(root, "scope", release_key)
    validate_time(scope, now)
    require(scope["schema"] == "korenet.mqsga-release-scope/v1", "scope schema")
    require(scope["authority_id"] == authority, "unexpected release authority")
    require(scope["commit"] == release_commit, "scope commit mismatch")
    require(
        isinstance(scope["release_id"], str) and scope["release_id"],
        "missing release ID",
    )
    subjects = indexed(scope["subjects"], "subject_id")
    require(set(subjects) == expected, "scope does not cover canonical 77 + 33")
    for row in subjects.values():
        require(
            re.fullmatch(r"sha256:[a-f0-9]{64}", row["image_digest"]),
            "invalid image digest",
        )
        excluded = row["excluded_identities"]
        require(
            isinstance(excluded, list)
            and excluded
            and all(
                isinstance(x, str) and x and x == x.strip().casefold() for x in excluded
            ),
            "missing owner/implementer/signer exclusions",
        )
        require(auditor not in excluded, "auditor is excluded")
    scope["by_subject"] = subjects
    pre = signed_json(root, "pre", auditor_key)
    pre_ids, pre_time = validate_phase(
        root, pre, scope, expected, "pre", now, auditor, authority, auditor_key_id
    )
    if phase == "post":
        post = signed_json(root, "post", auditor_key)
        require(
            post["pre_sha256"] == digest_file(root / "pre.json"), "pre-review mismatch"
        )
        post_ids, post_time = validate_phase(
            root, post, scope, expected, "post", now, auditor, authority, auditor_key_id
        )
        require(
            post_time > pre_time and not post_ids & pre_ids, "invalid phase ordering"
        )
    return {
        "status": "SIGNED_HANDOFF_VALIDATED_NOT_CERTIFIED",
        "release_id": scope["release_id"],
        "commit": release_commit,
        "phase": phase,
        "subject_count": len(expected),
        "auditor_key_sha256": auditor_key_id,
        "scope_sha256": digest_file(root / "scope.json"),
        "pre_sha256": digest_file(root / "pre.json"),
        "post_sha256": digest_file(root / "post.json") if phase == "post" else None,
        "validated_at": now.isoformat(),
        "production_acceptance": "NOT_ASSERTED",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--package", type=Path, required=True)
    parser.add_argument("--repo", type=Path, default=Path("."))
    parser.add_argument("--commit", required=True)
    parser.add_argument("--phase", choices=("pre", "post"), required=True)
    parser.add_argument("--release-key", type=Path, required=True)
    parser.add_argument("--auditor-key", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.unlink(missing_ok=True)
    result = verify(
        args.package,
        args.repo,
        args.commit,
        args.phase,
        args.release_key,
        args.auditor_key,
        os.environ["MQSGA_RELEASE_AUTHORITY_ID"],
        os.environ["MQSGA_INDEPENDENT_AUDITOR_ID"],
    )
    args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
