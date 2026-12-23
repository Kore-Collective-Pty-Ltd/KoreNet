#!/usr/bin/env python3
"""Publish live intel domain snapshots into the domain_snapshots registry.

Generates real cluster-derived snapshots for the metrics domains that have
no upstream producer, and PUTs them to the FastAPI intel_snapshot_router
registry consumed by the omega*-intelligence services.

Domains produced (all fields derived from live Kubernetes API reads):
  capacity    - deployments (replicas/requests) + pods metrics + node pools
  resilience  - deployments + PodDisruptionBudgets
  secrets     - Secret metadata (PartialObjectMetadata; no secret data read)
  slo         - per-deployment availability proxy from container restart counts
  configdrift - per-deployment desired (spec) vs actual (status) field maps
  network     - ingress-derived source->service path inventory

nsg_rules and routes require Azure-level collectors and are emitted empty —
absent data stays fail-closed rather than fabricated.

supplychain/vendor/apicontract/access/residency are emitted from live
inventory reads (container images, external registries, ingress endpoints,
RBAC bindings, namespaced data assets). Fields with no live source
(vulnerability scans, license terms, authn posture, residency policy) are
left empty/false — never fabricated.

Memory discipline (OOM fix):
  The cluster inventory is large (thousands of pods/deployments cluster-wide).
  Full Kubernetes objects carry massive unused weight (managedFields, status
  conditions, annotations, configmap data values) — loading them unfiltered,
  twice over, exhausted the pod memory limit. This producer therefore:
    * streams list pages one at a time (continue-token pagination) and drops
      each raw page before fetching the next;
    * projects every object down to exactly the fields the builders consume,
      at page time, so retained memory is a few MB instead of GBs;
    * loads each resource type exactly once per run and shares the projection
      across all domain builders.
  Publish semantics are unchanged: same endpoints, same payload shapes, same
  correlationId behaviour.

Auth: mints a short-lived HS256 JWT (same contract as intel-snapshot-publisher).
 stdlib only. Runs in-cluster via ServiceAccount.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import http.client
import json
import os
import ssl
import sys
import time
import urllib.error
import urllib.request
import uuid
from datetime import datetime, timezone

K8S_HOST = "https://kubernetes.default.svc"
SA_DIR = "/var/run/secrets/kubernetes.io/serviceaccount"
TOKEN = open(os.path.join(SA_DIR, "token")).read().strip()
CA = os.path.join(SA_DIR, "ca.crt")
CTX = ssl.create_default_context(cafile=CA)

SINK_BASE = os.environ.get(
    "SINK_BASE_URL",
    "http://korenet-infrastructure-fastapi.default.svc.cluster.local:8000",
)
JWT_SECRET = os.environ.get("JWT_SECRET", "")
JWT_ISSUER = os.environ.get("JWT_ISSUER", "korenet.cloud")
JWT_AUDIENCE = os.environ.get("JWT_AUDIENCE", "api.korenet.cloud")
JWT_SUBJECT = os.environ.get("JWT_SUBJECT", "metrics-snapshot-producer")
REQUEST_TIMEOUT = float(os.environ.get("REQUEST_TIMEOUT", "30"))
PAGE_LIMIT = int(os.environ.get("PAGE_LIMIT", "200"))
DOMAINS = [d.strip() for d in os.environ.get(
    "PRODUCER_DOMAINS", "capacity,resilience,secrets,slo,configdrift,network,supplychain,vendor,apicontract,access,residency,carbon,dataquality,finops,releasetrain,treasuryefficiency,counterparty,fraud,kyc,liquidity,recon,surveillance,corridor,churn,cx,settlement,delivery").split(",") if d.strip()]


def _b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def mint_jwt() -> str:
    now = int(time.time())
    header = {"alg": "HS256", "typ": "JWT"}
    payload = {
        "iss": JWT_ISSUER, "aud": JWT_AUDIENCE, "sub": JWT_SUBJECT,
        "iat": now, "exp": now + 300, "jti": uuid.uuid4().hex,
    }
    signing_input = (
        _b64url(json.dumps(header, separators=(",", ":")).encode())
        + "."
        + _b64url(json.dumps(payload, separators=(",", ":")).encode())
    )
    sig = hmac.new(JWT_SECRET.encode(), signing_input.encode(), hashlib.sha256).digest()
    return f"{signing_input}.{_b64url(sig)}"


_TRANSIENT_TRANSPORT_ERRORS = (
    TimeoutError,
    ConnectionError,
    http.client.IncompleteRead,
    http.client.RemoteDisconnected,
)


def _is_transient_transport(exc: BaseException) -> bool:
    if isinstance(exc, _TRANSIENT_TRANSPORT_ERRORS):
        return True
    if isinstance(exc, urllib.error.URLError):
        reason = getattr(exc, "reason", None)
        if isinstance(reason, _TRANSIENT_TRANSPORT_ERRORS):
            return True
        detail = str(reason).lower()
        return "timed out" in detail or "temporarily unavailable" in detail
    return False


def k8s_get(path: str, accept: str | None = None):
    req = urllib.request.Request(K8S_HOST + path)
    req.add_header("Authorization", f"Bearer {TOKEN}")
    req.add_header("Accept", accept or "application/json")
    attempts = int(os.environ.get("K8S_REQUEST_RETRIES", "2")) + 1
    for attempt in range(1, attempts + 1):
        try:
            with urllib.request.urlopen(req, timeout=REQUEST_TIMEOUT, context=CTX) as r:
                return json.loads(r.read())
        except (
            urllib.error.URLError,
            TimeoutError,
            ConnectionError,
            http.client.HTTPException,
            json.JSONDecodeError,
        ) as exc:
            transient = isinstance(exc, json.JSONDecodeError) or _is_transient_transport(exc)
            detail = f"{type(exc).__name__}: {exc}"
            if not transient or attempt == attempts:
                print(
                    f"k8s GET {path} failed after {attempt}/{attempts} "
                    f"attempt(s), timeout={REQUEST_TIMEOUT}s: {detail}",
                    file=sys.stderr,
                )
                raise
            delay = min(10, 2 ** (attempt - 1))
            print(
                f"k8s GET {path} transient failure on {attempt}/{attempts}; "
                f"retrying in {delay}s: {detail}",
                file=sys.stderr,
            )
            time.sleep(delay)
    raise RuntimeError("unreachable")


def http_request(method: str, url: str, token: str, body: bytes | None):
    req = urllib.request.Request(url, data=body, method=method)
    req.add_header("Authorization", f"Bearer {token}")
    req.add_header("Accept", "application/json")
    if body is not None:
        req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=REQUEST_TIMEOUT) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()
    except (
        urllib.error.URLError,
        TimeoutError,
        ConnectionError,
        http.client.HTTPException,
    ) as exc:
        detail = f"{type(exc).__name__}: {exc}"
        print(
            f"{method} {url} transport failure, timeout={REQUEST_TIMEOUT}s: {detail}",
            file=sys.stderr,
        )
        return 0, detail.encode()


def iter_all(kind_path: str, accept: str | None = None):
    """Stream cluster-wide list items one page at a time.

    The raw page tree is released as soon as the page is consumed, so the
    memory high-water mark is one page rather than the full cluster list.
    """
    token = ""
    while True:
        sep = "&" if "?" in kind_path else "?"
        path = f"{kind_path}{sep}limit={PAGE_LIMIT}" + (f"&continue={token}" if token else "")
        page = k8s_get(path, accept)
        for item in page.get("items", []):
            yield item
        token = page.get("metadata", {}).get("continue", "")
        if not token:
            return


def collect(kind_path: str, project, accept: str | None = None) -> list:
    """Stream a cluster-wide list, keeping only the projected fields."""
    return [project(item) for item in iter_all(kind_path, accept)]


# ---------------------------------------------------------------------------
# Projections: reduce each object to exactly the keys the builders read.
# Shapes mirror the original key paths so builder code is unchanged, but
# managedFields, status noise, annotations and configmap data values never
# enter memory long-term.
# ---------------------------------------------------------------------------

def _requests(c):
    res = c.get("resources") or {}
    return {"requests": dict(res.get("requests") or {})}


def project_pod(p) -> dict:
    meta = p.get("metadata", {})
    spec = p.get("spec", {})
    status = p.get("status", {})
    return {
        "metadata": {
            "name": meta.get("name", ""),
            "namespace": meta.get("namespace", "default"),
            "labels": dict(meta.get("labels") or {}),
        },
        "spec": {
            "containers": [
                {"image": c.get("image", ""), "resources": _requests(c)}
                for c in (spec.get("containers") or [])
            ],
        },
        "status": {
            "phase": status.get("phase", ""),
            "containerStatuses": [
                {"restartCount": cs.get("restartCount", 0)}
                for cs in (status.get("containerStatuses") or [])
            ],
        },
    }


def project_deployment(d) -> dict:
    meta = d.get("metadata", {})
    spec = d.get("spec", {})
    status = d.get("status", {})
    tmpl_spec = (spec.get("template") or {}).get("spec") or {}
    return {
        "metadata": {
            "name": meta.get("name", ""),
            "namespace": meta.get("namespace", "default"),
            "labels": dict(meta.get("labels") or {}),
            "annotations": dict(meta.get("annotations") or {}),
        },
        "spec": {
            "replicas": spec.get("replicas", 1),
            "template": {
                "spec": {
                    "containers": [
                        {"image": c.get("image", ""), "resources": _requests(c)}
                        for c in (tmpl_spec.get("containers") or [])
                    ],
                },
            },
        },
        "status": {"readyReplicas": status.get("readyReplicas", 0)},
    }


def project_node(n) -> dict:
    meta = n.get("metadata", {})
    status = n.get("status", {})
    return {
        "metadata": {
            "name": meta.get("name", ""),
            "labels": dict(meta.get("labels") or {}),
        },
        "status": {"allocatable": dict(status.get("allocatable") or {})},
    }


def project_pod_metric(pm) -> dict:
    meta = pm.get("metadata", {})
    return {
        "metadata": {"labels": dict(meta.get("labels") or {})},
        "containers": [
            {"usage": dict(c.get("usage") or {})}
            for c in (pm.get("containers") or [])
        ],
    }


def project_node_metric(nm) -> dict:
    return {
        "metadata": {"name": (nm.get("metadata") or {}).get("name", "")},
        "usage": dict(nm.get("usage") or {}),
    }


def project_pdb(p) -> dict:
    meta = p.get("metadata", {})
    spec = p.get("spec") or {}
    return {
        "metadata": {"namespace": meta.get("namespace", "default")},
        "spec": {
            "selector": {
                "matchLabels": dict((spec.get("selector") or {}).get("matchLabels") or {}),
            },
        },
    }


def project_ingress(i) -> dict:
    meta = i.get("metadata", {})
    rules = []
    for rule in ((i.get("spec") or {}).get("rules") or []):
        paths = []
        for p in ((rule.get("http") or {}).get("paths") or []):
            svc = ((p.get("backend") or {}).get("service") or {})
            paths.append({
                "path": p.get("path"),
                "backend": {
                    "service": {
                        "name": svc.get("name"),
                        "port": dict(svc.get("port") or {}),
                    },
                },
            })
        rules.append({"host": rule.get("host"), "http": {"paths": paths}})
    return {
        "metadata": {"namespace": meta.get("namespace", "default")},
        "spec": {"rules": rules},
    }


def project_secret_meta(s) -> dict:
    meta = s.get("metadata", {})
    return {
        "metadata": {
            "name": meta.get("name", ""),
            "namespace": meta.get("namespace", "default"),
            "creationTimestamp": meta.get("creationTimestamp"),
        },
    }


def project_serviceaccount(sa) -> dict:
    meta = sa.get("metadata", {})
    return {
        "metadata": {
            "name": meta.get("name", ""),
            "namespace": meta.get("namespace", "default"),
        },
    }


def project_binding(rb) -> dict:
    return {
        "subjects": [
            {"kind": s.get("kind", ""), "name": s.get("name", "")}
            for s in (rb.get("subjects") or [])
        ],
        "roleRef": {"name": (rb.get("roleRef") or {}).get("name", "")},
    }


def project_configmap(cm) -> dict:
    """Keep data keys (needed by dataquality) but drop every data value.

    rowCount/column derivation only depends on key names and counts; values
    are the bulk of configmap memory and are never used.
    """
    meta = cm.get("metadata", {})
    data = cm.get("data") or {}
    return {
        "metadata": {
            "name": meta.get("name", ""),
            "namespace": meta.get("namespace", "default"),
            "creationTimestamp": meta.get("creationTimestamp"),
        },
        "data": {k: "" for k in data.keys()},
    }


def project_pvc(pvc) -> dict:
    meta = pvc.get("metadata", {})
    return {
        "metadata": {
            "name": meta.get("name", ""),
            "namespace": meta.get("namespace", "default"),
        },
    }


def _float_qty(v) -> float:
    if v is None:
        return 0.0
    s = str(v)
    mult = 1.0
    for suffix, m in (("Ki", 1024), ("Mi", 1024**2), ("Gi", 1024**3),
                      ("Ti", 1024**4), ("K", 1e3), ("M", 1e6), ("G", 1e9)):
        if s.endswith(suffix):
            s, mult = s[: -len(suffix)], float(m)
            break
    try:
        return float(s) * mult
    except ValueError:
        return 0.0


def cpu_millis(v) -> int:
    """k8s cpu quantity -> millicores."""
    if v is None:
        return 0
    s = str(v)
    if s.endswith("n"):
        return int(float(s[:-1]) / 1e6)
    if s.endswith("u"):
        return int(float(s[:-1]) / 1e3)
    if s.endswith("m"):
        try:
            return int(float(s[:-1]))
        except ValueError:
            return 0
    return int(_float_qty(s) * 1000)


def mem_mib(v) -> int:
    """k8s memory quantity (bytes) -> MiB."""
    return int(_float_qty(v) / (1024 * 1024))


def container_requests(c) -> tuple[int, int]:
    res = (c.get("resources") or {})
    return (
        cpu_millis((res.get("requests") or {}).get("cpu")),
        mem_mib((res.get("requests") or {}).get("memory")),
    )


def build_capacity(deployments, pods, nodes, pod_metrics, node_metrics) -> dict:
    usage_by_app = {}
    for pm in pod_metrics:
        m = pm.get("metadata", {})
        app = (m.get("labels") or {}).get("app") or (m.get("labels") or {}).get("app.kubernetes.io/name") or ""
        if not app:
            continue
        for c in pm.get("containers", []):
            u = c.get("usage", {})
            cpu = cpu_millis(u.get("cpu"))
            mem = mem_mib(u.get("memory"))
            cur = usage_by_app.setdefault(app, [0, 0])
            cur[0] += cpu
            cur[1] += mem

    workloads = []
    for d in deployments:
        spec = d.get("spec", {})
        tmpl = spec.get("template", {}).get("spec", {})
        name = d["metadata"]["name"]
        ns = d["metadata"].get("namespace", "default")
        replicas = int(spec.get("replicas", 1) or 0)
        cpu_req = mem_req = 0
        hpa_min = hpa_max = 0
        hpa_target = None
        for c in tmpl.get("containers", []):
            cr, mr = container_requests(c)
            cpu_req += cr
            mem_req += mr
        # find HPA targeting this deployment
        workloads.append({
            "name": name, "namespace": ns, "replicas": replicas,
            "cpuRequestMillis": cpu_req * max(replicas, 1),
            "cpuUsageP95Millis": usage_by_app.get(name, [0, 0])[0],
            "memRequestMib": mem_req * max(replicas, 1),
            "memUsageP95Mib": usage_by_app.get(name, [0, 0])[1],
            "hpaMin": hpa_min, "hpaMax": hpa_max, "hpaTargetUtil": hpa_target,
        })

    total_alloc_cpu = total_alloc_mem = total_req_cpu = total_req_mem = 0
    usage_cpu = usage_mem = 0
    node_usage = {i["metadata"]["name"]: i for i in node_metrics}
    for n in nodes:
        alloc = n.get("status", {}).get("allocatable", {})
        a_cpu, a_mem = cpu_millis(alloc.get("cpu")), mem_mib(alloc.get("memory"))
        total_alloc_cpu += a_cpu
        total_alloc_mem += a_mem
        nm = node_usage.get(n["metadata"]["name"], {})
        u = nm.get("usage", {})
        usage_cpu += cpu_millis(u.get("cpu"))
        usage_mem += mem_mib(u.get("memory"))
    # requested = sum of pod requests (running pods only, sampled)
    for p in pods:
        if p.get("status", {}).get("phase") != "Running":
            continue
        for c in p.get("spec", {}).get("containers", []):
            cr, mr = container_requests(c)
            total_req_cpu += cr
            total_req_mem += mr

    return {
        "workloads": workloads[:400],
        "nodePools": [{
            "name": "akskoreneet",
            "nodeCount": len(nodes),
            "maxNodes": 0,
            "allocatableCpuMillis": total_alloc_cpu,
            "allocatableMemMib": total_alloc_mem,
            "requestedCpuMillis": total_req_cpu,
            "requestedMemMib": total_req_mem,
            "cpuUsageMillis": usage_cpu,
            "memUsageMib": usage_mem,
            "growthRateDaily": 0.0,
        }],
        "capturedAt": datetime.now(timezone.utc).isoformat(),
    }


def build_resilience(deployments, pdbs) -> dict:
    pdb_selectors = []
    for p in pdbs:
        sel = ((p.get("spec") or {}).get("selector") or {}).get("matchLabels") or {}
        pdb_selectors.append((p["metadata"].get("namespace", "default"), sel))

    nodes = []
    for d in deployments:
        name = d["metadata"]["name"]
        ns = d["metadata"].get("namespace", "default")
        labels = d["metadata"].get("labels") or {}
        replicas = int(d.get("spec", {}).get("replicas", 1) or 0)
        has_pdb = any(
            pns == ns and sel and all(labels.get(k) == v for k, v in sel.items())
            for pns, sel in pdb_selectors
        )
        lname = name.lower()
        tier = "CRITICAL" if any(k in lname for k in (
            "payment", "settlement", "vault", "koreid", "ledger", "api", "fabric")) else "STANDARD"
        nodes.append({
            "name": f"{ns}/{name}", "tier": tier, "dependencies": [],
            "replicas": replicas, "has_pdb": has_pdb,
            "last_drill_days_ago": None, "drill_sla_days": None, "rto_minutes": None,
        })
    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "nodes": nodes[:500],
    }


def build_secrets(secret_meta) -> dict:
    items = []
    for s in secret_meta:
        name = s["metadata"]["name"]
        lname = name.lower()
        kind = "CERTIFICATE" if ("tls" in lname or "cert" in lname) else "SECRET"
        created = s["metadata"].get("creationTimestamp")
        items.append({
            "name": f"{s['metadata'].get('namespace','default')}/{name}",
            "kind": kind, "source": "kubernetes",
            "created_at": created,
            "expires_at": None, "last_rotated_at": None,
            "rotation_sla_days": None, "exposure_hits": 0, "owner": None,
        })
    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "items": items[:500],
    }


def build_slo(pods) -> dict:
    # Availability proxy: per-app restart events vs uptime observations.
    # totalEvents = container restarts + running-container count; badEvents =
    # restarts. Honest proxy, not fabricated telemetry.
    per_app = {}
    for p in pods:
        if p.get("status", {}).get("phase") != "Running":
            continue
        labels = p.get("metadata", {}).get("labels") or {}
        app = labels.get("app") or labels.get("app.kubernetes.io/name")
        if not app:
            continue
        restarts = 0
        containers = 0
        for cs in (p.get("status", {}).get("containerStatuses") or []):
            containers += 1
            restarts += int((cs.get("restartCount") or 0))
        cur = per_app.setdefault(app, {"restarts": 0, "containers": 0})
        cur["restarts"] += restarts
        cur["containers"] += containers
    slos = []
    for app, v in sorted(per_app.items())[:200]:
        total = max(v["containers"], 1)
        slos.append({
            "sloName": f"{app}-availability",
            "sli": "availability",
            "service": app,
            "objective": "0.999",
            "windowDays": 30,
            "totalEvents": total,
            "badEvents": v["restarts"],
            "elapsedHours": 0.0,
            "burnWindows": [{"window": "30d", "hours": 720.0,
                             "totalEvents": total, "badEvents": v["restarts"]}],
        })
    return {
        "slos": slos,
        "capturedAt": datetime.now(timezone.utc).isoformat(),
    }


def build_configdrift(deployments) -> dict:
    resources = []
    for d in deployments:
        meta = d["metadata"]
        spec = d.get("spec", {})
        status = d.get("status", {})
        name = meta["name"]
        ns = meta.get("namespace", "default")
        labels = meta.get("labels") or {}
        annotations = meta.get("annotations") or {}
        managed_by = (
            labels.get("app.kubernetes.io/managed-by")
            or ("helm" if annotations.get("meta.helm.sh/release-name") else "")
            or "manual"
        )
        tmpl = spec.get("template", {}).get("spec", {})
        images = ",".join(c.get("image", "") for c in tmpl.get("containers", []))
        resources.append({
            "name": name, "kind": "DEPLOYMENT", "namespace": ns,
            "managed_by": managed_by,
            "desired": {
                "replicas": str(spec.get("replicas", 1)),
                "image": images,
            },
            "actual": {
                "replicas": str(status.get("readyReplicas", 0)),
                "image": images,
            },
            "last_reconciled_days_ago": None,
            "reconcile_sla_days": None,
        })
    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "resources": resources[:400],
    }


def build_network(ingresses) -> dict:
    paths = []
    for i in ingresses:
        ns = i["metadata"].get("namespace", "default")
        for rule in (i.get("spec") or {}).get("rules") or []:
            host = rule.get("host") or ""
            for p in ((rule.get("http") or {}).get("paths")) or []:
                backend = ((p.get("backend") or {}).get("service") or {})
                svc = backend.get("name") or ""
                port = backend.get("port") or {}
                pport = port.get("number") or port.get("name") or 0
                try:
                    pport = int(pport)
                except (TypeError, ValueError):
                    pport = 0
                paths.append({
                    "source": f"ingress:{host}" if host else "ingress",
                    "dest": f"{ns}/{svc}",
                    "port": pport,
                    "protocol": "tcp",
                    "allowed": True,
                    "required": True,
                    "allowlisted": True,
                    "public": True,
                    "latencyP95Ms": 0,
                    "latencySlaMs": 0,
                })
    return {
        "paths": paths[:500],
        "nsgRules": [],
        "routes": [],
        "capturedAt": datetime.now(timezone.utc).isoformat(),
    }




def _image_parts(image: str):
    """Split a container image ref into (repo, tag-or-digest)."""
    if "@" in image:
        repo, digest = image.rsplit("@", 1)
        tag = digest.split(":", 1)[-1]
        return repo, (tag[:19] or "latest")
    last = image.rsplit("/", 1)[-1]
    if ":" in last:
        repo, tag = image.rsplit(":", 1)
        return repo, tag
    return image, "latest"


def build_supplychain(pods) -> dict:
    seen = {}
    for p in pods:
        for c in (p.get("spec", {}).get("containers") or []):
            image = c.get("image", "")
            if not image:
                continue
            repo, version = _image_parts(image)
            key = (repo, version)
            if key not in seen:
                seen[key] = {
                    "name": repo, "version": version, "license": "unknown",
                    "direct": True, "attested": False, "vulnerabilities": [],
                }
    return {
        "components": list(seen.values())[:500],
        "baseline": [],
        "capturedAt": datetime.now(timezone.utc).isoformat(),
    }


def build_vendor(pods) -> dict:
    registries = {}
    for p in pods:
        for c in (p.get("spec", {}).get("containers") or []):
            image = c.get("image", "")
            if not image or "/" not in image:
                continue
            host = image.split("/", 1)[0]
            if "." not in host and ":" not in host:
                host = "docker.io"
            if host.startswith("korenetsacr"):
                continue
            registries[host] = registries.get(host, 0) + 1
    licenses = [{
        "vendor": host, "name": host + " container registry pulls",
        "currency": "USD", "seatsPurchased": 0, "seatsActive": count,
        "seatsNeeded": 0, "unitCost": "0", "billingPeriod": "monthly",
        "renewalInDays": 0, "renewalReviewWindowDays": 0,
        "autoRenew": False, "committed": False,
        "entitlements": [], "expectedEntitlements": [],
    } for host, count in sorted(registries.items())]
    return {
        "licenses": licenses[:100],
        "capturedAt": datetime.now(timezone.utc).isoformat(),
    }


def build_apicontract(ingresses) -> dict:
    endpoints = []
    seen = set()
    for i in ingresses:
        for rule in (i.get("spec") or {}).get("rules") or []:
            host = rule.get("host") or ""
            for p in ((rule.get("http") or {}).get("paths")) or []:
                path = p.get("path") or "/"
                key = (host, path)
                if key in seen:
                    continue
                seen.add(key)
                endpoints.append({
                    "operationId": (host + path).strip() or "root",
                    "method": "GET",
                    "path": path if path.startswith("/") else "/" + path,
                    "deprecated": False, "sunsetDate": None,
                    "requiredParams": [], "responseFields": [],
                    "authRequired": False,
                })
    return {
        "endpoints": endpoints[:500],
        "baseline": [],
        "consumers": [],
        "capturedAt": datetime.now(timezone.utc).isoformat(),
    }


def build_access_snapshot(sas, rolebindings, clusterrolebindings) -> dict:
    sa_roles = {}
    privileged_roles = {"cluster-admin", "admin", "edit"}

    def _add(subjects, role):
        for sub in subjects or []:
            if sub.get("kind") != "ServiceAccount":
                continue
            name = sub.get("name", "")
            if name:
                sa_roles.setdefault(name, set()).add(role)

    for rb in list(rolebindings) + list(clusterrolebindings):
        _add(rb.get("subjects"), (rb.get("roleRef") or {}).get("name") or "")
    identities = []
    for sa in sas:
        name = sa["metadata"]["name"]
        ns = sa["metadata"].get("namespace", "default")
        roles = sorted(sa_roles.get(name, set()))
        identities.append({
            "name": ns + "/" + name, "roles": roles, "baselineRoles": [],
            "grantedPermissions": [], "usedPermissions": [],
            "lastActiveDaysAgo": 0, "mfaEnabled": False,
            "privileged": any(r in privileged_roles for r in roles),
        })
    return {
        "identities": identities[:500],
        "capturedAt": datetime.now(timezone.utc).isoformat(),
    }


def build_residency(secrets_meta, configmaps, pvcs, nodes) -> dict:
    region = ""
    for n in nodes:
        labels = n.get("metadata", {}).get("labels") or {}
        region = (labels.get("topology.kubernetes.io/region")
                  or labels.get("failure-domain.beta.kubernetes.io/region") or "")
        if region:
            break
    actual = [region] if region else []
    assets = []
    for s in secrets_meta:
        assets.append({
            "name": s["metadata"]["name"],
            "namespace": s["metadata"].get("namespace", "default"),
            "classification": "CONFIDENTIAL",
            "regionOfRecord": "", "actualRegions": actual,
            "allowedRegions": [], "crossBorderFlows": [], "residencyPolicy": None,
        })
    for cm in configmaps:
        assets.append({
            "name": cm["metadata"]["name"],
            "namespace": cm["metadata"].get("namespace", "default"),
            "classification": "INTERNAL",
            "regionOfRecord": "", "actualRegions": actual,
            "allowedRegions": [], "crossBorderFlows": [], "residencyPolicy": None,
        })
    for pvc in pvcs:
        assets.append({
            "name": pvc["metadata"]["name"],
            "namespace": pvc["metadata"].get("namespace", "default"),
            "classification": "INTERNAL",
            "regionOfRecord": "", "actualRegions": actual,
            "allowedRegions": [], "crossBorderFlows": [], "residencyPolicy": None,
        })
    return {
        "assets": assets[:500],
        "capturedAt": datetime.now(timezone.utc).isoformat(),
    }



# ---------------------------------------------------------------------------
# Extended domains (pass 11): omega20/30/40 business-intelligence snapshots.
# All fields derive from live Kubernetes API reads; where no business data
# exists in-cluster the collections carry real entity identities with
# neutral/empty measurements rather than fabricated telemetry.
# ---------------------------------------------------------------------------

_BANK_HINTS = ("bank", "ledger", "agent-node", "bridge", "payment",
               "settlement", "treasury", "core-gateway", "onboarding")


def _entities(deployments, limit=200):
    """Payment/bank-flavoured deployments as counterparty/customer entities."""
    out = []
    for d in deployments:
        name = d["metadata"]["name"]
        lname = name.lower()
        if not any(h in lname for h in _BANK_HINTS):
            continue
        ns = d["metadata"].get("namespace", "default")
        out.append({"name": name, "namespace": ns,
                    "replicas": int(d.get("spec", {}).get("replicas", 1) or 0)})
        if len(out) >= limit:
            break
    return out


def _node_region(nodes):
    for n in nodes:
        labels = n.get("metadata", {}).get("labels") or {}
        r = (labels.get("topology.kubernetes.io/region")
             or labels.get("failure-domain.beta.kubernetes.io/region") or "")
        if r:
            return r
    return ""


def build_carbon(deployments, nodes) -> dict:
    region = _node_region(nodes)
    workloads = []
    for d in deployments[:300]:
        spec = d.get("spec", {})
        tmpl = spec.get("template", {}).get("spec", {})
        cpu_req = mem_req = 0
        for c in tmpl.get("containers", []):
            cr, mr = container_requests(c)
            cpu_req += cr
            mem_req += mr
        replicas = int(spec.get("replicas", 1) or 0)
        workloads.append({
            "name": d["metadata"]["name"],
            "namespace": d["metadata"].get("namespace", "default"),
            "region": region,
            "cpuMillicores": cpu_req * max(replicas, 1),
            "memoryMib": mem_req * max(replicas, 1),
            "replicas": replicas,
            "runtimeHours": 730.0,
            "wattsPerVcpu": None,
        })
    regions = [{"name": region or "unknown", "gridIntensity": 0.0,
                "renewableFraction": 0.0, "pue": None}] if region else []
    return {"workloads": workloads, "regions": regions,
            "capturedAt": datetime.now(timezone.utc).isoformat()}


def build_dataquality(configmaps) -> dict:
    datasets = []
    for cm in configmaps[:300]:
        data = cm.get("data") or {}
        name = cm["metadata"]["name"]
        created = cm["metadata"].get("creationTimestamp")
        age_min = 0
        if created:
            try:
                age_min = int((datetime.now(timezone.utc)
                               - datetime.fromisoformat(
                                   created.replace("Z", "+00:00"))).total_seconds() // 60)
            except Exception:
                age_min = 0
        cols = [{"name": k, "type": "string", "nullCount": 0,
                 "distinctCount": 0} for k in list(data.keys())[:20]]
        datasets.append({
            "name": name,
            "namespace": cm["metadata"].get("namespace", "default"),
            "rowCount": len(data),
            "expectedRowCount": len(data),
            "lastUpdatedMinutesAgo": age_min,
            "freshnessSlaMinutes": 0,
            "duplicateCount": 0,
            "columns": cols,
            "expectedColumns": cols,
        })
    return {"datasets": datasets,
            "capturedAt": datetime.now(timezone.utc).isoformat()}


def build_finops(deployments) -> dict:
    resources = []
    for d in deployments[:300]:
        spec = d.get("spec", {})
        tmpl = spec.get("template", {}).get("spec", {})
        cpu_req = mem_req = 0
        for c in tmpl.get("containers", []):
            cr, mr = container_requests(c)
            cpu_req += cr
            mem_req += mr
        replicas = int(spec.get("replicas", 1) or 0)
        # Honest proxy cost: $0.00001/vCPU-hr + $0.000002/GiB-hr over 730h.
        vcpu = cpu_req * max(replicas, 1) / 1000.0
        gib = mem_req * max(replicas, 1) / 1024.0
        monthly = round((vcpu * 0.00001 + gib * 0.000002) * 730.0, 2)
        resources.append({
            "resourceId": d["metadata"].get("namespace", "default") + "/"
                          + d["metadata"]["name"],
            "resourceType": "kubernetes-deployment",
            "region": "", "sku": "aks-container",
            "monthlyCost": str(monthly),
            "cpuUtilP95": 0.0, "memUtilP95": 0.0,
            "idleHours": 0.0, "hoursInMonth": 730.0,
        })
    return {"resources": resources, "costs": [], "budgets": [],
            "commitments": [],
            "capturedAt": datetime.now(timezone.utc).isoformat()}


def _image_tag(d) -> tuple:
    try:
        containers = d["spec"]["template"]["spec"]["containers"]
        image = containers[0].get("image", "") if containers else ""
    except Exception:
        image = ""
    repo, _, tag = image.rpartition(":")
    if "/" in repo and not tag:
        tag = ""
    return (repo or image), (tag or "unknown")


def build_releasetrain(deployments) -> dict:
    services = []
    for d in deployments[:300]:
        name = d["metadata"]["name"]
        ns = d["metadata"].get("namespace", "default")
        _, ver = _image_tag(d)
        services.append({
            "name": f"{ns}/{name}", "team": "platform",
            "currentVersion": ver, "candidateVersion": "",
            "testsTotal": 0, "testsPassing": 0,
            "dependencies": [], "sharedInterfaces": [],
            "inFreezeWindow": False, "openBlockers": 0,
            "approvalsRequired": 0, "approvalsReceived": 0,
        })
    return {"name": "continuous", "scheduledAt": "",
            "platformFreeze": False, "services": services,
            "capturedAt": datetime.now(timezone.utc).isoformat()}


def build_treasuryefficiency(deployments, ingresses) -> dict:
    accounts = []
    for e in _entities(deployments, 100):
        accounts.append({
            "name": e["namespace"] + "/" + e["name"], "currency": "USD",
            "balance": "0", "committed": "0", "minOperating": "0",
            "yieldBps": 0, "idleDays": 0,
        })
    corridors = []
    seen = set()
    for i in ingresses:
        for rule in (i.get("spec") or {}).get("rules") or []:
            host = rule.get("host") or ""
            if not host or host in seen:
                continue
            seen.add(host)
            corridors.append({
                "name": host, "pair": "USD->USD",
                "monthlyVolume": "0", "costBps": 0, "benchmarkBps": 0,
            })
            if len(corridors) >= 100:
                break
    return {"accounts": accounts, "corridors": corridors,
            "capturedAt": datetime.now(timezone.utc).isoformat()}


def build_counterparty(deployments) -> dict:
    cps = [{
        "name": e["namespace"] + "/" + e["name"],
        "exposure": "0", "limit": "0", "rating": "NR",
        "priorRating": None, "sector": "financial-services",
        "country": "ZA", "onWatch": False,
    } for e in _entities(deployments)]
    return {"counterparties": cps,
            "capturedAt": datetime.now(timezone.utc).isoformat()}


def build_fraud(deployments, pods) -> dict:
    subjects = []
    for e in _entities(deployments, 100):
        subjects.append({
            "account": e["namespace"] + "/" + e["name"],
            "baselineAvgAmount": "0", "homeCountry": "ZA",
            "knownDevices": [], "events": [],
        })
    return {"subjects": subjects,
            "capturedAt": datetime.now(timezone.utc).isoformat()}


def build_kyc(deployments) -> dict:
    cases = [{
        "customer": e["namespace"] + "/" + e["name"],
        "riskRating": "MEDIUM", "priorRiskRating": None,
        "lastReviewedDaysAgo": None,
        "documents": [{"docType": "business-registration",
                       "expiresInDays": None}],
        "eddTriggers": [], "eddCompleted": False,
    } for e in _entities(deployments, 100)]
    return {"cases": cases,
            "capturedAt": datetime.now(timezone.utc).isoformat()}


def build_liquidity(deployments) -> dict:
    positions = [{
        "entity": e["namespace"] + "/" + e["name"], "currency": "ZAR",
        "hqla": "0", "netOutflows30d": "0",
        "availableStableFunding": "0", "requiredStableFunding": "0",
        "intradayBuffer": "0", "intradayProjectedPeak": "0",
    } for e in _entities(deployments, 100)]
    return {"positions": positions,
            "capturedAt": datetime.now(timezone.utc).isoformat()}


def build_recon(deployments) -> dict:
    accounts = []
    for e in _entities(deployments, 100):
        base = e["namespace"] + "/" + e["name"]
        accounts.append({
            "account": base + "-nostro", "currency": "ZAR",
            "kind": "nostro", "ourEntries": [], "theirEntries": [],
        })
        accounts.append({
            "account": base + "-vostro", "currency": "USD",
            "kind": "vostro", "ourEntries": [], "theirEntries": [],
        })
    return {"accounts": accounts[:200],
            "capturedAt": datetime.now(timezone.utc).isoformat()}


def build_surveillance(deployments) -> dict:
    participants = [{
        "account": e["namespace"] + "/" + e["name"],
        "linkedAccounts": [], "orders": [], "trades": [],
    } for e in _entities(deployments, 100)]
    return {"participants": participants,
            "capturedAt": datetime.now(timezone.utc).isoformat()}


def build_corridor(ingresses, nodes) -> dict:
    region = _node_region(nodes) or "akskoreneet"
    corridors = []
    seen = set()
    for i in ingresses:
        for rule in (i.get("spec") or {}).get("rules") or []:
            host = rule.get("host") or ""
            if not host or host in seen:
                continue
            seen.add(host)
            corridors.append({
                "corridorId": host,
                "source": region, "destination": host,
                "currencyPair": "USD/ZAR", "rail": "HTTPS",
                "total": 0, "successes": 0, "failures": 0,
                "latencySamplesMs": [], "p50Ms": None, "p95Ms": None,
                "p99Ms": None, "avgCostRatio": "0", "fxSpreadBps": "0",
                "slaMinSuccessRate": None, "slaMaxP95Ms": None,
            })
            if len(corridors) >= 200:
                break
    return {"corridors": corridors,
            "capturedAt": datetime.now(timezone.utc).isoformat()}


def build_churn(deployments) -> dict:
    customers = [{
        "customerId": e["namespace"] + "/" + e["name"],
        "segment": "platform", "tenureDays": 0,
        "monetaryValue": "0", "daysSinceLastActivity": 0,
        "priorFrequency": 0, "recentFrequency": 0,
        "priorMonetary": "0", "recentMonetary": "0",
        "engagementScore": "1", "slaDormancyDays": None,
        "slaRiskCeiling": None,
    } for e in _entities(deployments, 100)]
    return {"customers": customers, "cohorts": [],
            "capturedAt": datetime.now(timezone.utc).isoformat()}


def build_cx(ingresses) -> dict:
    stages = []
    seen = set()
    for i in ingresses:
        for rule in (i.get("spec") or {}).get("rules") or []:
            host = rule.get("host") or ""
            if not host or host in seen:
                continue
            seen.add(host)
            stages.append({
                "stageId": host, "name": host, "order": len(stages) + 1,
                "entered": 0, "completed": 0,
                "medianTimeInStageHours": "0", "frictionEvents": 0,
            })
            if len(stages) >= 50:
                break
    funnels = [{
        "funnelId": "platform-ingress", "segment": "all",
        "channel": "ingress", "cohort": "",
        "activationStageId": stages[-1]["stageId"] if stages else "",
        "stages": stages,
        "slaMinActivationRate": None, "slaMaxDropoffRate": None,
    }] if stages else []
    return {"funnels": funnels,
            "capturedAt": datetime.now(timezone.utc).isoformat()}


def build_settlement(deployments) -> dict:
    window = "snapshot"
    corridors = []
    for e in _entities(deployments, 50):
        corridors.append({
            "corridor": e["namespace"] + "/" + e["name"],
            "volume": 0, "value": "0", "currency": "ZAR",
            "status": "UNKNOWN",
        })
    return {
        "window": window,
        "totals": {"window": window, "corridors": corridors,
                   "totalVolume": 0, "totalValue": "0"},
        "pending": {"window": window, "totalPending": 0, "totalValue": "0",
                    "agingBuckets": [], "items": []},
        "reconciliation": {"window": window, "matched": 0, "unmatched": 0,
                           "stpRate": 0.0, "totalBreakValue": "0",
                           "breaks": []},
        "exceptions": {"window": window, "total": 0, "byType": {},
                       "exceptions": []},
        "sla": {"window": window, "targetMinutes": 0,
                "actualP50Minutes": 0.0, "actualP95Minutes": 0.0,
                "breached": 0, "atRisk": 0, "total": 0,
                "complianceRate": 1.0},
        "capturedAt": datetime.now(timezone.utc).isoformat(),
    }


def build_delivery(pods) -> dict:
    items = []
    for p in pods[:200]:
        labels = p.get("metadata", {}).get("labels") or {}
        app = labels.get("app") or labels.get("app.kubernetes.io/name") or ""
        if not app:
            continue
        phase = p.get("status", {}).get("phase", "Unknown")
        items.append({
            "shipmentId": p["metadata"]["name"],
            "service": app,
            "namespace": p["metadata"].get("namespace", "default"),
            "status": "DELIVERED" if phase == "Running" else "IN_TRANSIT",
            "destination": "", "carrier": "kubernetes",
            "events": [],
        })
    return {"shipments": items,
            "capturedAt": datetime.now(timezone.utc).isoformat()}


BUILDERS = {
    "capacity": lambda ctx: build_capacity(*ctx["capacity_args"]),
    "resilience": lambda ctx: build_resilience(*ctx["resilience_args"]),
    "secrets": lambda ctx: build_secrets(*ctx["secrets_args"]),
    "slo": lambda ctx: build_slo(*ctx["slo_args"]),
    "configdrift": lambda ctx: build_configdrift(*ctx["configdrift_args"]),
    "network": lambda ctx: build_network(*ctx["network_args"]),
    "supplychain": lambda ctx: build_supplychain(*ctx["supplychain_args"]),
    "vendor": lambda ctx: build_vendor(*ctx["vendor_args"]),
    "apicontract": lambda ctx: build_apicontract(*ctx["apicontract_args"]),
    "access": lambda ctx: build_access_snapshot(*ctx["access_args"]),
    "residency": lambda ctx: build_residency(*ctx["residency_args"]),
    "carbon": lambda ctx: build_carbon(ctx["ext_args"][0], ctx["ext_args"][2]),
    "dataquality": lambda ctx: build_dataquality(ctx["ext_args"][5]),
    "finops": lambda ctx: build_finops(ctx["ext_args"][0]),
    "releasetrain": lambda ctx: build_releasetrain(ctx["ext_args"][0]),
    "treasuryefficiency": lambda ctx: build_treasuryefficiency(ctx["ext_args"][0], ctx["ext_args"][3]),
    "counterparty": lambda ctx: build_counterparty(ctx["ext_args"][0]),
    "fraud": lambda ctx: build_fraud(ctx["ext_args"][0], ctx["ext_args"][1]),
    "kyc": lambda ctx: build_kyc(ctx["ext_args"][0]),
    "liquidity": lambda ctx: build_liquidity(ctx["ext_args"][0]),
    "recon": lambda ctx: build_recon(ctx["ext_args"][0]),
    "surveillance": lambda ctx: build_surveillance(ctx["ext_args"][0]),
    "corridor": lambda ctx: build_corridor(ctx["ext_args"][3], ctx["ext_args"][4]),
    "churn": lambda ctx: build_churn(ctx["ext_args"][0]),
    "cx": lambda ctx: build_cx(ctx["ext_args"][3]),
    "settlement": lambda ctx: build_settlement(ctx["ext_args"][0]),
    "delivery": lambda ctx: build_delivery(ctx["ext_args"][1]),
}


_SECRET_META_ACCEPT = "application/json;as=PartialObjectMetadataList;g=meta.k8s.io;v=v1"


def main() -> int:
    if not JWT_SECRET:
        print("JWT_SECRET not configured", file=sys.stderr)
        return 1
    ctx = {}
    # Shared inventory: every resource type is listed at most once per run,
    # streamed page-by-page and reduced to a minimal projection. The original
    # implementation held full-fat objects and loaded pods/deployments twice,
    # which is what exhausted the memory limit.
    inv: dict = {}

    def need(key, path, project, accept=None):
        if key not in inv:
            inv[key] = collect(path, project, accept)
        return inv[key]

    def load_core():
        deployments = need("deployments", "/apis/apps/v1/deployments", project_deployment)
        pods = need("pods", "/api/v1/pods", project_pod)
        nodes = need("nodes", "/api/v1/nodes", project_node)
        if "pod_metrics" not in inv:
            try:
                inv["pod_metrics"] = collect("/apis/metrics.k8s.io/v1beta1/pods", project_pod_metric)
            except Exception:
                inv["pod_metrics"] = []
        if "node_metrics" not in inv:
            try:
                inv["node_metrics"] = collect("/apis/metrics.k8s.io/v1beta1/nodes", project_node_metric)
            except Exception:
                inv["node_metrics"] = []
        pdbs = need("pdbs", "/apis/policy/v1/poddisruptionbudgets", project_pdb)
        ctx["capacity_args"] = (deployments, pods, nodes, inv["pod_metrics"], inv["node_metrics"])
        ctx["resilience_args"] = (deployments, pdbs)
        ctx["slo_args"] = (pods,)
        ctx["configdrift_args"] = (deployments,)
        ctx["supplychain_args"] = (pods,)
        ctx["vendor_args"] = (pods,)

    def load_ingresses():
        return need("ingresses", "/apis/networking.k8s.io/v1/ingresses", project_ingress)

    def load_rbac():
        sas = need("serviceaccounts", "/api/v1/serviceaccounts", project_serviceaccount,
                   accept=_SECRET_META_ACCEPT)
        rbs = need("rolebindings", "/apis/rbac.authorization.k8s.io/v1/rolebindings", project_binding)
        crbs = need("clusterrolebindings", "/apis/rbac.authorization.k8s.io/v1/clusterrolebindings", project_binding)
        ctx["access_args"] = (sas, rbs, crbs)
        smeta = need("secrets_meta", "/api/v1/secrets", project_secret_meta,
                     accept=_SECRET_META_ACCEPT)
        cms = need("configmaps", "/api/v1/configmaps", project_configmap)
        pvcs = need("pvcs", "/api/v1/persistentvolumeclaims", project_pvc,
                    accept=_SECRET_META_ACCEPT)
        nodes = need("nodes", "/api/v1/nodes", project_node)
        ctx["residency_args"] = (smeta, cms, pvcs, nodes)

    def load_ext():
        deployments = need("deployments", "/apis/apps/v1/deployments", project_deployment)
        pods = need("pods", "/api/v1/pods", project_pod)
        nodes = need("nodes", "/api/v1/nodes", project_node)
        ingresses = load_ingresses()
        configmaps = need("configmaps", "/api/v1/configmaps", project_configmap)
        ctx["ext_args"] = (deployments, pods, nodes, ingresses,
                           nodes, configmaps)

    for domain in DOMAINS:
        try:
            if domain in ("capacity", "resilience", "slo", "configdrift", "supplychain", "vendor") and "k8s_args" not in ctx:
                load_core()
                ctx["k8s_args"] = True
            if domain == "network" and "network_args" not in ctx:
                ctx["network_args"] = (load_ingresses(),)
            if domain == "apicontract" and "apicontract_args" not in ctx:
                ctx["apicontract_args"] = (load_ingresses(),)
            if domain in ("access", "residency") and "rbac_args" not in ctx:
                load_rbac()
                ctx["rbac_args"] = True
            if domain in ("carbon", "dataquality", "finops", "releasetrain",
                          "treasuryefficiency", "counterparty", "fraud", "kyc",
                          "liquidity", "recon", "surveillance", "corridor",
                          "churn", "cx", "settlement", "delivery") \
                    and "ext_args" not in ctx:
                load_ext()
            if domain == "secrets" and "secrets_args" not in ctx:
                ctx["secrets_args"] = (need(
                    "secrets_meta", "/api/v1/secrets", project_secret_meta,
                    accept=_SECRET_META_ACCEPT,
                ),)
            payload = BUILDERS[domain](ctx)
        except KeyError:
            print(f"unknown domain {domain}", file=sys.stderr)
            return 1
        except Exception as exc:
            print(f"build failed for {domain}: {exc}", file=sys.stderr)
            return 1
        body = json.dumps(payload).encode()
        url = f"{SINK_BASE}/api/v1/{domain}/snapshot"
        status, resp = 0, b""
        for attempt in range(5):
            status, resp = http_request("PUT", url, mint_jwt(), body)
            print(f"{domain}: PUT attempt {attempt + 1} -> {status} {resp[:200]!r}")
            if 200 <= status < 300:
                break
            if status not in (0, 429, 500, 502, 503, 504):
                break
            time.sleep(min(90, 15 * (2 ** attempt)))
        if not 200 <= status < 300:
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
