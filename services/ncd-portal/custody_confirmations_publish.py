"""Publish verified custody confirmations for the NCD registry.

End-to-end, fail-closed: read the canonical instrument registry, ask the external
CSD which of those instruments it actually confirms, and publish only the
affirmative answers into the Secret the custody guard reads.

Anti-fabrication contract:
  * Confirmations come solely from the CSD lookup. This module never invents,
    defaults, or carries forward a reference.
  * Any configuration, auth, or transport failure aborts before publishing, so a
    stale-but-real confirmation set is never replaced by a partial one.
  * An empty result is a refusal to publish, not an empty publish. Publishing
    ``{}`` would leave the guard armed with no evidence and block every
    instrument; publishing nothing leaves the previous state intact.

Runs in-cluster under a ServiceAccount whose RBAC is scoped to this one Secret.
"""

from __future__ import annotations

import argparse
import base64
import json
import os
import sys
from typing import Any, Dict, Iterable, Mapping

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import urllib.error
import urllib.request

from custody_confirmation_requests import build_requests

try:
    from korenet_infrastructure.banking_rails.custody_confirmation_connector import (
        CustodyConfirmationError,
        build_custody_confirmations,
    )
except ImportError:  # pragma: no cover - import surface differs outside the image
    sys.path.insert(0, "/app")
    from korenet_infrastructure.banking_rails.custody_confirmation_connector import (
        CustodyConfirmationError,
        build_custody_confirmations,
    )

SECRET_NAME = "ncd-custody-confirmations"
SECRET_KEY = "confirmations.json"
_SA_DIR = "/var/run/secrets/kubernetes.io/serviceaccount"


class PublishError(RuntimeError):
    """Raised when publication cannot proceed safely (fail-closed)."""


def _fetch_snapshot(url: str, token: str) -> Any:
    headers = {"Accept": "application/json"}
    if token:
        headers["X-Portal-Migration-Token"] = token
    request = urllib.request.Request(url, headers=headers, method="GET")
    try:
        with urllib.request.urlopen(request, timeout=30) as response:  # noqa: S310
            return json.loads(response.read().decode("utf-8"))
    except (urllib.error.URLError, ValueError) as exc:
        raise PublishError(f"registry snapshot unavailable: {exc}") from exc


def _validate(confirmations: Mapping[str, Any]) -> None:
    unusable = [
        key
        for key, value in confirmations.items()
        if not (
            isinstance(value, dict)
            and str(value.get("reference", "")).strip()
            and str(value.get("source", "")).strip()
        )
    ]
    if unusable:
        raise PublishError(f"CSD returned unusable confirmations: {unusable[:5]}")


def _api_call(method: str, path: str, body: bytes | None, content_type: str) -> int:
    with open(f"{_SA_DIR}/token", encoding="utf-8") as handle:
        token = handle.read().strip()
    host = os.environ.get("KUBERNETES_SERVICE_HOST", "kubernetes.default.svc")
    port = os.environ.get("KUBERNETES_SERVICE_PORT", "443")
    request = urllib.request.Request(
        f"https://{host}:{port}{path}",
        data=body,
        method=method,
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/json",
            "Content-Type": content_type,
        },
    )
    import ssl

    context = ssl.create_default_context(cafile=f"{_SA_DIR}/ca.crt")
    try:
        with urllib.request.urlopen(
            request, timeout=30, context=context
        ) as response:  # noqa: S310
            return int(response.status)
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            return 404
        raise PublishError(
            f"kubernetes API {method} {path} failed: {exc.code} {exc.reason}"
        ) from exc
    except urllib.error.URLError as exc:
        raise PublishError(f"kubernetes API unreachable: {exc}") from exc


def publish(confirmations: Mapping[str, Any], namespace: str) -> str:
    payload = base64.b64encode(
        json.dumps(confirmations, indent=2, sort_keys=True).encode("utf-8")
    ).decode("ascii")
    base = f"/api/v1/namespaces/{namespace}/secrets"
    merge = json.dumps({"data": {SECRET_KEY: payload}}).encode("utf-8")
    status = _api_call(
        "PATCH", f"{base}/{SECRET_NAME}", merge, "application/merge-patch+json"
    )
    if status != 404:
        return "patched"
    created = json.dumps(
        {
            "apiVersion": "v1",
            "kind": "Secret",
            "metadata": {"name": SECRET_NAME, "namespace": namespace},
            "type": "Opaque",
            "data": {SECRET_KEY: payload},
        }
    ).encode("utf-8")
    _api_call("POST", base, created, "application/json")
    return "created"


def main(argv: Iterable[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="custody_confirmations_publish",
        description="Resolve and publish verified custody confirmations.",
    )
    parser.add_argument("--snapshot-url", required=True)
    parser.add_argument(
        "--namespace", default=os.environ.get("POD_NAMESPACE", "default")
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="resolve and report without writing the Secret",
    )
    args = parser.parse_args(list(argv) if argv is not None else None)

    try:
        snapshot = _fetch_snapshot(
            args.snapshot_url,
            os.environ.get("PORTAL_MIGRATION_INTERNAL_TOKEN", "").strip(),
        )
        requests, stats = build_requests(snapshot)
        if not requests:
            raise PublishError(f"no confirmable instruments in registry: {stats}")

        confirmations: Dict[str, Any] = build_custody_confirmations(requests)
        _validate(confirmations)
        if not confirmations:
            raise PublishError(
                "CSD confirmed none of the requested instruments - refusing to "
                "publish an empty set, which would arm the guard with no evidence"
            )

        action = "dry-run" if args.dry_run else publish(confirmations, args.namespace)
        print(
            json.dumps(
                {"action": action, "confirmed": len(confirmations), **stats}, indent=2
            )
        )
        return 0
    except (PublishError, CustodyConfirmationError) as exc:
        print(f"FAIL-CLOSED: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
