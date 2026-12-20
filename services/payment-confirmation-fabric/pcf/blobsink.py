"""Append-only Azure Blob evidence sink — durable backing for the PCF
evidence vault, flight recorder and audit trail domains.

Design rules (mirroring the estate doctrine):
  * Append blobs only — the writer can never rewrite history; container-level
    immutability policy is a deployment concern, never relaxed here.
  * Never raise into payment-processing paths. Degradation is reported
    honestly via ``status()`` (``degraded``/``lastError``) and the caller
    decides; silent loss is the failure mode, not loud refusal.
  * Secrets come from the environment (Key Vault / Workload Identity
    injection is the deployment concern) and are never logged.

Configuration:
  PCF_BLOB_CONNECTION_STRING  — full connection string (simplest), or
  PCF_BLOB_ACCOUNT_URL        — e.g. https://<acct>.blob.core.windows.net/
                                with DefaultAzureCredential (workload identity)
  PCF_BLOB_CONTAINER          — default "pcf-evidence"
"""

from __future__ import annotations

import logging
import os
import threading
import time
from typing import Any, Dict, Optional

logger = logging.getLogger(__name__)

DEFAULT_CONTAINER = "pcf-evidence"


class BlobAppendSink:
    """Thread-safe append-only JSONL writer over Azure Append Blobs."""

    def __init__(self, container_client, container_name: str) -> None:
        self._container = container_client
        self.container_name = container_name
        self._lock = threading.RLock()
        self._degraded = False
        self._last_error = ""
        self._appends_ok = 0
        self._appends_failed = 0

    # ------------------------------------------------------------------ ctor
    @classmethod
    def from_env(
        cls, env: Optional[Dict[str, str]] = None
    ) -> Optional["BlobAppendSink"]:
        """Build a sink when configured; None otherwise (honest unconfigured)."""
        e = dict(os.environ if env is None else env)
        conn_str = (e.get("PCF_BLOB_CONNECTION_STRING") or "").strip()
        account_url = (e.get("PCF_BLOB_ACCOUNT_URL") or "").strip()
        if not conn_str and not account_url:
            return None
        container = (
            e.get("PCF_BLOB_CONTAINER") or DEFAULT_CONTAINER
        ).strip() or DEFAULT_CONTAINER
        try:
            from azure.storage.blob import BlobServiceClient
        except ImportError:
            logger.error("azure-storage-blob not installed — blob sink unavailable")
            sink = cls.__new__(cls)
            sink._container = None
            sink.container_name = container
            sink._lock = threading.RLock()
            sink._degraded = True
            sink._last_error = "ImportError:azure-storage-blob"
            sink._appends_ok = 0
            sink._appends_failed = 0
            return sink
        if conn_str:
            service = BlobServiceClient.from_connection_string(conn_str)
        else:
            from azure.identity import DefaultAzureCredential

            service = BlobServiceClient(
                account_url.rstrip("/") + "/", credential=DefaultAzureCredential()
            )
        container_client = service.get_container_client(container)
        try:
            container_client.create_container()
        except (
            Exception
        ) as exc:  # already exists or forbidden — append will surface real state
            if "ContainerAlreadyExists" not in str(exc):
                logger.warning(
                    "blob container ensure failed (will retry on append): %s",
                    type(exc).__name__,
                )
        return cls(container_client, container)

    # ------------------------------------------------------------------ write
    def append(self, blob_name: str, line: str) -> bool:
        """Append one JSONL line to an append blob. Never raises."""
        if self._container is None:
            return False
        payload = line if line.endswith("\n") else line + "\n"
        data = payload.encode("utf-8")
        attempts = 3
        for attempt in range(attempts):
            try:
                blob = self._container.get_blob_client(blob_name)
                try:
                    blob.create_append_blob()
                except Exception:
                    pass  # exists — the normal path
                blob.append_block(data)
                with self._lock:
                    self._appends_ok += 1
                    self._degraded = False
                    self._last_error = ""
                return True
            except Exception as exc:  # noqa: BLE001 — honest degradation below
                if attempt + 1 < attempts:
                    time.sleep(2**attempt)
                else:
                    with self._lock:
                        self._degraded = True
                        self._appends_failed += 1
                        # error type only — messages can carry account names/URLs
                        self._last_error = type(exc).__name__
                    logger.error(
                        "blob append failed for %s: %s", blob_name, type(exc).__name__
                    )
        return False

    # ------------------------------------------------------------------ state
    def status(self) -> Dict[str, Any]:
        with self._lock:
            return {
                "configured": True,
                "container": self.container_name,
                "degraded": self._degraded,
                "lastError": self._last_error,
                "appendsOk": self._appends_ok,
                "appendsFailed": self._appends_failed,
            }


_SHARED: Optional[BlobAppendSink] = None
_SHARED_LOCK = threading.RLock()
_SHARED_INIT = False


def shared_sink() -> Optional[BlobAppendSink]:
    """Process-wide sink instance built from env, created at most once."""
    global _SHARED, _SHARED_INIT
    with _SHARED_LOCK:
        if not _SHARED_INIT:
            _SHARED = BlobAppendSink.from_env()
            _SHARED_INIT = True
    return _SHARED
