"""Strict HTTP adapters for Tier One read surfaces and BPM proposals."""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Any, Mapping
from urllib.parse import urljoin, urlparse

import requests
from azure.core.exceptions import ClientAuthenticationError
from azure.identity import CredentialUnavailableError, WorkloadIdentityCredential
from contracts import ACTION_BY_KEY, PANEL_BY_KEY


class AdapterError(RuntimeError):
    """Raised when an upstream contract cannot be satisfied."""


@dataclass(frozen=True)
class UpstreamResult:
    status: str
    panel: str
    source: str | None
    data: Any = None
    reason: str | None = None

    def as_dict(self) -> dict[str, Any]:
        result = {
            "status": self.status,
            "panel": self.panel,
            "source": self.source,
            "data": self.data,
        }
        if self.reason:
            result["reason"] = self.reason
        return result


def _configured_base(environment_variable: str) -> str:
    value = os.getenv(environment_variable, "").strip()
    if not value:
        raise AdapterError(f"{environment_variable}_NOT_CONFIGURED")
    parsed = urlparse(value)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise AdapterError(f"{environment_variable}_INVALID")
    allowed_hosts = {
        host.strip().lower()
        for host in os.getenv("TIER_ONE_ALLOWED_UPSTREAM_HOSTS", "").split(",")
        if host.strip()
    }
    if not parsed.hostname or parsed.hostname.lower() not in allowed_hosts:
        raise AdapterError(f"{environment_variable}_HOST_NOT_ALLOWED")
    return value.rstrip("/") + "/"


class TierOneUpstreamAdapter:
    def __init__(
        self,
        session: requests.Session | None = None,
        timeout_seconds: float = 5.0,
        credential: Any = None,
    ) -> None:
        self._session = session or requests.Session()
        self._timeout = timeout_seconds
        self._credential = credential

    def _read_headers(self, correlation_id: str) -> dict[str, str]:
        headers = {"X-Correlation-ID": correlation_id}
        scope = os.getenv("TIER_ONE_UPSTREAM_TOKEN_SCOPE", "").strip()
        if not scope:
            return headers
        if self._credential is None:
            # AZURE_CLIENT_ID is what the workload-identity webhook injects; the
            # TIER_ONE_ override only exists for pods federating another identity.
            client_id = (
                os.getenv("TIER_ONE_UPSTREAM_CLIENT_ID", "").strip()
                or os.getenv("AZURE_CLIENT_ID", "").strip()
            )
            tenant_id = os.getenv("AZURE_TENANT_ID", "").strip()
            token_file = os.getenv("AZURE_FEDERATED_TOKEN_FILE", "").strip()
            if not client_id or not tenant_id or not token_file:
                raise AdapterError("UPSTREAM_WORKLOAD_IDENTITY_NOT_CONFIGURED")
            self._credential = WorkloadIdentityCredential(
                client_id=client_id,
                tenant_id=tenant_id,
                token_file_path=token_file,
            )
        token = self._credential.get_token(scope)
        headers["Authorization"] = f"Bearer {token.token}"
        return headers

    def read_panel(self, panel_key: str, correlation_id: str) -> UpstreamResult:
        panel = PANEL_BY_KEY.get(panel_key)
        if panel is None:
            raise AdapterError("UNKNOWN_PANEL")
        try:
            base = _configured_base(panel.environment_variable)
            headers = self._read_headers(correlation_id)
        except AdapterError as error:
            return UpstreamResult(
                status="UNAVAILABLE",
                panel=panel_key,
                source=None,
                reason=str(error),
            )
        except (CredentialUnavailableError, ClientAuthenticationError, ValueError):
            return UpstreamResult(
                status="UNAVAILABLE",
                panel=panel_key,
                source=None,
                reason="UPSTREAM_AUTH_UNAVAILABLE",
            )
        source = urljoin(base, panel.path.lstrip("/"))
        try:
            response = self._session.get(
                source,
                headers=headers,
                timeout=self._timeout,
            )
            response.raise_for_status()
            payload = response.json()
        except (requests.RequestException, ValueError):
            return UpstreamResult(
                status="UNAVAILABLE",
                panel=panel_key,
                source=source,
                reason="UPSTREAM_READ_FAILED",
            )
        if panel_key.startswith("source-"):
            source_key = panel_key.removeprefix("source-")
            if not isinstance(payload, dict) or not isinstance(
                payload.get("dataSources"), list
            ):
                return UpstreamResult(
                    status="UNAVAILABLE",
                    panel=panel_key,
                    source=source,
                    reason="UPSTREAM_SOURCE_SCHEMA_INVALID",
                )
            matching = [
                item
                for item in payload["dataSources"]
                if isinstance(item, dict) and item.get("key") == source_key
            ]
            if len(matching) != 1:
                return UpstreamResult(
                    status="UNAVAILABLE",
                    panel=panel_key,
                    source=source,
                    reason="UPSTREAM_SOURCE_NOT_FOUND",
                )
            payload = matching[0]
        return UpstreamResult(
            status="AVAILABLE",
            panel=panel_key,
            source=source,
            data=payload,
        )

    def create_proposal(
        self,
        action_key: str,
        payload: Mapping[str, Any],
        correlation_id: str,
        actor: str,
    ) -> dict[str, Any]:
        action = ACTION_BY_KEY.get(action_key)
        if action is None:
            raise AdapterError("UNKNOWN_ACTION")
        if action.approval_mode != "BPM_APPROVAL":
            raise AdapterError("ACTION_NOT_BPM_GATED")
        base = _configured_base("TIER_ONE_BPM_URL")
        source = urljoin(base, "api/v1/proposals")
        envelope = {
            "action": action.key,
            "approvalMode": action.approval_mode,
            "financial": action.financial,
            "autonomous": action.autonomous,
            "correlationId": correlation_id,
            "requestedBy": actor,
            "payload": dict(payload),
        }
        try:
            response = self._session.post(
                source,
                json=envelope,
                headers={"X-Correlation-ID": correlation_id},
                timeout=self._timeout,
            )
            response.raise_for_status()
            result = response.json()
        except (requests.RequestException, ValueError) as error:
            raise AdapterError("BPM_PROPOSAL_FAILED") from error
        if not isinstance(result, dict) or not result.get("proposalId"):
            raise AdapterError("BPM_PROPOSAL_RESPONSE_INVALID")
        return {
            "status": "PENDING_APPROVAL",
            "proposalId": result["proposalId"],
            "action": action.key,
            "approvalMode": action.approval_mode,
            "correlationId": correlation_id,
            "executed": False,
        }
