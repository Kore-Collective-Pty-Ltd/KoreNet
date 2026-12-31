"""Read-only, scoped check of an independently attested KSSCP export before and after binding."""

import argparse
import base64
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "services" / "usettl-control-plane"))
from control_plane import USETTLControlPlane  # noqa: E402

SECRET = "usettl-ksscp-member-registry"
SOURCE = "korenet"
TARGET = "korenet-copilot"
GATEWAY = "mcp-sovereign-gateway"
MOUNT = "/etc/usettl-members"
KEY = "members.json"


class Blocked(Exception):
    """Only static failure codes may cross this boundary."""


def fetch(context, namespace, kind, name):
    # Never log stdout/stderr. No list, mutation, shell, or ambient context fallback.
    try:
        result = subprocess.run(
            [
                "kubectl",
                "--context",
                context,
                "--namespace",
                namespace,
                "--request-timeout=15s",
                "get",
                kind,
                name,
                "-o",
                "json",
            ],
            check=True,
            capture_output=True,
            timeout=25,
        )
        obj = json.loads(result.stdout)
        meta = obj["metadata"]
        if meta["namespace"] != namespace or meta["name"] != name:
            raise Blocked("OBJECT_IDENTITY_MISMATCH")
        return obj
    except (OSError, subprocess.SubprocessError, ValueError, TypeError, KeyError):
        raise Blocked("READ_FAILED") from None


def unique_object(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise Blocked("DUPLICATE_JSON_FIELD")
    return obj


def validate_secret(obj, digest):
    try:
        raw = base64.b64decode(obj["data"][KEY], validate=True)
    except (KeyError, TypeError, ValueError):
        raise Blocked("MISSING_OR_INVALID_KEY") from None
    if hashlib.sha256(raw).hexdigest() != digest:
        raise Blocked("PUBLISHER_DIGEST_MISMATCH")
    try:
        snapshot = json.loads(
            raw.decode("utf-8"),
            object_pairs_hook=unique_object,
            parse_constant=reject_constant,
        )
        config = ROOT / "config" / "onboarding"
        pairings = json.loads(
            (config / "usettl-five-institution-prepared-pairings.v1.json").read_bytes()
        )
        terms = json.loads(
            (config / "usettl-control-plane-bank-terms.v1.json").read_bytes()
        )
        USETTLControlPlane(pairings, terms, snapshot)
        rows = snapshot["members"]
        if any(
            not row["name"].strip()
            or any(len(row[k].strip()) > 128 for k in ("institutionId", "pairingId"))
            for row in rows
        ):
            raise Blocked("INVALID_MEMBER")
        return {"rows": len(rows), "active": sum(r["status"] == "ACTIVE" for r in rows)}
    except (OSError, ValueError, TypeError, KeyError, RecursionError, OverflowError):
        raise Blocked("EXPORT_INVALID_OR_STALE") from None


def reject_constant(_):
    raise Blocked("NONFINITE_NUMBER")


def one(items, name):
    found = [item for item in items if item["name"] == name]
    if len(found) != 1:
        raise Blocked("BINDING_MISSING_OR_AMBIGUOUS")
    return found[0]


def validate_binding(obj):
    try:
        spec = obj["spec"]["template"]["spec"]
        container = one(spec["containers"], GATEWAY)
        env = one(container["env"], "NODE_DESK_USETTL_MEMBER_REGISTRY_PATH")
        mount = one(container["volumeMounts"], "ksscp-members")
        secret = one(spec["volumes"], "ksscp-members")["secret"]
        if (
            env.get("value") != MOUNT + "/" + KEY
            or mount.get("mountPath") != MOUNT
            or mount.get("readOnly") is not True
            or "subPath" in mount
            or "subPathExpr" in mount
            or secret.get("secretName") != SECRET
            or secret.get("optional", False) is not False
            or [(x["key"], x["path"]) for x in secret["items"]] != [(KEY, KEY)]
        ):
            raise Blocked("UNSAFE_BINDING")
    except (KeyError, TypeError, AttributeError):
        raise Blocked("BINDING_INVALID") from None


def verify(context, digest, check_binding):
    if (
        not context.strip()
        or context.startswith("-")
        or not re.fullmatch("[0-9a-f]{64}", digest)
    ):
        raise Blocked("CONTEXT_AND_ATTESTED_SHA256_REQUIRED")
    result = {}
    for namespace in (SOURCE, TARGET):
        try:
            result[namespace] = validate_secret(
                fetch(context, namespace, "secret", SECRET), digest
            )
        except Blocked as exc:
            result[namespace] = {"blocked": str(exc)}
    if check_binding:
        try:
            validate_binding(fetch(context, TARGET, "deployment", GATEWAY))
            result["deployment"] = {"binding": "MATCH"}
        except Blocked as exc:
            result["deployment"] = {"blocked": str(exc)}
    ok = all("blocked" not in item for item in result.values())
    return {
        "checks": result,
        "status": "MATCH" if ok else "BLOCKED",
        "bindingChecked": check_binding,
        "bankRuntimeVerified": False,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--context", required=True)
    parser.add_argument(
        "--publisher-sha256",
        required=True,
        help="Exact members.json digest from an independently authenticated publisher receipt",
    )
    parser.add_argument(
        "--check-binding",
        action="store_true",
        help="Also inspect the live Deployment spec",
    )
    args = parser.parse_args()
    try:
        report = verify(args.context, args.publisher_sha256, args.check_binding)
    except Blocked as exc:
        report = {"status": "BLOCKED", "reason": str(exc)}
    print(json.dumps(report, sort_keys=True))
    sys.exit(0 if report["status"] == "MATCH" else 1)
