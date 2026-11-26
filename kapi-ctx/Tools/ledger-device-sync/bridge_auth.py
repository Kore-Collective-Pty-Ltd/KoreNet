"""External-authentication quorum for the ledger device bridge."""

from __future__ import annotations

import json
import os
import subprocess
import tempfile
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any


ASSERTION_SCHEMA = "korenet-ledger-auth-assertion/v1"
POLICY_SCHEMA = "korenet-ledger-auth-policy/v1"
BUNDLE_SCHEMA = "korenet-ledger-auth-bundle/v1"


class AuthorizationError(RuntimeError):
    pass


@dataclass(frozen=True)
class AuthProvider:
    provider_id: str
    command: tuple[str, ...]
    timeout_seconds: int


@dataclass(frozen=True)
class AuthPolicy:
    device_id: str
    audience: str
    threshold: int
    max_assertion_age_seconds: int
    providers: tuple[AuthProvider, ...]


def _required_string(value: object, field: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise AuthorizationError(f"{field} must be a non-empty string")
    return value.strip()


def _parse_time(value: object, field: str) -> datetime:
    text = _required_string(value, field)
    try:
        parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError as exc:
        raise AuthorizationError(f"{field} must be an ISO-8601 timestamp") from exc
    if parsed.tzinfo is None:
        raise AuthorizationError(f"{field} must include a timezone")
    return parsed.astimezone(timezone.utc)


def load_auth_policy(path: Path) -> AuthPolicy:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise AuthorizationError(f"cannot read authentication policy: {exc}") from exc
    if not isinstance(value, dict) or value.get("schemaVersion") != POLICY_SCHEMA:
        raise AuthorizationError("unsupported authentication policy schema")
    device_id = _required_string(value.get("deviceId"), "deviceId")
    audience = _required_string(value.get("audience"), "audience")
    threshold = value.get("threshold")
    max_age = value.get("maxAssertionAgeSeconds", 120)
    providers_value = value.get("providers")
    if not isinstance(providers_value, list) or not providers_value:
        raise AuthorizationError("providers must be a non-empty array")
    if not isinstance(threshold, int) or threshold < 1 or threshold > len(providers_value):
        raise AuthorizationError("threshold must be between 1 and the provider count")
    if not isinstance(max_age, int) or max_age < 5 or max_age > 600:
        raise AuthorizationError("maxAssertionAgeSeconds must be between 5 and 600")

    providers: list[AuthProvider] = []
    provider_ids: set[str] = set()
    for provider_value in providers_value:
        if not isinstance(provider_value, dict):
            raise AuthorizationError("each provider must be an object")
        provider_id = _required_string(provider_value.get("id"), "provider.id")
        command = provider_value.get("command")
        timeout = provider_value.get("timeoutSeconds", 120)
        if provider_id in provider_ids:
            raise AuthorizationError(f"duplicate provider id: {provider_id}")
        if not isinstance(command, list) or not command or not all(
            isinstance(part, str) and part for part in command
        ):
            raise AuthorizationError(f"provider {provider_id} command must be a non-empty string array")
        if not isinstance(timeout, int) or timeout < 1 or timeout > 300:
            raise AuthorizationError(f"provider {provider_id} timeoutSeconds must be between 1 and 300")
        provider_ids.add(provider_id)
        providers.append(AuthProvider(provider_id, tuple(command), timeout))
    return AuthPolicy(device_id, audience, threshold, max_age, tuple(providers))


def _validate_assertion(
    value: object,
    provider: AuthProvider,
    policy: AuthPolicy,
    challenge: str,
    now: datetime,
) -> dict[str, Any]:
    if not isinstance(value, dict) or value.get("schemaVersion") != ASSERTION_SCHEMA:
        raise AuthorizationError(f"provider {provider.provider_id} returned an unsupported assertion schema")
    expected = {
        "providerId": provider.provider_id,
        "deviceId": policy.device_id,
        "audience": policy.audience,
        "challenge": challenge,
    }
    for field, expected_value in expected.items():
        if value.get(field) != expected_value:
            raise AuthorizationError(f"provider {provider.provider_id} assertion {field} mismatch")
    _required_string(value.get("subject"), "subject")
    _required_string(value.get("assuranceLevel"), "assuranceLevel")
    proof = value.get("proof")
    if not isinstance(proof, dict) or not proof:
        raise AuthorizationError(f"provider {provider.provider_id} assertion proof is missing")
    issued_at = _parse_time(value.get("issuedAt"), "issuedAt")
    expires_at = _parse_time(value.get("expiresAt"), "expiresAt")
    if issued_at > now + timedelta(seconds=30):
        raise AuthorizationError(f"provider {provider.provider_id} assertion is issued in the future")
    if now - issued_at > timedelta(seconds=policy.max_assertion_age_seconds):
        raise AuthorizationError(f"provider {provider.provider_id} assertion is stale")
    if expires_at <= now or expires_at <= issued_at:
        raise AuthorizationError(f"provider {provider.provider_id} assertion is expired")
    if expires_at - now > timedelta(seconds=policy.max_assertion_age_seconds):
        raise AuthorizationError(f"provider {provider.provider_id} assertion lifetime is too long")
    return value


def authorize(policy: AuthPolicy) -> dict[str, Any]:
    challenge = str(uuid.uuid4())
    assertions: list[dict[str, Any]] = []
    failures: list[str] = []
    for provider in policy.providers:
        argv = [
            *provider.command,
            "authenticate",
            "--challenge",
            challenge,
            "--device-id",
            policy.device_id,
            "--audience",
            policy.audience,
            "--format",
            ASSERTION_SCHEMA,
        ]
        try:
            result = subprocess.run(
                argv,
                capture_output=True,
                text=True,
                timeout=provider.timeout_seconds,
                check=False,
                shell=False,
            )
            if result.returncode:
                failures.append(f"{provider.provider_id}: authentication rejected")
                continue
            assertion = json.loads(result.stdout)
            assertions.append(
                _validate_assertion(
                    assertion,
                    provider,
                    policy,
                    challenge,
                    datetime.now(timezone.utc),
                )
            )
        except (OSError, subprocess.TimeoutExpired, json.JSONDecodeError, AuthorizationError) as exc:
            failures.append(f"{provider.provider_id}: {exc}")

    if len(assertions) < policy.threshold:
        detail = "; ".join(failures) if failures else "insufficient valid assertions"
        raise AuthorizationError(
            f"authentication quorum not met: {len(assertions)}/{policy.threshold}; {detail}"
        )
    now = datetime.now(timezone.utc)
    expires_at = min(_parse_time(assertion["expiresAt"], "expiresAt") for assertion in assertions)
    return {
        "schemaVersion": BUNDLE_SCHEMA,
        "bundleId": str(uuid.uuid4()),
        "deviceId": policy.device_id,
        "audience": policy.audience,
        "challenge": challenge,
        "threshold": policy.threshold,
        "providerCount": len(assertions),
        "issuedAt": now.isoformat().replace("+00:00", "Z"),
        "expiresAt": expires_at.isoformat().replace("+00:00", "Z"),
        "assertions": assertions,
    }


class AuthorizationBundleFile:
    def __init__(self, bundle: dict[str, Any]) -> None:
        self.bundle = bundle
        self.path: Path | None = None

    def __enter__(self) -> Path:
        descriptor, name = tempfile.mkstemp(prefix="korenet-ledger-auth-", suffix=".json")
        self.path = Path(name)
        try:
            os.fchmod(descriptor, 0o600)
            with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
                descriptor = -1
                json.dump(self.bundle, stream, separators=(",", ":"), sort_keys=True)
        except Exception:
            if descriptor >= 0:
                os.close(descriptor)
            self.path.unlink(missing_ok=True)
            raise
        return self.path

    def __exit__(self, exc_type: object, exc_value: object, traceback: object) -> None:
        if self.path is not None:
            self.path.unlink(missing_ok=True)