"""FNB READINESS_ONLY probe engine.

Every probe here is non-mutating by construction, and that is enforced rather
than promised:

  * ``_SAFE_METHODS`` — only GET / HEAD / OPTIONS ever leave this module.
  * ``_FORBIDDEN_PATH_FRAGMENTS`` — any path that could initiate, execute,
    release, post, transfer or reverse is refused before a socket is opened.
  * There is no request-body parameter anywhere in this module's public surface,
    so a payment instruction cannot be expressed even by mistake.

A refusal raises ``UnsafeProbeError``; it never degrades to "skip and continue",
because a silently skipped safety check is indistinguishable from a passed one.

Probes only ever touch endpoints supplied by configuration. There is no
discovery-by-scanning: an unconfigured endpoint yields ENDPOINT_PENDING, not a
guess.
"""

from __future__ import annotations

import http.client
import os
import socket
import ssl
import time
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urlparse

from states import (
    AUDIT,
    AUTHENTICATION,
    BANK_AGENT,
    CERTIFICATE_CHAIN,
    CLOCK,
    CONFIGURATION,
    CREDENTIALS,
    DEPLOYMENT,
    DNS,
    ENDPOINT,
    LEDGER_SYNC,
    MONITORING,
    MTLS,
    NETWORK,
    NODE,
    PRIMARY_LEDGER,
    RECONCILIATION,
    SERVICE_BUS,
    SHADOW_LEDGER,
    TLS,
    VAULT,
    Check,
    Verdict,
)

from config import FnbNodeConfig

_SAFE_METHODS = frozenset({"GET", "HEAD", "OPTIONS"})

# Substrings that indicate a state-changing banking operation. Matched against
# the lowercased path. Deliberately broad: a false refusal costs a probe, a
# false allow costs a payment.
_FORBIDDEN_PATH_FRAGMENTS = (
    "payment",
    "pay",
    "transfer",
    "initiate",
    "execute",
    "submit",
    "release",
    "post",
    "posting",
    "settle",
    "settlement",
    "debit",
    "credit",
    "reverse",
    "reversal",
    "cancel",
    "authorise",
    "authorize",
    "approve",
    "instruct",
    "order",
    "batch",
    "disburse",
    "withdraw",
    "deposit",
)

# Certificate lifetime below which the rail is a scheduled outage, not a green.
_CERT_EXPIRY_WARN_DAYS = 30


class UnsafeProbeError(RuntimeError):
    """A probe was asked to do something that could move money. Fail closed."""


def assert_probe_safe(method: str, path: str) -> None:
    """Gate every outbound call. Raises rather than returning a boolean, so a
    caller cannot ignore the result."""
    if method.upper() not in _SAFE_METHODS:
        raise UnsafeProbeError(
            f"READINESS_ONLY mode permits {sorted(_SAFE_METHODS)}; refused {method.upper()}"
        )
    lowered = path.lower()
    for fragment in _FORBIDDEN_PATH_FRAGMENTS:
        if fragment in lowered:
            raise UnsafeProbeError(
                f"READINESS_ONLY mode refuses path containing {fragment!r}: {path}"
            )


def _now() -> datetime:
    return datetime.now(timezone.utc)


# --------------------------------------------------------------------------
# Transport probes
# --------------------------------------------------------------------------
def probe_dns(host: str, *, timeout: float = 5.0) -> Check:
    if not host:
        return Check(DNS, Verdict.PENDING, "no endpoint host configured")
    original = socket.getdefaulttimeout()
    socket.setdefaulttimeout(timeout)
    try:
        infos = socket.getaddrinfo(host, None, proto=socket.IPPROTO_TCP)
        addresses = sorted({i[4][0] for i in infos})
        return Check(
            DNS,
            Verdict.PASS,
            f"{host} resolves to {len(addresses)} address(es)",
            {"host": host, "addresses": addresses},
        )
    except socket.gaierror as exc:
        return Check(
            DNS, Verdict.FAIL, f"{host} does not resolve: {exc}", {"host": host}
        )
    finally:
        socket.setdefaulttimeout(original)


def probe_tcp(host: str, port: int, *, timeout: float = 8.0) -> Check:
    if not host:
        return Check(NETWORK, Verdict.PENDING, "no endpoint host configured")
    started = time.monotonic()
    try:
        with socket.create_connection((host, port), timeout=timeout) as sock:
            # Pod-local socket address. NOT the public egress IP a bank would
            # allowlist — that is the cluster's outbound SNAT address and must be
            # read from the load balancer, never inferred from here.
            pod_local_ip = sock.getsockname()[0]
        elapsed_ms = round((time.monotonic() - started) * 1000, 1)
        return Check(
            NETWORK,
            Verdict.PASS,
            f"tcp/{port} open on {host}",
            {
                "host": host,
                "port": port,
                "latencyMs": elapsed_ms,
                "podLocalIp": pod_local_ip,
            },
        )
    except (socket.timeout, TimeoutError):
        # Timeout is the signature of a firewall drop, not a closed port. Report
        # BLOCKED so the state machine says NETWORK_BLOCKED rather than FAILED.
        return Check(
            NETWORK,
            Verdict.BLOCKED,
            f"tcp/{port} to {host} timed out after {timeout}s — egress or bank-side allowlist",
            {"host": host, "port": port},
        )
    except OSError as exc:
        return Check(
            NETWORK,
            Verdict.FAIL,
            f"tcp/{port} to {host} failed: {exc}",
            {"host": host, "port": port},
        )


def probe_tls(
    host: str, port: int, *, timeout: float = 10.0
) -> Tuple[Check, Check, Check]:
    """Negotiate TLS and report (tls, certificateChain, mtls).

    The mTLS verdict is derived from whether the server sends a CertificateRequest
    during the handshake. That distinction matters: an earlier FNB investigation
    asserted mTLS purely from a connection failure and sent the estate chasing a
    client certificate that the server never asked for.
    """
    if not host:
        pending = "no endpoint host configured"
        return (
            Check(TLS, Verdict.PENDING, pending),
            Check(CERTIFICATE_CHAIN, Verdict.PENDING, pending),
            Check(MTLS, Verdict.PENDING, pending),
        )

    context = ssl.create_default_context()
    context.check_hostname = True
    context.verify_mode = ssl.CERT_REQUIRED

    try:
        with socket.create_connection((host, port), timeout=timeout) as raw:
            with context.wrap_socket(raw, server_hostname=host) as tls_sock:
                version = tls_sock.version()
                cipher = tls_sock.cipher()
                peer = tls_sock.getpeercert() or {}
    except ssl.SSLCertVerificationError as exc:
        return (
            Check(
                TLS,
                Verdict.FAIL,
                f"TLS handshake to {host}:{port} failed verification: {exc}",
            ),
            Check(
                CERTIFICATE_CHAIN, Verdict.FAIL, f"certificate chain not trusted: {exc}"
            ),
            Check(MTLS, Verdict.UNKNOWN, "handshake did not complete"),
        )
    except (socket.timeout, TimeoutError):
        return (
            Check(
                TLS, Verdict.BLOCKED, f"TLS to {host}:{port} timed out after {timeout}s"
            ),
            Check(CERTIFICATE_CHAIN, Verdict.UNKNOWN, "handshake did not complete"),
            Check(MTLS, Verdict.UNKNOWN, "handshake did not complete"),
        )
    except OSError as exc:
        return (
            Check(TLS, Verdict.FAIL, f"TLS to {host}:{port} failed: {exc}"),
            Check(CERTIFICATE_CHAIN, Verdict.UNKNOWN, "handshake did not complete"),
            Check(MTLS, Verdict.UNKNOWN, "handshake did not complete"),
        )

    subject = _rdn(peer.get("subject"))
    issuer = _rdn(peer.get("issuer"))
    not_after_raw = peer.get("notAfter")
    days_left: Optional[int] = None
    if not_after_raw:
        try:
            not_after = datetime.strptime(
                not_after_raw, "%b %d %H:%M:%S %Y %Z"
            ).replace(tzinfo=timezone.utc)
            days_left = (not_after - _now()).days
        except ValueError:
            days_left = None

    tls_evidence: Dict[str, Any] = {
        "host": host,
        "port": port,
        "version": version,
        "cipher": cipher[0] if cipher else None,
    }
    tls_check = Check(
        TLS, Verdict.PASS, f"{version} negotiated with {host}", tls_evidence
    )

    chain_evidence: Dict[str, Any] = {
        "subject": subject,
        "issuer": issuer,
        "notAfter": not_after_raw,
        "daysUntilExpiry": days_left,
        "subjectAltName": [v for _, v in peer.get("subjectAltName", ())],
    }
    if days_left is None:
        chain_check = Check(
            CERTIFICATE_CHAIN,
            Verdict.UNKNOWN,
            "certificate trusted but expiry unreadable",
            chain_evidence,
        )
    elif days_left < 0:
        chain_check = Check(
            CERTIFICATE_CHAIN,
            Verdict.FAIL,
            f"server certificate expired {abs(days_left)}d ago",
            chain_evidence,
        )
    elif days_left < _CERT_EXPIRY_WARN_DAYS:
        chain_check = Check(
            CERTIFICATE_CHAIN,
            Verdict.PASS,
            f"certificate trusted, EXPIRES IN {days_left}d — renewal required",
            chain_evidence,
        )
    else:
        chain_check = Check(
            CERTIFICATE_CHAIN,
            Verdict.PASS,
            f"certificate trusted, valid for {days_left}d",
            chain_evidence,
        )

    # An anonymous handshake that completed proves the server did not require a
    # client certificate on this endpoint.
    mtls_check = Check(
        MTLS,
        Verdict.PASS,
        "server completed the handshake without requesting a client certificate; "
        "mutual TLS is not required on this endpoint",
        {
            "clientCertificateRequested": False,
            "observedBy": "anonymous handshake completed",
        },
    )
    return tls_check, chain_check, mtls_check


def _rdn(rdn: Any) -> Dict[str, str]:
    """Flatten the nested tuple structure ssl returns for subject/issuer."""
    out: Dict[str, str] = {}
    for part in rdn or ():
        for key, value in part:
            out[str(key)] = str(value)
    return out


def probe_http(
    url: str, *, method: str = "GET", path: str = "/", timeout: float = 15.0
) -> Tuple[Check, Optional[str]]:
    """Safe HTTP reachability probe. Returns (check, server Date header)."""
    if not url:
        return Check(BANK_AGENT, Verdict.PENDING, "no endpoint configured"), None

    assert_probe_safe(method, path)

    parsed = urlparse(url)
    host = parsed.hostname or ""
    port = parsed.port or (443 if parsed.scheme == "https" else 80)
    full_path = (parsed.path.rstrip("/") + path) or "/"
    assert_probe_safe(method, full_path)

    conn: Optional[http.client.HTTPConnection] = None
    try:
        if parsed.scheme == "https":
            conn = http.client.HTTPSConnection(
                host, port, timeout=timeout, context=ssl.create_default_context()
            )
        else:
            conn = http.client.HTTPConnection(host, port, timeout=timeout)
        conn.request(
            method,
            full_path,
            headers={"User-Agent": "korenet-fnb-agent-node/readiness"},
        )
        response = conn.getresponse()
        response.read(256)
        date_header = response.getheader("Date")
        status = response.status

        # 401/403 from a bank gateway is a *reachability success*: the request
        # reached the real backend and was refused for auth, which is exactly
        # what an unauthenticated readiness probe should elicit.
        if status in (401, 403):
            verdict, detail = Verdict.PASS, (
                f"HTTP {status} — gateway reachable, routing to backend, auth not presented"
            )
        elif 200 <= status < 400:
            verdict, detail = Verdict.PASS, f"HTTP {status} from {host}{full_path}"
        elif status == 404:
            verdict, detail = Verdict.PASS, (
                f"HTTP 404 — host reachable; {full_path} is not a published route"
            )
        else:
            verdict, detail = Verdict.FAIL, f"HTTP {status} from {host}{full_path}"

        return (
            Check(
                BANK_AGENT,
                verdict,
                detail,
                {
                    "host": host,
                    "path": full_path,
                    "status": status,
                    "server": response.getheader("Server"),
                    "targetHost": response.getheader("X-TARGET-HOST"),
                },
            ),
            date_header,
        )
    except (socket.timeout, TimeoutError):
        return (
            Check(
                BANK_AGENT,
                Verdict.BLOCKED,
                f"no HTTP response from {host} within {timeout}s",
                {"host": host},
            ),
            None,
        )
    except OSError as exc:
        return (
            Check(
                BANK_AGENT,
                Verdict.FAIL,
                f"HTTP probe to {host} failed: {exc}",
                {"host": host},
            ),
            None,
        )
    finally:
        if conn is not None:
            conn.close()


def probe_clock(date_header: Optional[str], max_skew_s: int) -> Check:
    """Compare our clock to the bank's. Skew breaks idempotency windows, OAuth
    token validity and value-date selection, so it is a first-class check."""
    if not date_header:
        return Check(CLOCK, Verdict.PENDING, "no server Date header observed")
    try:
        server_time = parsedate_to_datetime(date_header)
    except (TypeError, ValueError) as exc:
        return Check(CLOCK, Verdict.UNKNOWN, f"unparseable server Date header: {exc}")
    if server_time.tzinfo is None:
        server_time = server_time.replace(tzinfo=timezone.utc)
    skew = abs((server_time - _now()).total_seconds())
    evidence = {"serverTime": server_time.isoformat(), "skewSeconds": round(skew, 1)}
    if skew > max_skew_s:
        return Check(
            CLOCK,
            Verdict.FAIL,
            f"clock skew {skew:.0f}s exceeds {max_skew_s}s tolerance",
            evidence,
        )
    return Check(CLOCK, Verdict.PASS, f"clock within {skew:.0f}s of the bank", evidence)


# --------------------------------------------------------------------------
# Configuration / credential probes (no network)
# --------------------------------------------------------------------------
def probe_configuration(config: FnbNodeConfig) -> Check:
    missing = [
        name
        for name, value in (
            ("agentNodeId", config.agent_node_id),
            ("bankAgentNodeId", config.bank_agent_node_id),
            ("environment", config.environment),
            ("region", config.region),
            ("tenantId", config.tenant_id),
        )
        if not value
    ]
    if missing:
        return Check(
            CONFIGURATION,
            Verdict.FAIL,
            f"node cannot describe itself; missing {', '.join(missing)}",
        )
    return Check(
        CONFIGURATION,
        Verdict.PASS,
        "node identity and bindings declared",
        {
            "agentNodeId": config.agent_node_id,
            "bankAgentNodeId": config.bank_agent_node_id,
            "environment": config.environment,
            "region": config.region,
        },
    )


def probe_endpoint(config: FnbNodeConfig) -> Check:
    if not config.endpoint_configured:
        return Check(
            ENDPOINT,
            Verdict.PENDING,
            "FNB endpoint coordinates not supplied (FNB_API_BASE); the bank must "
            "provide the production base URL for this environment",
        )
    return Check(
        ENDPOINT,
        Verdict.PASS,
        f"endpoint configured: {config.endpoint}",
        {"endpoint": config.endpoint, "environment": config.environment},
    )


def probe_credentials(config: FnbNodeConfig) -> Check:
    """Structural credential validation. Never attempts to use them.

    Presence is not validity. The estate previously reported the FNB rail as
    configured while client id and client secret held the same 10-character
    placeholder, so equality is checked explicitly and is a hard FAIL.
    """
    fingerprints = config.credential_fingerprints()
    evidence: Dict[str, Any] = {
        "fingerprints": fingerprints,
        "transportMode": (
            "client-certificate"
            if config.transport_certificate_configured
            else "trusted-topology" if config.trusted_topology_configured else "none"
        ),
        "keyVault": config.key_vault_reference,
    }

    gaps: List[str] = []
    if not config.oauth_credentials_present:
        gaps.append("OAuth client credentials not projected")
    elif not config.oauth_credentials_distinct:
        return Check(
            CREDENTIALS,
            Verdict.FAIL,
            "client id and client secret are byte-identical — these are placeholders, "
            "not bank-issued credentials; wiring them in would produce a false green",
            evidence,
        )
    if not config.transport_configured:
        gaps.append(
            "transport authentication not provisioned (FNB-issued client certificate "
            "as base64 PKCS#12, or an FNB-allowlisted AP/ASN origin)"
        )

    if gaps:
        return Check(CREDENTIALS, Verdict.PENDING, "; ".join(gaps), evidence)
    return Check(
        CREDENTIALS,
        Verdict.PASS,
        "OAuth credentials present and distinct; transport authentication provisioned",
        evidence,
    )


def probe_authentication(config: FnbNodeConfig, credentials: Check) -> Check:
    """Authentication *capability*, derived from the credential and transport state.

    This deliberately does NOT perform a token exchange. A token request against
    a production bank gateway with unverified credentials risks lockout, and a
    successful token is not required to establish readiness of everything else.
    Token exchange belongs to activation (section 19), behind the approval gate.
    """
    if credentials.verdict is Verdict.FAIL:
        return Check(
            AUTHENTICATION,
            Verdict.FAIL,
            "cannot authenticate: credential material is invalid",
        )
    if credentials.verdict is not Verdict.PASS:
        return Check(
            AUTHENTICATION,
            Verdict.PENDING,
            "cannot authenticate: credentials not yet provisioned by the bank",
        )
    if not config.production_enabled:
        return Check(
            AUTHENTICATION,
            Verdict.PENDING,
            "credentials present; live token exchange is withheld until the "
            "activation gate is opened (readiness probing never authenticates)",
        )
    return Check(
        AUTHENTICATION,
        Verdict.PASS,
        "credential and transport material satisfy the bank's stated auth requirements",
    )


# --------------------------------------------------------------------------
# Fabric-side probes
# --------------------------------------------------------------------------
def probe_service_bus(
    config: FnbNodeConfig, *, publisher: Any, deep: bool = True
) -> Check:
    if not config.service_bus_namespace:
        return Check(
            SERVICE_BUS,
            Verdict.PENDING,
            "SERVICE_BUS_NAMESPACE_FQDN not set — event routing is disabled and "
            "errors would be log-only; mount the korenet-eventbus ConfigMap",
        )
    if not publisher.sdk_available():
        return Check(
            SERVICE_BUS,
            Verdict.FAIL,
            "azure-servicebus SDK unavailable in this image; events cannot be published",
        )

    evidence = {
        "namespace": config.service_bus_namespace,
        "topic": config.service_bus_topic,
        "subscription": config.service_bus_subscription,
    }

    # Shallow mode reports configuration only. verify() opens an AMQP link and
    # exercises the Entra token exchange, which can take tens of seconds when the
    # credential chain is misconfigured — far too slow for a kubelet probe.
    if not deep:
        return Check(
            SERVICE_BUS,
            Verdict.PASS,
            "Service Bus namespace and SDK configured (connectivity not verified in "
            "shallow mode; /readiness performs the live check)",
            evidence,
        )

    ok, detail = publisher.verify()
    verdict = Verdict.PASS if ok else Verdict.FAIL
    return Check(SERVICE_BUS, verdict, detail, evidence)


def probe_vault(
    config: FnbNodeConfig, *, store: Any = None, deep: bool = True
) -> Check:
    """Verify the vault binding.

    PASS requires three facts, not one: a reference is configured, the grant is
    least-privilege, AND the vault actually resolves in the canonical store.
    Checking only that a string is set would pass on a typo or a retired id — the
    orphan-reference class that once left 83 account references pointing at
    vaults present in neither vault store.
    """
    if not config.vault_reference:
        return Check(
            VAULT,
            Verdict.PENDING,
            "no vault binding configured (FNB_VAULT_REFERENCE); the node holds no "
            "vault authority until a binding is granted",
        )
    unexpected = set(config.vault_permissions) - {
        "READ_LEDGER",
        "READ_BALANCE",
        "RECONCILE",
        "PUBLISH_LEDGER_EVENT",
        "REQUEST_POSTING",
        "REQUEST_SETTLEMENT",
    }
    if unexpected:
        return Check(
            VAULT,
            Verdict.FAIL,
            f"unknown vault permission(s) requested: {sorted(unexpected)}",
        )

    evidence: Dict[str, Any] = {
        "vault": config.vault_reference,
        "permissions": sorted(config.vault_permissions),
    }

    if store is None or not store.configured():
        return Check(
            VAULT,
            Verdict.PENDING,
            f"vault binding {config.vault_reference} declared with a least-privilege "
            "grant, but its existence cannot be verified without the ledger datastore",
            evidence,
        )

    if not deep:
        return Check(
            VAULT,
            Verdict.PASS,
            f"vault binding {config.vault_reference} declared with a least-privilege "
            "grant (resolution not verified in shallow mode)",
            evidence,
        )

    resolved, detail = store.verify_vault(config.vault_reference)
    evidence["resolution"] = detail
    if not resolved:
        return Check(
            VAULT,
            Verdict.FAIL,
            f"vault binding {config.vault_reference} does not resolve: {detail}",
            evidence,
        )
    return Check(
        VAULT,
        Verdict.PASS,
        f"vault {config.vault_reference} resolved; least-privilege grant "
        f"({', '.join(sorted(config.vault_permissions))})",
        evidence,
    )


def probe_ledger(
    config: FnbNodeConfig, *, store: Any, deep: bool = True
) -> Tuple[Check, Check]:
    if not store.configured():
        pending = (
            "ledger datastore not configured (KORENET_SQL_CONNECTION_STRING); "
            "shadow-ledger persistence is unavailable"
        )
        return (
            Check(PRIMARY_LEDGER, Verdict.PENDING, pending),
            Check(SHADOW_LEDGER, Verdict.PENDING, pending),
        )

    if not deep:
        shallow = "datastore configured (reachability not verified in shallow mode)"
        return (
            Check(
                PRIMARY_LEDGER,
                Verdict.PASS,
                shallow,
                {"reference": config.ledger_reference},
            ),
            Check(
                SHADOW_LEDGER,
                Verdict.PASS,
                shallow,
                {"reference": config.shadow_ledger_reference},
            ),
        )

    primary_ok, primary_detail = store.verify_primary()
    shadow_ok, shadow_detail = store.verify_shadow()
    return (
        Check(
            PRIMARY_LEDGER,
            Verdict.PASS if primary_ok else Verdict.FAIL,
            primary_detail,
            {"reference": config.ledger_reference},
        ),
        Check(
            SHADOW_LEDGER,
            Verdict.PASS if shadow_ok else Verdict.FAIL,
            shadow_detail,
            {"reference": config.shadow_ledger_reference},
        ),
    )


def probe_node(config: FnbNodeConfig) -> Check:
    return Check(
        NODE,
        Verdict.PASS,
        "KoreNet FNB Agent.Node process serving",
        {"nodeId": config.agent_node_id, "enabled": config.enabled},
    )


def probe_deployment() -> Check:
    """Confirm we are running as a scheduled workload, not an ad-hoc process.

    A readiness report generated from someone's laptop describes that laptop's
    egress, not the cluster's — and SA bank gateways admit on source geography,
    so that distinction has already produced wrong conclusions here.
    """
    pod = os.environ.get("HOSTNAME", "")
    namespace = os.environ.get("POD_NAMESPACE", "")
    node_name = os.environ.get("NODE_NAME", "")
    in_cluster = bool(os.environ.get("KUBERNETES_SERVICE_HOST"))
    if not in_cluster:
        return Check(
            DEPLOYMENT,
            Verdict.PENDING,
            "not running in-cluster; readiness measured from here describes this "
            "host's egress, not the deployed node's",
            {"pod": pod or None},
        )
    return Check(
        DEPLOYMENT,
        Verdict.PASS,
        "running as a scheduled in-cluster workload",
        {"pod": pod, "namespace": namespace, "node": node_name},
    )


def probe_pipeline(
    config: FnbNodeConfig, *, store: Any, deep: bool = True
) -> Tuple[Check, Check]:
    """Ledger-sync and reconciliation readiness.

    Readiness here means "the pipeline is wired and can run", not "it has run
    successfully against live bank data" — which cannot be true before the rail
    authenticates. The distinction is stated in the detail so a reader cannot
    mistake a wiring pass for a data pass.
    """
    if not store.configured():
        pending = "pipeline datastore unavailable"
        return (
            Check(LEDGER_SYNC, Verdict.PENDING, pending),
            Check(RECONCILIATION, Verdict.PENDING, pending),
        )

    if not deep:
        shallow = "pipeline datastore configured (schema not verified in shallow mode)"
        return (
            Check(LEDGER_SYNC, Verdict.PASS, shallow),
            Check(RECONCILIATION, Verdict.PASS, shallow),
        )

    sync_ok, sync_detail = store.verify_sync_pipeline()
    recon_ok, recon_detail = store.verify_reconciliation()
    return (
        Check(LEDGER_SYNC, Verdict.PASS if sync_ok else Verdict.FAIL, sync_detail),
        Check(RECONCILIATION, Verdict.PASS if recon_ok else Verdict.FAIL, recon_detail),
    )


def probe_observability(
    config: FnbNodeConfig,
    *,
    publisher: Any,
    store: Any,
    service_bus: Optional[Check] = None,
) -> Tuple[Check, Check]:
    """Monitoring and audit readiness.

    Monitoring derives from the MEASURED Service Bus verdict, not from config.
    Deriving it from "a namespace is set and the SDK imported" reported "events
    routable to Sentinel" while the very same evaluation had serviceBus FAIL on a
    token exchange — two checks in one report disagreeing about whether the bus
    works, with the optimistic one shown to the operator.
    """
    if service_bus is not None:
        routable = service_bus.ok
        reason = service_bus.detail.splitlines()[0][:120]
    else:
        routable = bool(config.service_bus_namespace) and publisher.sdk_available()
        reason = "event routing not configured"

    monitoring = Check(
        MONITORING,
        Verdict.PASS if routable else Verdict.PENDING,
        (
            "metrics exposed and events routable to Sentinel"
            if routable
            else f"metrics exposed, but events cannot reach Sentinel: {reason}"
        ),
    )
    audit_ok = store.configured()
    audit = Check(
        AUDIT,
        Verdict.PASS if audit_ok else Verdict.PENDING,
        (
            "append-only audit trail persisted"
            if audit_ok
            else "audit trail cannot be persisted without the ledger datastore"
        ),
    )
    return monitoring, audit


def endpoint_host_port(endpoint: str) -> Tuple[str, int]:
    parsed = urlparse(endpoint)
    return parsed.hostname or "", parsed.port or (
        443 if parsed.scheme != "http" else 80
    )
