#!/usr/bin/env python3
"""Sync decided KoreKYC cases into the korebank-kyc-register secret.

The KoreBank portal honours a KYC decision only when its register record binds
to the employee, carries at least one PASS government identity document, one
PASS verified residential address, every required additional check PASS, and a
complete decision receipt. This bridge translates decided KoreKYC cases into
exactly that contract. It never fabricates results: a document or address is
marked PASS only when the case holds the corresponding evidence and a reviewer
approved it.

Run by an operator whose Entra token carries Kyc.Reviewer on the KoreKYC API.
The record mapping lives in services/korekyc-register-sync/register_sync.py and
is shared with the event-driven listener so both paths emit identical records.
"""
from __future__ import annotations

import argparse
import base64
import json
import subprocess
import sys
import urllib.request
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "services" / "korekyc-register-sync"))
from register_sync import (  # noqa: E402
    DECIDED_STATES,
    migrate_register,
    normalize_case_view,
    register_record,
    stamp_metadata,
)

KOREKYC_API = "api://b8e04612-b9b0-4ea8-b3a0-ab11606bcf0b"
KOREKYC_ORIGIN = "https://onboarding.korenet.cloud"
REGISTER_SECRET = "korebank-kyc-register"
REGISTER_KEY = "kyc-register.json"


def run(cmd: list[str]) -> str:
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(f"{' '.join(cmd[:2])} failed: {result.stderr.strip()[:300]}")
    return result.stdout.strip()


def api_get(path: str, token: str, origin: str = KOREKYC_ORIGIN) -> dict | list:
    request = urllib.request.Request(
        f"{origin}{path}", headers={"Authorization": f"Bearer {token}", "Accept": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            return json.loads(response.read())
    except urllib.error.HTTPError as error:
        raise RuntimeError(f"GET {path} -> {error.code}: {error.read()[:200]!r}")


def graph_email(owner_id: str) -> str | None:
    try:
        body = json.loads(run([
            "az", "rest", "--method", "GET",
            "--uri", f"https://graph.microsoft.com/v1.0/users/{owner_id}",
            "--query", "{mail:mail,upn:userPrincipalName}", "-o", "json"]))
    except Exception:
        return None
    return body.get("mail") or body.get("upn")


def current_register() -> dict:
    raw = subprocess.run(
        ["kubectl", "get", "secret", REGISTER_SECRET, "-o", f"jsonpath={{.data.{REGISTER_KEY.replace('.', chr(92) + '.')}}}"],
        capture_output=True, text=True)
    if raw.returncode != 0 or not raw.stdout.strip():
        return {}
    return json.loads(base64.b64decode(raw.stdout))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--origin", default=KOREKYC_ORIGIN)
    parser.add_argument("--out", default="artifacts/korebank/kyc-register.korekyc.json")
    parser.add_argument("--apply", action="store_true", help="update the korebank-kyc-register secret")
    args = parser.parse_args()

    token = json.loads(run(["az", "account", "get-access-token", "--resource", KOREKYC_API]))["accessToken"]
    cases = api_get("/api/cases?review=true", token, args.origin)
    if not isinstance(cases, list):
        raise RuntimeError("unexpected /api/cases response")

    register = current_register()
    employees = register.setdefault("employees", {})
    migrated = migrate_register(register)
    if migrated:
        print(f"register migration v1.1.0: {migrated} record(s) normalised")
    merged, skipped = 0, 0
    for case in cases:
        if case.get("status") not in DECIDED_STATES:
            continue
        fields = normalize_case_view(case)
        email = (fields.get("email") or "").strip().lower()
        if not email:
            owner = fields.get("ownerId")
            if not owner:
                skipped += 1
                continue
            email = (graph_email(owner) or "").strip().lower()
        if not email:
            skipped += 1
            print(f"  skip case {fields['id']}: no email resolvable for owner")
            continue
        employees[email] = register_record(fields, email, employees.get(email, {}))
        merged += 1

    stamp_metadata(register, "Scripts/sync_korekyc_decisions.py", str(uuid.uuid4()))

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(register, indent=2), encoding="utf-8")
    approved = sum(1 for value in employees.values() if value.get("state") == "APPROVED")
    print(f"cases decided: {merged} merged, {skipped} skipped; register: {len(employees)} employees, {approved} APPROVED")

    if args.apply:
        result = subprocess.run(
            ["kubectl", "create", "secret", "generic", REGISTER_SECRET,
             f"--from-file={REGISTER_KEY}={out}", "--dry-run=client", "-o", "yaml"],
            capture_output=True, text=True, check=True)
        subprocess.run(["kubectl", "apply", "-f", "-"], input=result.stdout, text=True, check=True)
        print(f"{REGISTER_SECRET} updated")
    return 0


if __name__ == "__main__":
    sys.exit(main())
