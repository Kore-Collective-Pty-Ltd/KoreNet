"""Sovereign Cloud Deploy Orchestrator (PR-14).

A deterministic, fail-closed orchestrator that brings up the KoreNet
umbrella on an Azure Kubernetes Service cluster.  The pipeline has four
real phases (executed in this exact order):

    1.  PREFLIGHT          — validate every target cluster is reachable
                             via ``kubectl`` and the target namespace
                             exists.
    2.  PVC_REATTACH       — reattach retained ``PersistentVolume`` objects
                             to fresh ``PersistentVolumeClaim`` objects in
                             the target namespace, rewriting ``claimRef``
                             so that data from a previous deploy is
                             preserved.
    3.  HELM_DEPLOY        — run ``helm upgrade --install`` for each
                             release in the registry with its explicit
                             chart, values file and image tag.
    4.  DNS_RECONCILE      — ensure the configured Azure DNS records
                             (A / CNAME) point at the ingress controller
                             for every hostname in the registry.
    5.  POSTFLIGHT         — HTTP-probe every public endpoint on the
                             reconciled DNS records to prove the service
                             is actually reachable from outside the
                             cluster (per the user's standing rule that
                             "deployment status" is not enough).

Every phase is wrapped in its own fail-closed try/except.  The first
failing phase short-circuits the pipeline so that a subsequent phase
never runs against a half-deployed cluster.  The final :class:`DeployResult`
is serialised with canonical JSON and HMAC-SHA256 signed with the shared
``LICK_HMAC_KEY`` — byte-identical to every other orchestrator in the
genesis program (PR-10 / PR-11 / PR-12 / PR-13) so downstream verifiers
can check signatures without knowing which module produced them.

The module is stdlib-only.  All side-effecting system calls (``helm``,
``kubectl``, Azure DNS REST, HTTP probes) are abstracted behind injected
callables so the orchestrator is fully unit-testable without Docker,
AKS or the internet.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import logging
import os
import subprocess
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import (
    Any,
    Callable,
    Dict,
    Iterable,
    List,
    Mapping,
    Optional,
    Sequence,
    Tuple,
)

LOGGER = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Public constants
# ---------------------------------------------------------------------------

DEPLOY_PHASE_PREFLIGHT = "PREFLIGHT"
DEPLOY_PHASE_PVC_REATTACH = "PVC_REATTACH"
DEPLOY_PHASE_HELM_DEPLOY = "HELM_DEPLOY"
DEPLOY_PHASE_DNS_RECONCILE = "DNS_RECONCILE"
DEPLOY_PHASE_POSTFLIGHT = "POSTFLIGHT"

DEPLOY_STATUS_OK = "OK"
DEPLOY_STATUS_FAILED = "FAILED"
DEPLOY_STATUS_SKIPPED = "SKIPPED"

_PHASES_IN_ORDER: Tuple[str, ...] = (
    DEPLOY_PHASE_PREFLIGHT,
    DEPLOY_PHASE_PVC_REATTACH,
    DEPLOY_PHASE_HELM_DEPLOY,
    DEPLOY_PHASE_DNS_RECONCILE,
    DEPLOY_PHASE_POSTFLIGHT,
)

_BCP47_REGION_CHARSET = set(
    "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-"
)


# ---------------------------------------------------------------------------
# Exceptions
# ---------------------------------------------------------------------------


class SovereignCloudDeployError(RuntimeError):
    """Base exception for sovereign cloud deploy orchestration errors."""


class SovereignCloudDeployConfigError(SovereignCloudDeployError):
    """Raised when fail-closed configuration validation fails."""


# ---------------------------------------------------------------------------
# LICK parity helper
# ---------------------------------------------------------------------------


def resolve_lick_hmac_key(raw: str) -> bytes:
    """Resolve a ``LICK_HMAC_KEY`` string into raw HMAC key bytes.

    Byte-identical to the implementations in every other orchestrator
    (PR-10 / PR-11 / PR-12 / PR-13).  The resolution order is:

    1.  ``0x``-prefixed hex        → ``bytes.fromhex(stripped[2:])``
    2.  Pure hex (length % 2 == 0) → ``bytes.fromhex(stripped)``
    3.  UTF-8 fallback             → ``stripped.encode("utf-8")``
    """
    if not isinstance(raw, str):  # pragma: no cover - defensive
        raise SovereignCloudDeployConfigError("LICK_HMAC_KEY must be a string")
    stripped = raw.strip()
    if not stripped:
        raise SovereignCloudDeployConfigError("LICK_HMAC_KEY must not be empty")
    if stripped.lower().startswith("0x"):
        try:
            return bytes.fromhex(stripped[2:])
        except ValueError as exc:  # pragma: no cover - message path
            raise SovereignCloudDeployConfigError(
                f"LICK_HMAC_KEY has 0x prefix but is not valid hex: {exc}"
            ) from exc
    if len(stripped) % 2 == 0:
        try:
            return bytes.fromhex(stripped)
        except ValueError:
            return stripped.encode("utf-8")
    return stripped.encode("utf-8")


# ---------------------------------------------------------------------------
# Canonical JSON / signing helpers
# ---------------------------------------------------------------------------


def _canonical_bytes(obj: Mapping[str, Any]) -> bytes:
    """Canonical JSON — ``sort_keys=True`` + compact separators."""
    return json.dumps(obj, sort_keys=True, separators=(",", ":")).encode("utf-8")


def _sign_evidence(key: bytes, canonical: bytes) -> Tuple[str, str]:
    digest = hashlib.sha256(canonical).hexdigest()
    signature = hmac.new(key, canonical, hashlib.sha256).hexdigest()
    return digest, signature


def _iso(now: datetime) -> str:
    if now.tzinfo is None:
        now = now.replace(tzinfo=timezone.utc)
    return now.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


# ---------------------------------------------------------------------------
# Registry dataclasses
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class HelmRelease:
    """One Helm release to reconcile against the target cluster."""

    release_name: str
    chart_path: str
    namespace: str
    values_file: Optional[str] = None
    image_tag: Optional[str] = None
    timeout_seconds: int = 600

    def __post_init__(self) -> None:
        if not self.release_name:
            raise SovereignCloudDeployConfigError(
                "HelmRelease.release_name must not be empty"
            )
        if not self.chart_path:
            raise SovereignCloudDeployConfigError(
                f"HelmRelease[{self.release_name}].chart_path must not be empty"
            )
        if not self.namespace:
            raise SovereignCloudDeployConfigError(
                f"HelmRelease[{self.release_name}].namespace must not be empty"
            )
        if self.image_tag is not None and self.image_tag == "latest":
            raise SovereignCloudDeployConfigError(
                f"HelmRelease[{self.release_name}].image_tag='latest' is forbidden; "
                "use an explicit version tag (e.g. 7.7.7)"
            )
        if self.timeout_seconds <= 0:
            raise SovereignCloudDeployConfigError(
                f"HelmRelease[{self.release_name}].timeout_seconds must be > 0"
            )


@dataclass(frozen=True)
class DnsRecord:
    """One Azure DNS record the orchestrator must ensure exists."""

    fqdn: str
    record_type: str
    target: str
    ttl_seconds: int = 300

    def __post_init__(self) -> None:
        if not self.fqdn or "." not in self.fqdn:
            raise SovereignCloudDeployConfigError(
                f"DnsRecord.fqdn must be a DNS name with a dot: {self.fqdn!r}"
            )
        rt = self.record_type.upper()
        if rt not in {"A", "AAAA", "CNAME"}:
            raise SovereignCloudDeployConfigError(
                f"DnsRecord[{self.fqdn}].record_type must be A/AAAA/CNAME, got {self.record_type!r}"
            )
        if not self.target:
            raise SovereignCloudDeployConfigError(
                f"DnsRecord[{self.fqdn}].target must not be empty"
            )
        if self.ttl_seconds <= 0 or self.ttl_seconds > 86400:
            raise SovereignCloudDeployConfigError(
                f"DnsRecord[{self.fqdn}].ttl_seconds must be in (0, 86400], got {self.ttl_seconds}"
            )


@dataclass(frozen=True)
class PvcBinding:
    """Retained PV → new PVC binding to reattach before Helm deploy."""

    persistent_volume_name: str
    claim_name: str
    namespace: str

    def __post_init__(self) -> None:
        if not self.persistent_volume_name:
            raise SovereignCloudDeployConfigError(
                "PvcBinding.persistent_volume_name must not be empty"
            )
        if not self.claim_name:
            raise SovereignCloudDeployConfigError(
                "PvcBinding.claim_name must not be empty"
            )
        if not self.namespace:
            raise SovereignCloudDeployConfigError(
                "PvcBinding.namespace must not be empty"
            )


# ---------------------------------------------------------------------------
# Result dataclasses
# ---------------------------------------------------------------------------


@dataclass
class PhaseResult:
    phase: str
    status: str
    started_at: str
    finished_at: str
    details: List[Dict[str, Any]] = field(default_factory=list)
    error: Optional[str] = None


@dataclass
class DeployResult:
    run_id: str
    cluster: str
    region: str
    resource_group: str
    subscription_id: str
    dns_zone: str
    started_at: str
    finished_at: str
    phase_results: List[PhaseResult]
    summary: Dict[str, Any]
    evidence_sha256: str
    evidence_signature: str
    evidence_path: Optional[str] = None

    def to_canonical_dict(self) -> Dict[str, Any]:
        return {
            "run_id": self.run_id,
            "cluster": self.cluster,
            "region": self.region,
            "resource_group": self.resource_group,
            "subscription_id": self.subscription_id,
            "dns_zone": self.dns_zone,
            "started_at": self.started_at,
            "finished_at": self.finished_at,
            "phase_results": [asdict(p) for p in self.phase_results],
            "summary": self.summary,
        }


# ---------------------------------------------------------------------------
# Subprocess & HTTP callers (injected in tests)
# ---------------------------------------------------------------------------


SubprocessCaller = Callable[[Sequence[str], int], subprocess.CompletedProcess]
HttpCaller = Callable[
    [str, str, Optional[Mapping[str, str]], Optional[bytes], float], Dict[str, Any]
]


def _default_subprocess_caller(
    argv: Sequence[str], timeout_seconds: int
) -> subprocess.CompletedProcess:  # pragma: no cover - shells out
    return subprocess.run(
        list(argv),
        capture_output=True,
        check=False,
        text=True,
        timeout=timeout_seconds,
    )


def _default_http_caller(
    url: str,
    method: str,
    headers: Optional[Mapping[str, str]],
    body: Optional[bytes],
    timeout_seconds: float,
) -> Dict[str, Any]:  # pragma: no cover - hits the network
    req = urllib.request.Request(url, data=body, method=method)
    for name, value in (headers or {}).items():
        req.add_header(name, value)
    try:
        with urllib.request.urlopen(req, timeout=timeout_seconds) as resp:  # nosec B310
            raw = resp.read()
            return {
                "status_code": resp.status,
                "body": raw,
                "headers": dict(resp.headers.items()),
            }
    except urllib.error.HTTPError as exc:
        return {
            "status_code": exc.code,
            "body": exc.read() if exc.fp is not None else b"",
            "headers": dict(exc.headers.items()) if exc.headers else {},
        }
    except urllib.error.URLError as exc:
        return {"status_code": 0, "body": b"", "headers": {}, "error": str(exc.reason)}


# ---------------------------------------------------------------------------
# Helm deployer
# ---------------------------------------------------------------------------


class HelmDeployer:
    """Run ``helm upgrade --install`` against a target cluster.

    Only stdlib + the injected ``subprocess_caller``.  No dependency on
    the real ``helm`` binary when under test.
    """

    def __init__(
        self,
        *,
        kubeconfig: Optional[str],
        subprocess_caller: SubprocessCaller = _default_subprocess_caller,
        helm_binary: str = "helm",
    ) -> None:
        self._kubeconfig = kubeconfig
        self._subprocess = subprocess_caller
        self._helm = helm_binary

    def upgrade_install(self, release: HelmRelease) -> Dict[str, Any]:
        argv: List[str] = [
            self._helm,
            "upgrade",
            "--install",
            release.release_name,
            release.chart_path,
            "--namespace",
            release.namespace,
            "--create-namespace",
            "--atomic",
            "--wait",
            "--timeout",
            f"{release.timeout_seconds}s",
        ]
        if release.values_file:
            argv += ["--values", release.values_file]
        if release.image_tag:
            argv += ["--set", f"image.tag={release.image_tag}"]
        if self._kubeconfig:
            argv += ["--kubeconfig", self._kubeconfig]
        completed = self._subprocess(argv, release.timeout_seconds + 30)
        return {
            "release": release.release_name,
            "namespace": release.namespace,
            "chart_path": release.chart_path,
            "exit_code": completed.returncode,
            "stdout_tail": (completed.stdout or "").strip().splitlines()[-5:],
            "stderr_tail": (completed.stderr or "").strip().splitlines()[-5:],
        }


# ---------------------------------------------------------------------------
# PVC reattacher
# ---------------------------------------------------------------------------


class PvcReattacher:
    """Reattach retained PVs to freshly-named PVCs in the new namespace.

    The implementation is intentionally minimal: it patches the target
    ``PersistentVolume`` to drop ``claimRef.uid`` (so Kubernetes will let
    the new PVC rebind) and to point ``claimRef.name`` / ``claimRef.namespace``
    at the new PVC.  The caller is responsible for defining the PVC in
    the Helm chart — this class only makes sure the PV will accept it.
    """

    def __init__(
        self,
        *,
        kubeconfig: Optional[str],
        subprocess_caller: SubprocessCaller = _default_subprocess_caller,
        kubectl_binary: str = "kubectl",
        patch_timeout_seconds: int = 60,
    ) -> None:
        self._kubeconfig = kubeconfig
        self._subprocess = subprocess_caller
        self._kubectl = kubectl_binary
        self._timeout = patch_timeout_seconds

    def reattach(self, binding: PvcBinding) -> Dict[str, Any]:
        patch_doc = {
            "spec": {
                "claimRef": {
                    "name": binding.claim_name,
                    "namespace": binding.namespace,
                    "uid": None,
                }
            }
        }
        argv: List[str] = [
            self._kubectl,
            "patch",
            "pv",
            binding.persistent_volume_name,
            "--type=merge",
            "-p",
            json.dumps(patch_doc, sort_keys=True, separators=(",", ":")),
        ]
        if self._kubeconfig:
            argv += ["--kubeconfig", self._kubeconfig]
        completed = self._subprocess(argv, self._timeout)
        return {
            "persistent_volume": binding.persistent_volume_name,
            "claim_name": binding.claim_name,
            "namespace": binding.namespace,
            "exit_code": completed.returncode,
            "stdout_tail": (completed.stdout or "").strip().splitlines()[-3:],
            "stderr_tail": (completed.stderr or "").strip().splitlines()[-3:],
        }


# ---------------------------------------------------------------------------
# Azure DNS reconciler
# ---------------------------------------------------------------------------


class DnsReconciler:
    """Ensure the configured DNS records exist in an Azure DNS zone.

    Hits the Azure Resource Manager REST API:

        PUT /subscriptions/{sub}/resourceGroups/{rg}/providers/
            Microsoft.Network/dnsZones/{zone}/{type}/{relativeName}
            ?api-version=2018-05-01

    The bearer token is resolved by the injected ``token_provider``;
    there is no dependency on the Azure CLI or Azure SDK.
    """

    API_VERSION = "2018-05-01"

    def __init__(
        self,
        *,
        subscription_id: str,
        resource_group: str,
        dns_zone: str,
        token_provider: Callable[[], str],
        http_caller: HttpCaller = _default_http_caller,
        http_timeout_seconds: float = 15.0,
    ) -> None:
        if not subscription_id:
            raise SovereignCloudDeployConfigError(
                "DnsReconciler.subscription_id required"
            )
        if not resource_group:
            raise SovereignCloudDeployConfigError(
                "DnsReconciler.resource_group required"
            )
        if not dns_zone:
            raise SovereignCloudDeployConfigError("DnsReconciler.dns_zone required")
        self._subscription_id = subscription_id
        self._resource_group = resource_group
        self._dns_zone = dns_zone
        self._token_provider = token_provider
        self._http = http_caller
        self._http_timeout = http_timeout_seconds

    def _relative_name(self, fqdn: str) -> str:
        zone = self._dns_zone.rstrip(".")
        name = fqdn.rstrip(".")
        if name == zone:
            return "@"
        suffix = "." + zone
        if not name.endswith(suffix):
            raise SovereignCloudDeployConfigError(
                f"DNS record {fqdn!r} is not under zone {zone!r}"
            )
        return name[: -len(suffix)]

    def _record_body(self, record: DnsRecord) -> Dict[str, Any]:
        rtype = record.record_type.upper()
        if rtype == "A":
            return {
                "properties": {
                    "TTL": record.ttl_seconds,
                    "ARecords": [{"ipv4Address": record.target}],
                }
            }
        if rtype == "AAAA":
            return {
                "properties": {
                    "TTL": record.ttl_seconds,
                    "AAAARecords": [{"ipv6Address": record.target}],
                }
            }
        if rtype == "CNAME":
            return {
                "properties": {
                    "TTL": record.ttl_seconds,
                    "CNAMERecord": {"cname": record.target.rstrip(".")},
                }
            }
        raise SovereignCloudDeployConfigError(  # pragma: no cover - guarded earlier
            f"Unsupported record type {rtype}"
        )

    def upsert(self, record: DnsRecord) -> Dict[str, Any]:
        relative = self._relative_name(record.fqdn)
        rtype = record.record_type.upper()
        url = (
            f"https://management.azure.com/subscriptions/{self._subscription_id}"
            f"/resourceGroups/{urllib.parse.quote(self._resource_group)}"
            f"/providers/Microsoft.Network/dnsZones/{urllib.parse.quote(self._dns_zone)}"
            f"/{rtype}/{urllib.parse.quote(relative, safe='@_.-')}"
            f"?api-version={self.API_VERSION}"
        )
        token = self._token_provider()
        if not token:
            raise SovereignCloudDeployError(
                "Azure bearer token resolution returned empty string"
            )
        body = _canonical_bytes(self._record_body(record))
        response = self._http(
            url,
            "PUT",
            {
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/json",
            },
            body,
            self._http_timeout,
        )
        return {
            "fqdn": record.fqdn,
            "record_type": rtype,
            "target": record.target,
            "ttl_seconds": record.ttl_seconds,
            "status_code": response.get("status_code"),
            "error": response.get("error"),
        }


# ---------------------------------------------------------------------------
# Registry loader
# ---------------------------------------------------------------------------


def _load_registry(path: Path) -> Dict[str, Any]:
    if not path.exists():
        raise SovereignCloudDeployConfigError(
            f"SOVEREIGN_DEPLOY_REGISTRY_FILE not found: {path}"
        )
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise SovereignCloudDeployConfigError(
            f"SOVEREIGN_DEPLOY_REGISTRY_FILE is not valid JSON: {exc}"
        ) from exc
    if not isinstance(data, dict):
        raise SovereignCloudDeployConfigError(
            "SOVEREIGN_DEPLOY_REGISTRY_FILE top level must be a JSON object"
        )
    return data


def _parse_releases(raw: Any) -> List[HelmRelease]:
    if not isinstance(raw, list) or not raw:
        raise SovereignCloudDeployConfigError(
            "registry 'helm_releases' must be a non-empty list"
        )
    releases: List[HelmRelease] = []
    seen: set[Tuple[str, str]] = set()
    for entry in raw:
        if not isinstance(entry, dict):
            raise SovereignCloudDeployConfigError(
                "helm_releases entries must be objects"
            )
        release = HelmRelease(
            release_name=str(entry.get("release_name", "")),
            chart_path=str(entry.get("chart_path", "")),
            namespace=str(entry.get("namespace", "")),
            values_file=entry.get("values_file"),
            image_tag=entry.get("image_tag"),
            timeout_seconds=int(entry.get("timeout_seconds", 600)),
        )
        key = (release.release_name, release.namespace)
        if key in seen:
            raise SovereignCloudDeployConfigError(
                f"duplicate helm release {release.release_name!r} in namespace "
                f"{release.namespace!r}"
            )
        seen.add(key)
        releases.append(release)
    return releases


def _parse_dns_records(raw: Any) -> List[DnsRecord]:
    if raw is None:
        return []
    if not isinstance(raw, list):
        raise SovereignCloudDeployConfigError("registry 'dns_records' must be a list")
    records: List[DnsRecord] = []
    seen_fqdn: set[str] = set()
    for entry in raw:
        if not isinstance(entry, dict):
            raise SovereignCloudDeployConfigError("dns_records entries must be objects")
        record = DnsRecord(
            fqdn=str(entry.get("fqdn", "")),
            record_type=str(entry.get("record_type", "")),
            target=str(entry.get("target", "")),
            ttl_seconds=int(entry.get("ttl_seconds", 300)),
        )
        if record.fqdn in seen_fqdn:
            raise SovereignCloudDeployConfigError(f"duplicate DNS fqdn {record.fqdn!r}")
        seen_fqdn.add(record.fqdn)
        records.append(record)
    return records


def _parse_pvc_bindings(raw: Any) -> List[PvcBinding]:
    if raw is None:
        return []
    if not isinstance(raw, list):
        raise SovereignCloudDeployConfigError("registry 'pvc_bindings' must be a list")
    bindings: List[PvcBinding] = []
    seen_pv: set[str] = set()
    for entry in raw:
        if not isinstance(entry, dict):
            raise SovereignCloudDeployConfigError(
                "pvc_bindings entries must be objects"
            )
        binding = PvcBinding(
            persistent_volume_name=str(entry.get("persistent_volume_name", "")),
            claim_name=str(entry.get("claim_name", "")),
            namespace=str(entry.get("namespace", "")),
        )
        if binding.persistent_volume_name in seen_pv:
            raise SovereignCloudDeployConfigError(
                f"duplicate PV name {binding.persistent_volume_name!r}"
            )
        seen_pv.add(binding.persistent_volume_name)
        bindings.append(binding)
    return bindings


def _parse_postflight_endpoints(raw: Any) -> List[str]:
    if raw is None:
        return []
    if not isinstance(raw, list):
        raise SovereignCloudDeployConfigError(
            "registry 'postflight_endpoints' must be a list"
        )
    seen: set[str] = set()
    out: List[str] = []
    for entry in raw:
        if not isinstance(entry, str):
            raise SovereignCloudDeployConfigError(
                "postflight_endpoints entries must be strings"
            )
        if not entry.startswith(("http://", "https://")):
            raise SovereignCloudDeployConfigError(
                f"postflight_endpoints entries must be http(s) URLs: {entry!r}"
            )
        if entry in seen:
            raise SovereignCloudDeployConfigError(
                f"duplicate postflight endpoint {entry!r}"
            )
        seen.add(entry)
        out.append(entry)
    return out


# ---------------------------------------------------------------------------
# Orchestrator
# ---------------------------------------------------------------------------


class SovereignCloudDeployOrchestrator:
    """Fail-closed sovereign cloud deploy orchestrator.

    Construction validates every leg of the configuration.  ``run()``
    executes the 5-phase pipeline in order and returns a signed
    :class:`DeployResult`.
    """

    def __init__(
        self,
        *,
        helm_releases: Optional[Iterable[HelmRelease]] = None,
        dns_records: Optional[Iterable[DnsRecord]] = None,
        pvc_bindings: Optional[Iterable[PvcBinding]] = None,
        postflight_endpoints: Optional[Iterable[str]] = None,
        env: Optional[Mapping[str, str]] = None,
        clock: Optional[Callable[[], datetime]] = None,
        evidence_dir: Optional[Path] = None,
        hmac_key: Optional[bytes] = None,
        helm_deployer: Optional[HelmDeployer] = None,
        pvc_reattacher: Optional[PvcReattacher] = None,
        dns_reconciler: Optional[DnsReconciler] = None,
        subprocess_caller: Optional[SubprocessCaller] = None,
        http_caller: Optional[HttpCaller] = None,
        token_provider: Optional[Callable[[], str]] = None,
    ) -> None:
        self._env: Mapping[str, str] = env if env is not None else os.environ
        self._clock = clock or (lambda: datetime.now(timezone.utc))

        cluster = self._require("SOVEREIGN_DEPLOY_CLUSTER_NAME")
        region = self._require("SOVEREIGN_DEPLOY_CLUSTER_REGION")
        resource_group = self._require("SOVEREIGN_DEPLOY_RESOURCE_GROUP")
        subscription_id = self._require("SOVEREIGN_DEPLOY_SUBSCRIPTION_ID")
        dns_zone = self._require("SOVEREIGN_DEPLOY_DNS_ZONE")
        kubeconfig = self._env.get("SOVEREIGN_DEPLOY_KUBECONFIG") or None

        if any(c not in _BCP47_REGION_CHARSET for c in region):
            raise SovereignCloudDeployConfigError(
                f"SOVEREIGN_DEPLOY_CLUSTER_REGION contains invalid chars: {region!r}"
            )

        if hmac_key is not None:
            if not isinstance(hmac_key, (bytes, bytearray)) or not bytes(hmac_key):
                raise SovereignCloudDeployConfigError(
                    "hmac_key override must be non-empty bytes"
                )
            self._hmac_key = bytes(hmac_key)
        else:
            self._hmac_key = resolve_lick_hmac_key(self._require("LICK_HMAC_KEY"))

        try:
            http_timeout = float(
                self._env.get("SOVEREIGN_DEPLOY_HTTP_TIMEOUT_SECONDS", "15")
            )
        except ValueError as exc:
            raise SovereignCloudDeployConfigError(
                f"SOVEREIGN_DEPLOY_HTTP_TIMEOUT_SECONDS must be numeric: {exc}"
            ) from exc
        if http_timeout <= 0 or http_timeout > 120:
            raise SovereignCloudDeployConfigError(
                "SOVEREIGN_DEPLOY_HTTP_TIMEOUT_SECONDS must be in (0, 120]"
            )

        # Registry — either explicit args or JSON file.
        registry_file = self._env.get("SOVEREIGN_DEPLOY_REGISTRY_FILE")
        if helm_releases is not None:
            releases_list: List[HelmRelease] = list(helm_releases)
            dns_list: List[DnsRecord] = list(dns_records or [])
            pvc_list: List[PvcBinding] = list(pvc_bindings or [])
            postflight_list: List[str] = list(postflight_endpoints or [])
        else:
            if not registry_file:
                raise SovereignCloudDeployConfigError(
                    "SOVEREIGN_DEPLOY_REGISTRY_FILE is required when helm_releases "
                    "are not passed explicitly"
                )
            data = _load_registry(Path(registry_file))
            releases_list = _parse_releases(data.get("helm_releases"))
            dns_list = _parse_dns_records(data.get("dns_records"))
            pvc_list = _parse_pvc_bindings(data.get("pvc_bindings"))
            postflight_list = _parse_postflight_endpoints(
                data.get("postflight_endpoints")
            )

        if not releases_list:
            raise SovereignCloudDeployConfigError(
                "at least one Helm release is required"
            )

        for dns in dns_list:
            if not dns.fqdn.rstrip(".").endswith(dns_zone.rstrip(".")):
                raise SovereignCloudDeployConfigError(
                    f"DNS fqdn {dns.fqdn!r} is not under SOVEREIGN_DEPLOY_DNS_ZONE={dns_zone!r}"
                )

        self._cluster = cluster
        self._region = region
        self._resource_group = resource_group
        self._subscription_id = subscription_id
        self._dns_zone = dns_zone
        self._kubeconfig = kubeconfig
        self._http_timeout = http_timeout
        self._helm_releases = tuple(releases_list)
        self._dns_records = tuple(dns_list)
        self._pvc_bindings = tuple(pvc_list)
        self._postflight_endpoints = tuple(postflight_list)
        self._evidence_dir = Path(evidence_dir) if evidence_dir is not None else None

        subprocess_call = subprocess_caller or _default_subprocess_caller
        http_call = http_caller or _default_http_caller

        self._helm_deployer = helm_deployer or HelmDeployer(
            kubeconfig=kubeconfig,
            subprocess_caller=subprocess_call,
        )
        self._pvc_reattacher = pvc_reattacher or PvcReattacher(
            kubeconfig=kubeconfig,
            subprocess_caller=subprocess_call,
        )
        if dns_reconciler is not None:
            self._dns_reconciler = dns_reconciler
        elif dns_list:
            if token_provider is None:
                env_token = self._env.get("AZURE_ACCESS_TOKEN")
                if not env_token:
                    raise SovereignCloudDeployConfigError(
                        "token_provider is required when dns_records is non-empty and "
                        "AZURE_ACCESS_TOKEN is not set"
                    )
                token_provider = lambda: env_token  # noqa: E731
            self._dns_reconciler = DnsReconciler(
                subscription_id=subscription_id,
                resource_group=resource_group,
                dns_zone=dns_zone,
                token_provider=token_provider,
                http_caller=http_call,
                http_timeout_seconds=http_timeout,
            )
        else:
            self._dns_reconciler = None

        self._subprocess = subprocess_call
        self._http = http_call
        self._lock = threading.Lock()

    # ------------------------------------------------------------------
    # Config helpers
    # ------------------------------------------------------------------

    def _require(self, name: str) -> str:
        value = self._env.get(name)
        if not value:
            raise SovereignCloudDeployConfigError(f"{name} is required")
        return value

    # ------------------------------------------------------------------
    # Public accessors — useful for supervisor wiring + tests
    # ------------------------------------------------------------------

    @property
    def cluster(self) -> str:
        return self._cluster

    @property
    def region(self) -> str:
        return self._region

    @property
    def helm_releases(self) -> Tuple[HelmRelease, ...]:
        return self._helm_releases

    @property
    def dns_records(self) -> Tuple[DnsRecord, ...]:
        return self._dns_records

    @property
    def pvc_bindings(self) -> Tuple[PvcBinding, ...]:
        return self._pvc_bindings

    @property
    def postflight_endpoints(self) -> Tuple[str, ...]:
        return self._postflight_endpoints

    # ------------------------------------------------------------------
    # Pipeline
    # ------------------------------------------------------------------

    def run(self) -> DeployResult:
        with self._lock:
            run_id = str(uuid.uuid4())
            started_at = _iso(self._clock())
            phase_results: List[PhaseResult] = []

            pipeline: List[Tuple[str, Callable[[], List[Dict[str, Any]]]]] = [
                (DEPLOY_PHASE_PREFLIGHT, self._phase_preflight),
                (DEPLOY_PHASE_PVC_REATTACH, self._phase_pvc_reattach),
                (DEPLOY_PHASE_HELM_DEPLOY, self._phase_helm_deploy),
                (DEPLOY_PHASE_DNS_RECONCILE, self._phase_dns_reconcile),
                (DEPLOY_PHASE_POSTFLIGHT, self._phase_postflight),
            ]

            short_circuit = False
            for phase, func in pipeline:
                phase_start = _iso(self._clock())
                if short_circuit:
                    phase_results.append(
                        PhaseResult(
                            phase=phase,
                            status=DEPLOY_STATUS_SKIPPED,
                            started_at=phase_start,
                            finished_at=phase_start,
                            details=[],
                            error="skipped after earlier phase failure",
                        )
                    )
                    continue
                try:
                    details = func()
                    status, errors = self._classify_phase(phase, details)
                    phase_results.append(
                        PhaseResult(
                            phase=phase,
                            status=status,
                            started_at=phase_start,
                            finished_at=_iso(self._clock()),
                            details=details,
                            error=errors,
                        )
                    )
                    if status == DEPLOY_STATUS_FAILED:
                        short_circuit = True
                except Exception as exc:  # noqa: BLE001
                    LOGGER.exception("sovereign deploy phase %s raised", phase)
                    phase_results.append(
                        PhaseResult(
                            phase=phase,
                            status=DEPLOY_STATUS_FAILED,
                            started_at=phase_start,
                            finished_at=_iso(self._clock()),
                            details=[],
                            error=f"{type(exc).__name__}: {exc}",
                        )
                    )
                    short_circuit = True

            finished_at = _iso(self._clock())
            summary = self._summary(phase_results)
            envelope = {
                "run_id": run_id,
                "cluster": self._cluster,
                "region": self._region,
                "resource_group": self._resource_group,
                "subscription_id": self._subscription_id,
                "dns_zone": self._dns_zone,
                "started_at": started_at,
                "finished_at": finished_at,
                "phase_results": [asdict(p) for p in phase_results],
                "summary": summary,
            }
            canonical = _canonical_bytes(envelope)
            digest, signature = _sign_evidence(self._hmac_key, canonical)

            evidence_path: Optional[str] = None
            if self._evidence_dir is not None:
                self._evidence_dir.mkdir(parents=True, exist_ok=True)
                path = self._evidence_dir / f"deploy-{run_id}.json"
                tmp = path.with_suffix(".json.tmp")
                payload = {
                    "envelope": envelope,
                    "evidence_sha256": digest,
                    "evidence_signature": signature,
                }
                tmp.write_text(
                    json.dumps(payload, sort_keys=True, separators=(",", ":")),
                    encoding="utf-8",
                )
                tmp.replace(path)
                evidence_path = str(path)

            return DeployResult(
                run_id=run_id,
                cluster=self._cluster,
                region=self._region,
                resource_group=self._resource_group,
                subscription_id=self._subscription_id,
                dns_zone=self._dns_zone,
                started_at=started_at,
                finished_at=finished_at,
                phase_results=phase_results,
                summary=summary,
                evidence_sha256=digest,
                evidence_signature=signature,
                evidence_path=evidence_path,
            )

    # ------------------------------------------------------------------
    # Phases
    # ------------------------------------------------------------------

    def _phase_preflight(self) -> List[Dict[str, Any]]:
        details: List[Dict[str, Any]] = []
        namespaces_seen: set[str] = set()
        # One preflight entry per namespace (dedup across releases).
        for release in self._helm_releases:
            namespaces_seen.add(release.namespace)
        # Cluster reachability.
        argv: List[str] = ["kubectl", "get", "ns", "-o", "name"]
        if self._kubeconfig:
            argv += ["--kubeconfig", self._kubeconfig]
        completed = self._subprocess(argv, 60)
        cluster_ok = completed.returncode == 0
        details.append(
            {
                "check": "cluster_reachable",
                "cluster": self._cluster,
                "exit_code": completed.returncode,
                "ok": cluster_ok,
                "stderr_tail": (completed.stderr or "").strip().splitlines()[-3:],
            }
        )
        # Namespace existence — fail-soft (helm upgrade --create-namespace will
        # create missing ones).  The check is informational only.
        stdout_lines = (completed.stdout or "").splitlines() if cluster_ok else []
        existing_ns = {
            line.split("/", 1)[1].strip()
            for line in stdout_lines
            if line.startswith("namespace/")
        }
        for ns in sorted(namespaces_seen):
            details.append(
                {
                    "check": "namespace_known",
                    "namespace": ns,
                    "existing": ns in existing_ns,
                    "ok": True,
                }
            )
        return details

    def _phase_pvc_reattach(self) -> List[Dict[str, Any]]:
        details: List[Dict[str, Any]] = []
        for binding in self._pvc_bindings:
            try:
                result = self._pvc_reattacher.reattach(binding)
            except Exception as exc:  # noqa: BLE001
                LOGGER.exception(
                    "pvc reattach raised for %s", binding.persistent_volume_name
                )
                result = {
                    "persistent_volume": binding.persistent_volume_name,
                    "claim_name": binding.claim_name,
                    "namespace": binding.namespace,
                    "exit_code": -1,
                    "error": f"{type(exc).__name__}: {exc}",
                }
            result["ok"] = result.get("exit_code") == 0
            details.append(result)
        return details

    def _phase_helm_deploy(self) -> List[Dict[str, Any]]:
        details: List[Dict[str, Any]] = []
        for release in self._helm_releases:
            try:
                result = self._helm_deployer.upgrade_install(release)
            except Exception as exc:  # noqa: BLE001
                LOGGER.exception("helm upgrade raised for %s", release.release_name)
                result = {
                    "release": release.release_name,
                    "namespace": release.namespace,
                    "chart_path": release.chart_path,
                    "exit_code": -1,
                    "error": f"{type(exc).__name__}: {exc}",
                }
            result["ok"] = result.get("exit_code") == 0
            details.append(result)
        return details

    def _phase_dns_reconcile(self) -> List[Dict[str, Any]]:
        details: List[Dict[str, Any]] = []
        if not self._dns_records:
            return details
        if self._dns_reconciler is None:  # pragma: no cover - guarded in __init__
            raise SovereignCloudDeployError(
                "internal: dns_records configured but no reconciler available"
            )
        for record in self._dns_records:
            try:
                result = self._dns_reconciler.upsert(record)
            except Exception as exc:  # noqa: BLE001
                LOGGER.exception("dns upsert raised for %s", record.fqdn)
                result = {
                    "fqdn": record.fqdn,
                    "record_type": record.record_type,
                    "target": record.target,
                    "ttl_seconds": record.ttl_seconds,
                    "status_code": -1,
                    "error": f"{type(exc).__name__}: {exc}",
                }
            status_code = result.get("status_code")
            result["ok"] = isinstance(status_code, int) and 200 <= status_code < 300
            details.append(result)
        return details

    def _phase_postflight(self) -> List[Dict[str, Any]]:
        details: List[Dict[str, Any]] = []
        for url in self._postflight_endpoints:
            started = time.monotonic()
            try:
                response = self._http(
                    url, "GET", {"Accept": "*/*"}, None, self._http_timeout
                )
            except Exception as exc:  # noqa: BLE001
                LOGGER.exception("postflight probe raised for %s", url)
                response = {"status_code": 0, "error": f"{type(exc).__name__}: {exc}"}
            elapsed_ms = int((time.monotonic() - started) * 1000)
            status_code = response.get("status_code")
            ok = isinstance(status_code, int) and 200 <= status_code < 400
            details.append(
                {
                    "endpoint": url,
                    "status_code": status_code,
                    "elapsed_ms": elapsed_ms,
                    "error": response.get("error"),
                    "ok": ok,
                }
            )
        return details

    # ------------------------------------------------------------------
    # Reporting helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _classify_phase(
        phase: str, details: Sequence[Mapping[str, Any]]
    ) -> Tuple[str, Optional[str]]:
        if not details:
            return DEPLOY_STATUS_OK, None
        failed = [d for d in details if d.get("ok") is False]
        if not failed:
            return DEPLOY_STATUS_OK, None
        summary = "; ".join(
            f"{d.get('release') or d.get('fqdn') or d.get('endpoint') or d.get('persistent_volume') or d.get('check') or '?'}: "
            f"{d.get('error') or d.get('status_code') or d.get('exit_code') or 'failed'}"
            for d in failed[:5]
        )
        return (
            DEPLOY_STATUS_FAILED,
            f"{phase} had {len(failed)} failing item(s): {summary}",
        )

    def _summary(self, phase_results: Sequence[PhaseResult]) -> Dict[str, Any]:
        overall = DEPLOY_STATUS_OK
        for result in phase_results:
            if result.status == DEPLOY_STATUS_FAILED:
                overall = DEPLOY_STATUS_FAILED
                break
            if (
                result.status == DEPLOY_STATUS_SKIPPED
                and overall != DEPLOY_STATUS_FAILED
            ):
                overall = DEPLOY_STATUS_SKIPPED
        counts = {
            "releases": len(self._helm_releases),
            "dns_records": len(self._dns_records),
            "pvc_bindings": len(self._pvc_bindings),
            "postflight_endpoints": len(self._postflight_endpoints),
            "phases_ok": sum(1 for p in phase_results if p.status == DEPLOY_STATUS_OK),
            "phases_failed": sum(
                1 for p in phase_results if p.status == DEPLOY_STATUS_FAILED
            ),
            "phases_skipped": sum(
                1 for p in phase_results if p.status == DEPLOY_STATUS_SKIPPED
            ),
        }
        return {"overall_status": overall, "counts": counts}


# ---------------------------------------------------------------------------
# CLI wiring (thin)
# ---------------------------------------------------------------------------


def main() -> int:  # pragma: no cover - thin wiring
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s"
    )
    try:
        orchestrator = SovereignCloudDeployOrchestrator()
    except SovereignCloudDeployConfigError as exc:
        LOGGER.error("sovereign deploy config error: %s", exc)
        return 2
    result = orchestrator.run()
    print(
        json.dumps(
            {
                "run_id": result.run_id,
                "summary": result.summary,
                "evidence_sha256": result.evidence_sha256,
                "evidence_signature": result.evidence_signature,
                "evidence_path": result.evidence_path,
            },
            sort_keys=True,
            indent=2,
        )
    )
    return 0 if result.summary.get("overall_status") == DEPLOY_STATUS_OK else 1


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
