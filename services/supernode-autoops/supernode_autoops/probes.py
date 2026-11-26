"""Read-only probes of approved health interfaces.

Only hosts declared in the canonical registry, under an allow-listed DNS
suffix, are probed, and never a node operated by an external party. A probe
is a single unauthenticated GET with no redirect following. A successful
probe is PUBLIC_PROBE diagnostic evidence only; it never certifies a node.
"""

from __future__ import annotations

import http.client
import re
import socket
import ssl
import time
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from typing import Iterable, List, Optional, Tuple

USER_AGENT = "korenet-supernode-autoops/0.1"
_PATH_IN_REF = re.compile(r"GET\s+(/[A-Za-z0-9._~/-]*)")
_PATH_SAFE = re.compile(r"^/[A-Za-z0-9._~/-]*$")

OK = "OK"
HTTP_ERROR = "HTTP_ERROR"
TLS_ERROR = "TLS_ERROR"
DNS_ERROR = "DNS_ERROR"
TIMEOUT = "TIMEOUT"
CONNECTION_ERROR = "CONNECTION_ERROR"


@dataclass(frozen=True)
class ProbeTarget:
    node_id: str
    host: str
    path: str


@dataclass(frozen=True)
class ProbeResult:
    nodeId: str
    host: str
    path: str
    outcome: str
    httpStatus: Optional[int] = None
    latencyMs: Optional[int] = None
    certNotAfter: Optional[str] = None
    certDaysRemaining: Optional[int] = None
    detail: str = ""
    authority: str = "PUBLIC_PROBE"

    def as_dict(self) -> dict:
        return asdict(self)


def _health_path(node: dict) -> str:
    for ev in node.get("evidence") or []:
        if ev.get("kind") == "HTTP_PROBE":
            m = _PATH_IN_REF.search(str(ev.get("ref", "")))
            if m:
                return m.group(1)
    return "/health"


def _host_allowed(host: str, suffixes: Iterable[str]) -> bool:
    host = host.lower().rstrip(".")
    return any(host == s or host.endswith("." + s) for s in suffixes)


def approved_targets(registry: dict, suffixes: Iterable[str]) -> List[ProbeTarget]:
    suffixes = tuple(s.lower().strip(".") for s in suffixes if s.strip())
    targets: List[ProbeTarget] = []
    for node in registry.get("nodes") or []:
        host = str(node.get("host") or "").strip()
        if not host or node.get("hosting") == "EXTERNAL_OPERATOR":
            continue
        if not _host_allowed(host, suffixes):
            continue
        path = _health_path(node)
        if not _PATH_SAFE.match(path):
            continue
        targets.append(ProbeTarget(node["id"], host, path))
    return targets


def _cert_expiry(sock: object, now: datetime) -> Tuple[Optional[str], Optional[int]]:
    getpeercert = getattr(sock, "getpeercert", None)
    if getpeercert is None:
        return None, None
    cert = getpeercert() or {}
    not_after = cert.get("notAfter")
    if not not_after:
        return None, None
    expires = datetime.fromtimestamp(ssl.cert_time_to_seconds(not_after), timezone.utc)
    return expires.isoformat(), (expires - now).days


def probe(
    target: ProbeTarget,
    *,
    timeout: float = 8.0,
    scheme: str = "https",
    port: Optional[int] = None,
    now: Optional[datetime] = None,
) -> ProbeResult:
    now = now or datetime.now(timezone.utc)
    started = time.monotonic()
    if scheme == "https":
        conn: http.client.HTTPConnection = http.client.HTTPSConnection(
            target.host,
            port=port,
            timeout=timeout,
            context=ssl.create_default_context(),
        )
    else:
        conn = http.client.HTTPConnection(target.host, port=port, timeout=timeout)
    base = dict(nodeId=target.node_id, host=target.host, path=target.path)
    try:
        conn.connect()
        # Read the certificate before the request: a Connection: close
        # response clears conn.sock inside getresponse().
        not_after, days = _cert_expiry(conn.sock, now)
        conn.request("GET", target.path, headers={"User-Agent": USER_AGENT})
        resp = conn.getresponse()
        resp.read(4096)
        latency = int((time.monotonic() - started) * 1000)
        ok = 200 <= resp.status < 300
        return ProbeResult(
            **base,
            outcome=OK if ok else HTTP_ERROR,
            httpStatus=resp.status,
            latencyMs=latency,
            certNotAfter=not_after,
            certDaysRemaining=days,
            detail=f"GET {target.path} {resp.status}",
        )
    except ssl.SSLError as exc:
        return ProbeResult(
            **base, outcome=TLS_ERROR, detail=f"{type(exc).__name__}: {exc}"
        )
    except socket.gaierror as exc:
        return ProbeResult(
            **base, outcome=DNS_ERROR, detail=f"{type(exc).__name__}: {exc}"
        )
    except (socket.timeout, TimeoutError) as exc:
        return ProbeResult(
            **base, outcome=TIMEOUT, detail=f"{type(exc).__name__}: {exc}"
        )
    except (OSError, http.client.HTTPException) as exc:
        return ProbeResult(
            **base, outcome=CONNECTION_ERROR, detail=f"{type(exc).__name__}: {exc}"
        )
    finally:
        conn.close()
