"""ECO Stress Lab — real ecosystem stress/chaos engine.

Runs live scenarios against the KoreNet estate: non-destructive probes
(latency, load, reachability) and real chaos actions via the Kubernetes API
(pod kill, rollout restart, scale stress, network partition, exec resource
pressure). Every run produces a timeline, measurements and a verdict.

Routes:
  GET  /                       operator console (session-gated by korenet_auth)
  GET  /health, /health/ready
  GET  /api/v1/scenarios       scenario catalog
  GET  /api/v1/targets         deployments discoverable via the k8s API
  POST /api/v1/runs            start a run — destructive scenarios require
                               {"confirm": "<target app>"}
  GET  /api/v1/runs            run list
  GET  /api/v1/runs/<id>       run detail incl. timeline + metrics
  POST /api/v1/runs/<id>/cancel

Every run is human-actioned from the console. The service account's Role
scopes chaos to the namespaces its RoleBindings cover — nothing the SA
cannot reach can be stressed.
"""

from __future__ import annotations

import os as _os
import sys as _sys

_shared = _os.path.join(_os.path.dirname(__file__), "..", "shared")
if _shared not in _sys.path:
    _sys.path.insert(0, _shared)
import json
import logging
import statistics
import threading
import time
import uuid
from collections import OrderedDict
from datetime import datetime, timezone

import requests
import truth_panel  # noqa: E402
from flask import Flask, jsonify, request

from korenet_auth import register_auth  # noqa: E402

try:  # k8s client is required for chaos scenarios; probe scenarios work without it
    from kubernetes import client as _k8s_client
    from kubernetes import config as _k8s_config
    from kubernetes.stream import stream as _k8s_stream

    _K8S_OK = True
except Exception:  # pragma: no cover
    _K8S_OK = False

logging.basicConfig(format="%(asctime)s %(levelname)s %(message)s", level=logging.INFO)
log = logging.getLogger("ecostress-lab")

app = Flask(__name__)
try:
    from ux_enhancements import register_ux  # noqa: E402

    register_ux(app, service_name="Ecostress Lab")
except Exception:  # pragma: no cover
    pass
register_auth(app, service_name="Eco Stress Lab · ecostress.korenet.cloud")
try:
    from apex_elite_control_plane import register_apex_elite  # noqa: E402

    register_apex_elite(app, "ecostress-lab")
except Exception:  # pragma: no cover
    pass

DEFAULT_NS = _os.environ.get("ECOSTRESS_DEFAULT_NAMESPACE", "default")
PROBE_TIMEOUT = float(_os.environ.get("ECOSTRESS_PROBE_TIMEOUT", "5"))
RUNS_FILE = _os.environ.get("ECOSTRESS_RUNS_FILE", "/tmp/ecostress-runs.jsonl")
MAX_RUNS = 200
MAX_CONCURRENT = 4

# ---------------------------------------------------------------- catalog ---
# param spec: name -> {label, type(text|int|float|select), required, default, opts}
SCENARIOS = [
    {
        "id": "http-latency",
        "name": "HTTP latency probe",
        "category": "probe",
        "destructive": False,
        "desc": "Sequential timed requests — p50/p95/max latency and error rate.",
        "params": {
            "requests": {"label": "Request count", "type": "int", "default": 20},
        },
    },
    {
        "id": "http-load",
        "name": "Concurrent load burst",
        "category": "probe",
        "destructive": False,
        "desc": "N workers hammering the target for a duration — throughput, "
        "latency spread and failure rate under load.",
        "params": {
            "workers": {"label": "Concurrent workers", "type": "int", "default": 8},
            "durationSec": {"label": "Duration (s)", "type": "int", "default": 20},
        },
    },
    {
        "id": "pod-kill",
        "name": "Pod kill",
        "category": "chaos",
        "destructive": True,
        "desc": "Deletes N pods of the target app, then measures impact and "
        "time-to-recovery against its health endpoint.",
        "params": {
            "killCount": {"label": "Pods to kill", "type": "int", "default": 1},
            "recoveryBudgetSec": {
                "label": "Recovery budget (s)",
                "type": "int",
                "default": 120,
            },
        },
    },
    {
        "id": "deploy-restart",
        "name": "Rollout restart",
        "category": "chaos",
        "destructive": True,
        "desc": "kubectl rollout restart equivalent — annotates the deployment "
        "template, measures availability through the cycle.",
        "params": {
            "recoveryBudgetSec": {
                "label": "Recovery budget (s)",
                "type": "int",
                "default": 180,
            },
        },
    },
    {
        "id": "scale-stress",
        "name": "Scale stress",
        "category": "chaos",
        "destructive": True,
        "desc": "Scales the deployment up or down for a hold period, then "
        "restores the original replica count.",
        "params": {
            "replicas": {"label": "Target replicas", "type": "int", "required": True},
            "holdSec": {"label": "Hold (s)", "type": "int", "default": 60},
            "recoveryBudgetSec": {
                "label": "Recovery budget (s)",
                "type": "int",
                "default": 180,
            },
        },
    },
    {
        "id": "net-partition",
        "name": "Network partition",
        "category": "chaos",
        "destructive": True,
        "desc": "Applies a deny-all NetworkPolicy to the target app's pods for "
        "a hold period, measures the outage, then removes it.",
        "params": {
            "direction": {
                "label": "Direction",
                "type": "select",
                "opts": ["ingress+egress", "ingress", "egress"],
                "default": "ingress+egress",
            },
            "holdSec": {"label": "Hold (s)", "type": "int", "default": 30},
            "recoveryBudgetSec": {
                "label": "Recovery budget (s)",
                "type": "int",
                "default": 60,
            },
        },
    },
    {
        "id": "cpu-hog",
        "name": "CPU hog (exec)",
        "category": "chaos",
        "destructive": True,
        "desc": "Runs a bounded CPU busy-loop inside the target pod via exec "
        "while probing externally. Best-effort — needs exec rights.",
        "params": {
            "durationSec": {"label": "Duration (s)", "type": "int", "default": 30},
            "workers": {"label": "Busy threads", "type": "int", "default": 2},
        },
    },
    {
        "id": "mem-hog",
        "name": "Memory hog (exec)",
        "category": "chaos",
        "destructive": True,
        "desc": "Allocates a bounded memory block inside the target pod via "
        "exec for a duration. Best-effort — needs exec rights.",
        "params": {
            "megabytes": {"label": "MB to allocate", "type": "int", "default": 128},
            "durationSec": {"label": "Duration (s)", "type": "int", "default": 30},
        },
    },
]
SCENARIO_INDEX = {s["id"]: s for s in SCENARIOS}

# ------------------------------------------------------------ k8s helpers ---
_k8s_lock = threading.Lock()
_core = _apps = _net = None


def _k8s():
    global _core, _apps, _net
    if not _K8S_OK:
        return None
    with _k8s_lock:
        if _core is None:
            try:
                _k8s_config.load_incluster_config()
            except Exception:
                try:
                    _k8s_config.load_kube_config()
                except Exception as e:  # noqa: BLE001
                    log.warning("k8s config unavailable: %s", e)
                    return None
            _core = _k8s_client.CoreV1Api()
            _apps = _k8s_client.AppsV1Api()
            _net = _k8s_client.NetworkingV1Api()
    return (_core, _apps, _net)


def _list_deployments(ns):
    apis = _k8s()
    if apis is None:
        return None
    _, apps, _ = apis
    try:
        return [
            {
                "name": d.metadata.name,
                "namespace": d.metadata.namespace,
                "replicas": d.spec.replicas,
                "ready": d.status.ready_replicas or 0,
                "image": (
                    d.spec.template.spec.containers[0].image.split("/")[-1]
                    if d.spec.template.spec.containers
                    else ""
                ),
            }
            for d in apps.list_namespaced_deployment(ns).items
        ]
    except Exception as e:  # noqa: BLE001
        log.warning("list_deployments %s: %s", ns, e)
        return None


def _pods_for_app(ns, app_label):
    apis = _k8s()
    if apis is None:
        return []
    core, _, _ = apis
    try:
        return core.list_namespaced_pod(ns, label_selector=f"app={app_label}").items
    except Exception as e:  # noqa: BLE001
        log.warning("list pods %s/%s: %s", ns, app_label, e)
        return []


def _deployment(ns, name):
    apis = _k8s()
    if apis is None:
        return None
    _, apps, _ = apis
    try:
        return apps.read_namespaced_deployment(name, ns)
    except Exception:
        return None


def _delete_pods(ns, app_label, count):
    pods = _pods_for_app(ns, app_label)
    if not pods:
        return [], "no pods found for app=" + app_label
    core, _, _ = _k8s()
    killed, errs = [], []
    for p in pods[: max(1, int(count))]:
        try:
            core.delete_namespaced_pod(p.metadata.name, ns)
            killed.append(p.metadata.name)
        except Exception as e:  # noqa: BLE001
            errs.append(f"{p.metadata.name}: {e}")
    return killed, "; ".join(errs) or None


def _restart_deployment(ns, name):
    apis = _k8s()
    _, apps, _ = apis
    body = {
        "spec": {
            "template": {
                "metadata": {
                    "annotations": {
                        "ecostress.korenet.cloud/restartedAt": datetime.now(
                            timezone.utc
                        ).isoformat()
                    }
                }
            }
        }
    }
    apps.patch_namespaced_deployment(name, ns, body)


def _scale_deployment(ns, name, replicas):
    apis = _k8s()
    _, apps, _ = apis
    apps.patch_namespaced_deployment_scale(
        name, ns, {"spec": {"replicas": int(replicas)}}
    )


def _apply_partition(ns, app_label, direction):
    apis = _k8s()
    _, _, net = apis
    name = f"ecostress-partition-{app_label}-{uuid.uuid4().hex[:8]}"
    types, ingress, egress = [], None, None
    if "ingress" in direction:
        types.append("Ingress")
        ingress = []
    if "egress" in direction:
        types.append("Egress")
        egress = []
    pol = _k8s_client.V1NetworkPolicy(
        metadata={
            "name": name,
            "labels": {"app.kubernetes.io/created-by": "ecostress-lab"},
        },
        spec={
            "podSelector": {"matchLabels": {"app": app_label}},
            "policyTypes": types,
        },
    )
    if ingress is not None:
        pol.spec["ingress"] = []
    if egress is not None:
        pol.spec["egress"] = []
    net.create_namespaced_network_policy(ns, pol)
    return name


def _remove_partition(ns, name):
    apis = _k8s()
    if apis is None:
        return
    _, _, net = apis
    try:
        net.delete_namespaced_network_policy(name, ns)
    except Exception as e:  # noqa: BLE001
        log.warning("cleanup netpol %s: %s", name, e)


def _exec_in_pod(ns, pod, command, timeout):
    apis = _k8s()
    if apis is None:
        return "k8s unavailable"
    core, _, _ = apis
    try:
        return _k8s_stream(
            core.connect_get_namespaced_pod_exec,
            pod,
            ns,
            command=command,
            stderr=True,
            stdout=True,
            stdin=False,
            tty=False,
            _request_timeout=timeout,
        )
    except Exception as e:  # noqa: BLE001
        return f"exec refused: {e}"


def _wait_ready(ns, app_label, want, deadline):
    """Poll until at least `want` pods of the app are Ready or deadline hits.
    Returns seconds waited (None on timeout)."""
    core_ready = (
        lambda p: all(  # noqa: E731
            cs.ready for cs in (p.status.container_statuses or [])
        )
        and p.status.phase == "Running"
    )
    t0 = time.time()
    while time.time() < deadline:
        pods = _pods_for_app(ns, app_label)
        if sum(1 for p in pods if core_ready(p)) >= want:
            return round(time.time() - t0, 1)
        time.sleep(2)
    return None


# ---------------------------------------------------------------- probing ---
def probe(url, count=1, timeout=PROBE_TIMEOUT):
    """Timed GETs. Returns {count, ok, errors, latencies:{p50,p95,max,mean}}."""
    lat, errs = [], 0
    for _ in range(max(1, int(count))):
        t0 = time.time()
        try:
            requests.get(url, timeout=timeout)
            lat.append(time.time() - t0)
        except requests.RequestException:
            errs += 1
    lat.sort()
    return {
        "count": int(count),
        "ok": len(lat),
        "errors": errs,
        "errorRate": round(errs / max(1, int(count)), 3),
        "p50": round(statistics.median(lat), 3) if lat else None,
        "p95": round(lat[int(len(lat) * 0.95) - 1] if lat else 0, 3) or None,
        "max": round(lat[-1], 3) if lat else None,
        "mean": round(statistics.fmean(lat), 3) if lat else None,
    }


def load_probe(url, workers, duration, timeout=PROBE_TIMEOUT):
    """Concurrent load burst. Returns aggregate metrics."""
    stop = time.time() + max(1, int(duration))
    stats = {"count": 0, "errors": 0, "lat": []}
    lock = threading.Lock()

    def worker():
        while time.time() < stop:
            t0 = time.time()
            try:
                requests.get(url, timeout=timeout)
                el = time.time() - t0
                with lock:
                    stats["count"] += 1
                    stats["lat"].append(el)
            except requests.RequestException:
                with lock:
                    stats["count"] += 1
                    stats["errors"] += 1

    threads = [
        threading.Thread(target=worker, daemon=True)
        for _ in range(min(32, max(1, int(workers))))
    ]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    lat = sorted(stats["lat"])
    n = max(1, stats["count"])
    return {
        "count": stats["count"],
        "errors": stats["errors"],
        "errorRate": round(stats["errors"] / n, 3),
        "throughput": round(stats["count"] / max(1, int(duration)), 1),
        "p50": round(statistics.median(lat), 3) if lat else None,
        "p95": round(lat[int(len(lat) * 0.95) - 1] if lat else 0, 3) or None,
        "max": round(lat[-1], 3) if lat else None,
    }


# ------------------------------------------------------------------ engine ---
RUNS = OrderedDict()
RUNS_LOCK = threading.Lock()
ACTIVE = threading.Semaphore(MAX_CONCURRENT)


def _runs_persist(run):
    try:
        with open(RUNS_FILE, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(run, default=str) + "\n")
    except OSError:
        pass


def _load_runs():
    try:
        with open(RUNS_FILE, encoding="utf-8") as fh:
            for line in fh:
                try:
                    r = json.loads(line)
                    if r.get("state") in ("RUNNING", "PENDING"):
                        r["state"] = "ABORTED"
                        r["verdict"] = "ABORTED_ON_RESTART"
                    RUNS[r["runId"]] = r
                except (json.JSONDecodeError, KeyError):
                    continue
    except OSError:
        return


def _step(run, phase, detail=None, metrics=None):
    run["timeline"].append(
        {
            "at": datetime.now(timezone.utc).isoformat(),
            "phase": phase,
            "detail": detail,
        }
    )
    if metrics:
        run["metrics"][phase] = metrics
    run["phase"] = phase


def _cancelled(run):
    return run.get("cancelRequested") is True


def _finish(run, verdict, detail=None):
    run["state"] = "CANCELLED" if _cancelled(run) else "DONE"
    run["verdict"] = verdict
    run["finishedAt"] = datetime.now(timezone.utc).isoformat()
    if detail:
        run["timeline"].append(
            {"at": run["finishedAt"], "phase": "verdict", "detail": detail}
        )
    _runs_persist(run)
    ACTIVE.release()


def _run_worker(run):
    sid = run["scenarioId"]
    tgt = run["target"]
    ns = tgt.get("namespace") or DEFAULT_NS
    app_label = tgt.get("app")
    url = (tgt.get("url") or "").strip()
    p = run.get("params") or {}
    run["state"] = "RUNNING"
    run["startedAt"] = datetime.now(timezone.utc).isoformat()
    try:
        if sid == "http-latency":
            _step(run, "probe", f"latency x{p.get('requests', 20)} → {url}")
            m = probe(url, p.get("requests", 20))
            _step(run, "measure", "latency collected", m)
            v = (
                "PASS"
                if m["errorRate"] == 0
                else ("DEGRADED" if m["errorRate"] < 0.5 else "FAIL")
            )
            _finish(run, v, f"errorRate={m['errorRate']} p95={m['p95']}")
            return
        if sid == "http-load":
            _step(
                run,
                "load",
                f"{p.get('workers', 8)} workers x {p.get('durationSec', 20)}s",
            )
            m = load_probe(url, p.get("workers", 8), p.get("durationSec", 20))
            _step(run, "measure", "load collected", m)
            v = (
                "PASS"
                if m["errorRate"] == 0
                else ("DEGRADED" if m["errorRate"] < 0.25 else "FAIL")
            )
            _finish(run, v, f"errorRate={m['errorRate']} rps={m['throughput']}")
            return
        # ---- chaos scenarios need the k8s API + a target app ----
        if _k8s() is None:
            _finish(run, "BLOCKED", "kubernetes client unavailable in this pod")
            return
        if not app_label:
            _finish(run, "BLOCKED", "target.app required for chaos scenarios")
            return
        dep = _deployment(ns, app_label)
        if dep is None:
            _finish(run, "BLOCKED", f"deployment {ns}/{app_label} not reachable")
            return
        orig_replicas = dep.spec.replicas or 1
        baseline = probe(url, 5) if url else None
        if baseline:
            _step(run, "baseline", "pre-action probe", baseline)
        budget = float(p.get("recoveryBudgetSec", 120))
        if sid == "pod-kill":
            killed, err = _delete_pods(ns, app_label, p.get("killCount", 1))
            _step(run, "action", f"deleted pods: {killed} {err or ''}")
            if err and not killed:
                _finish(run, "BLOCKED", err)
                return
        elif sid == "deploy-restart":
            _restart_deployment(ns, app_label)
            _step(run, "action", "rollout restart annotation applied")
        elif sid == "scale-stress":
            _scale_deployment(ns, app_label, p["replicas"])
            _step(run, "action", f"scaled {app_label} → {p['replicas']}")
        elif sid == "net-partition":
            direction = p.get("direction", "ingress+egress")
            pol = _apply_partition(ns, app_label, direction)
            _step(run, "action", f"NetworkPolicy {pol} applied ({direction})")
        elif sid == "cpu-hog":
            pods = _pods_for_app(ns, app_label)
            if not pods:
                _finish(run, "BLOCKED", "no pods to exec into")
                return
            dur = int(p.get("durationSec", 30))
            w = int(p.get("workers", 2))
            out = _exec_in_pod(
                ns,
                pods[0].metadata.name,
                [
                    "python3",
                    "-c",
                    f"import threading,time\n"
                    f"def b():\n t=time.time()+{dur}\n while time.time()<t: pass\n"
                    f"[threading.Thread(target=b).start() for _ in range({w})]\n",
                ],
                timeout=dur + 15,
            )
            _step(
                run,
                "action",
                f"cpu-hog exec on {pods[0].metadata.name}: {str(out)[:200]}",
            )
        elif sid == "mem-hog":
            pods = _pods_for_app(ns, app_label)
            if not pods:
                _finish(run, "BLOCKED", "no pods to exec into")
                return
            mb = int(p.get("megabytes", 128))
            dur = int(p.get("durationSec", 30))
            out = _exec_in_pod(
                ns,
                pods[0].metadata.name,
                [
                    "python3",
                    "-c",
                    f"import time\nx=bytearray({mb}*1024*1024)\ntime.sleep({dur})\n",
                ],
                timeout=dur + 15,
            )
            _step(
                run,
                "action",
                f"mem-hog exec on {pods[0].metadata.name}: {str(out)[:200]}",
            )
        # ---- hold + impact measurement ----
        hold = float(p.get("holdSec", 0) or 0)
        if hold > 0:
            end = time.time() + hold
            while time.time() < end:
                if _cancelled(run):
                    break
                time.sleep(1)
            _step(run, "hold", f"held {hold}s")
        impact = probe(url, 10) if url else None
        if impact:
            _step(run, "impact", "post-action probe", impact)
        # ---- restore + recovery ----
        if sid == "scale-stress":
            _scale_deployment(ns, app_label, orig_replicas)
            _step(run, "restore", f"restored replicas → {orig_replicas}")
        elif sid == "net-partition":
            _remove_partition(ns, pol)
            _step(run, "restore", f"NetworkPolicy {pol} removed")
        want = (
            orig_replicas
            if sid in ("pod-kill", "scale-stress")
            else (len(_pods_for_app(ns, app_label)) or 1)
        )
        deadline = time.time() + budget
        while time.time() < deadline and _cancelled(run):
            break
        rec = _wait_ready(ns, app_label, want, deadline)
        _step(
            run,
            "recovery",
            f"ready={rec}s" if rec is not None else "recovery timed out",
        )
        if _cancelled(run):
            _finish(run, "CANCELLED", "cancelled by operator")
        elif rec is None:
            _finish(run, "FAIL", f"not ready within {budget}s")
        else:
            _finish(run, "PASS", f"recovered in {rec}s")
    except Exception as e:  # noqa: BLE001
        log.exception("run %s failed", run["runId"])
        _finish(run, "ERROR", f"{type(e).__name__}: {e}")


# ------------------------------------------------------------------- views ---
@app.route("/")
def dashboard():
    return TEMPLATE


@app.route("/health")
def health():
    return jsonify(truth_panel.process_health("ecostress-lab"))


@app.route("/health/ready")
def ready():
    return jsonify(
        {
            "status": "ready",
            "service": "ecostress-lab",
            "k8s": _k8s() is not None,
        }
    )


@app.before_request
def _before_req():
    from flask import g
    from flask import request as _req

    g.request_id = _req.headers.get("X-Request-ID") or str(uuid.uuid4())
    if not _req.path.startswith("/health"):
        app.logger.info(
            "request method=%s path=%s rid=%s",
            _req.method,
            _req.path,
            g.request_id,
        )


@app.after_request
def add_security_headers(response):
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "SAMEORIGIN"
    return response


# --------------------------------------------------------------------- api ---
@app.route("/api/v1/scenarios")
def api_scenarios():
    return jsonify({"scenarios": SCENARIOS})


@app.route("/api/v1/targets")
def api_targets():
    ns = request.args.get("namespace", DEFAULT_NS)
    deps = _list_deployments(ns)
    if deps is None:
        return jsonify({"error": "k8s_unavailable", "namespace": ns}), 503
    return jsonify({"namespace": ns, "deployments": deps})


@app.route("/api/v1/runs", methods=["GET"])
def api_runs():
    with RUNS_LOCK:
        return jsonify({"runs": list(RUNS.values())[-100:]})


@app.route("/api/v1/runs/<run_id>", methods=["GET"])
def api_run(run_id):
    r = RUNS.get(run_id)
    return (jsonify(r), 200) if r else (jsonify({"error": "not_found"}), 404)


@app.route("/api/v1/runs/<run_id>/cancel", methods=["POST"])
def api_cancel(run_id):
    r = RUNS.get(run_id)
    if not r:
        return jsonify({"error": "not_found"}), 404
    r["cancelRequested"] = True
    return jsonify({"ok": True})


@app.route("/api/v1/runs", methods=["POST"])
def api_start_run():
    body = request.get_json(silent=True) or {}
    sid = body.get("scenarioId")
    spec = SCENARIO_INDEX.get(sid)
    if spec is None:
        return jsonify({"error": "unknown_scenario", "id": sid}), 404
    tgt = body.get("target") or {}
    params = body.get("params") or {}
    for name, ps in (spec.get("params") or {}).items():
        if ps.get("required") and params.get(name) in (None, ""):
            return jsonify({"error": "missing_param", "param": name}), 400
        params.setdefault(name, ps.get("default"))
    if spec["category"] == "probe" and not (tgt.get("url") or "").strip():
        return jsonify({"error": "target.url required for probe scenarios"}), 400
    if spec["category"] == "chaos":
        app_label = (tgt.get("app") or "").strip()
        if not app_label:
            return jsonify({"error": "target.app required for chaos scenarios"}), 400
        if tgt.get("namespace", DEFAULT_NS) in ("kube-system", "kube-public"):
            return jsonify({"error": "protected_namespace"}), 400
        if body.get("confirm") != app_label:
            return (
                jsonify(
                    {
                        "error": "confirm_required",
                        "detail": "destructive scenario — set confirm to the target app name",
                    }
                ),
                400,
            )
    run = {
        "runId": uuid.uuid4().hex[:12],
        "scenarioId": sid,
        "target": tgt,
        "params": params,
        "state": "PENDING",
        "phase": "queued",
        "createdAt": datetime.now(timezone.utc).isoformat(),
        "timeline": [
            {
                "at": datetime.now(timezone.utc).isoformat(),
                "phase": "queued",
                "detail": f"{sid} on {tgt.get('app') or tgt.get('url')}",
            }
        ],
        "metrics": {},
        "cancelRequested": False,
    }
    if not ACTIVE.acquire(blocking=False):
        return (
            jsonify({"error": "too_many_runs", "max": MAX_CONCURRENT}),
            429,
        )
    RUNS[run["runId"]] = run
    while len(RUNS) > MAX_RUNS:
        RUNS.popitem(last=False)
    threading.Thread(target=_run_worker, args=(run,), daemon=True).start()
    return jsonify(run), 201


# -------------------------------------------------------------------- page ---
TEMPLATE = """<!DOCTYPE html>
<html lang="en"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1.0">
<title>KoreNet ECO STRESS LAB</title><style>
*{margin:0;padding:0;box-sizing:border-box}
body{background:#050810;color:#e6edf3;font-family:'Segoe UI',system-ui,sans-serif;min-height:100vh}
.topbar{background:#0d1117;border-bottom:1px solid #21262d;padding:0 20px;height:52px;display:flex;align-items:center;justify-content:space-between;position:sticky;top:0;z-index:100}
.brand{font-size:15px;font-weight:700;letter-spacing:.5px;color:#00d4aa}
.wrap{max-width:1280px;margin:0 auto;padding:22px 18px}
.card{background:#0d1117;border:1px solid #21262d;border-radius:10px;padding:16px;margin-bottom:14px;overflow:auto}
.card h2{font-size:13px;color:#e6edf3;margin-bottom:12px}
.kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(140px,1fr));gap:10px;margin-bottom:14px}
.kpi{background:#0d1117;border:1px solid #21262d;border-radius:10px;padding:14px}
.kpi b{font-size:24px;display:block}
.kpi span{font-size:11px;color:#6b7280;text-transform:uppercase;letter-spacing:.5px}
table{width:100%;border-collapse:collapse;font-size:12px}
th{text-align:left;color:#6b7280;padding:6px 8px;border-bottom:1px solid #273045;font-weight:600}
td{padding:6px 8px;border-bottom:1px solid #1c2330;vertical-align:top}
.badge{display:inline-block;padding:1px 9px;border-radius:10px;font-size:11px;font-weight:700}
.b-PASS,.b-DONE{background:#0d3b1e;color:#3fb950}.b-FAIL,.b-ERROR{background:#3b0d0d;color:#f85149}
.b-DEGRADED,.b-CANCELLED{background:#3b2a0d;color:#d29922}.b-RUNNING,.b-PENDING{background:#11294a;color:#58a6ff}
.b-BLOCKED{background:#2a1f3d;color:#a78bfa}.b-ABORTED{background:#3b2a0d;color:#d29922}
input,select,textarea{padding:6px 10px;border-radius:6px;border:1px solid #30363d;background:#0d1117;color:#e6edf3;font-size:12px}
button{padding:6px 14px;border-radius:6px;border:1px solid #30363d;background:#161b22;color:#e6edf3;cursor:pointer;font-size:12px}
button:hover{border-color:#00d4aa}
button.danger{border-color:#7a2e2e;color:#f85149}
label{display:block;font-size:11px;color:#6b7280;margin-bottom:3px}
.frow{display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:10px;margin:10px 0}
.muted{color:#6b7280;font-size:12px}.ok{color:#3fb950}.err{color:#f85149}
pre{white-space:pre-wrap;font-size:11px;color:#9aa4b2;max-height:300px;overflow:auto;margin:0}
.tabs{display:flex;gap:4px;margin-bottom:14px}
.tab{padding:6px 14px;border-radius:6px;border:1px solid #30363d;cursor:pointer;font-size:12px;color:#6b7280;background:transparent}
.tab.on{color:#00d4aa;border-color:#00d4aa;background:rgba(0,212,170,.08)}
.pane{display:none}.pane.on{display:block}
.tl{font-size:12px;margin:8px 0}.tl div{padding:4px 0;border-bottom:1px solid #1c2330}
</style></head><body>
<header class="topbar"><div class="brand">KoreNet · ECO STRESS LAB</div><div class="muted" id="clock"></div></header>
<div class="wrap">
<div class="tabs">
 <button class="tab on" data-t="dash">Dashboard</button>
 <button class="tab" data-t="scen">Scenarios</button>
 <button class="tab" data-t="runs">Runs</button>
 <button class="tab" data-t="targets">Targets</button>
</div>
<div class="pane on" id="p-dash">
 <div class="kpis" id="kpis"></div>
 <div class="card"><h2>Recent runs</h2><div id="dash-runs"></div></div>
</div>
<div class="pane" id="p-scen"><div id="scen-list"></div>
 <div class="card"><h2>Launch run</h2><div class="muted">Destructive scenarios require typing the target app name to confirm — the action is human-executed.</div>
  <div class="frow">
   <div><label>Scenario</label><select id="f-scen" style="width:100%"></select></div>
   <div><label>Namespace</label><input id="f-ns" value="default" style="width:100%"></div>
   <div><label>Target app (k8s deploy/label)</label><input id="f-app" placeholder="for chaos scenarios" style="width:100%"></div>
   <div><label>Target URL (probe endpoint)</label><input id="f-url" placeholder="http://svc:8080/health" style="width:100%"></div>
   <div><label>Confirm (type app name)</label><input id="f-confirm" placeholder="required for chaos" style="width:100%"></div>
  </div>
  <div class="frow" id="f-params"></div>
  <button id="f-go">Launch run</button> <span id="f-out"></span>
 </div>
</div>
<div class="pane" id="p-runs"><div class="card"><button id="runs-refresh">Refresh</button><div id="runs-list" style="margin-top:10px"></div></div>
 <div class="card" id="run-detail" style="display:none"><h2>Run detail</h2><div id="run-detail-body"></div></div>
</div>
<div class="pane" id="p-targets"><div class="card">
 <label>Namespace</label><input id="t-ns" value="default" style="width:180px"> <button id="t-go">Discover</button>
 <div id="t-list" style="margin-top:10px"></div></div>
</div>
</div>
<script>
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
document.getElementById('clock').textContent=new Date().toUTCString().slice(0,25)+' UTC';
let SCEN=[],RUNS=[],CUR=null;
async function api(p,m,b){const o={method:m||'GET',credentials:'same-origin',headers:{'Content-Type':'application/json'}};if(b!==undefined)o.body=JSON.stringify(b);const r=await fetch(p,o);const t=await r.text();let j=t;try{j=JSON.parse(t);}catch(e){}return{ok:r.ok,status:r.status,body:j};}
function badge(v){return '<span class="badge b-'+esc(v)+'">'+esc(v)+'</span>';}
function tbl(cols,rows){return '<table><tr>'+cols.map(c=>'<th>'+esc(c)+'</th>').join('')+'</tr>'+(rows.length?rows.join(''):'<tr><td colspan="'+cols.length+'" class="muted">none</td></tr>')+'</table>';}
document.querySelectorAll('.tab').forEach(b=>b.addEventListener('click',()=>{
 document.querySelectorAll('.tab').forEach(x=>x.classList.remove('on'));
 document.querySelectorAll('.pane').forEach(x=>x.classList.remove('on'));
 b.classList.add('on');document.getElementById('p-'+b.dataset.t).classList.add('on');
 if(b.dataset.t==='runs')loadRuns();
 if(b.dataset.t==='targets')loadTargets();
}));
/* scenarios */
function renderScen(){
 document.getElementById('scen-list').innerHTML='<div class="card">'+tbl(['Scenario','Category','Class','Description','Params'],
  SCEN.map(s=>'<tr><td><b>'+esc(s.name)+'</b><div class="muted">'+esc(s.id)+'</div></td><td>'+esc(s.category)+'</td><td>'+(s.destructive?'<span class="badge b-FAIL">destructive</span>':'<span class="badge b-DONE">safe</span>')+'</td><td class="muted">'+esc(s.desc)+'</td><td class="muted">'+esc(Object.keys(s.params||{}).join(', '))+'</td></tr>'))+'</div>';
 const sel=document.getElementById('f-scen');
 sel.innerHTML=SCEN.map(s=>'<option value="'+esc(s.id)+'">'+esc(s.name)+'</option>').join('');
 sel.onchange=renderParams;renderParams();
}
function renderParams(){
 const s=SCEN.find(x=>x.id===document.getElementById('f-scen').value);
 document.getElementById('f-params').innerHTML=Object.entries(s.params||{}).map(([n,p])=>{
  if(p.type==='select')return '<div><label>'+esc(p.label||n)+'</label><select id="fp-'+n+'" style="width:100%">'+p.opts.map(o=>'<option'+(o===p.default?' selected':'')+'>'+esc(o)+'</option>').join('')+'</select></div>';
  return '<div><label>'+esc(p.label||n)+(p.required?'*':'')+'</label><input id="fp-'+n+'" value="'+esc(p.default??'')+'" style="width:100%"></div>';
 }).join('')||'<div class="muted">no parameters</div>';
}
document.getElementById('f-go').addEventListener('click',async()=>{
 const sid=document.getElementById('f-scen').value,s=SCEN.find(x=>x.id===sid);
 const params={};Object.entries(s.params||{}).forEach(([n,p])=>{const v=document.getElementById('fp-'+n);if(v){params[n]=(p.type==='int')?parseInt(v.value||'0'):v.value;}});
 const body={scenarioId:sid,target:{namespace:document.getElementById('f-ns').value.trim(),app:document.getElementById('f-app').value.trim(),url:document.getElementById('f-url').value.trim()},params:params,confirm:document.getElementById('f-confirm').value.trim()};
 const out=document.getElementById('f-out');out.innerHTML='<span class="muted">launching…</span>';
 const r=await api('/api/v1/runs','POST',body);
 out.innerHTML=r.ok?'<span class="ok">run '+esc(r.body.runId)+' started</span>':'<span class="err">'+esc(JSON.stringify(r.body))+'</span>';
 if(r.ok){document.querySelector('[data-t="runs"]').click();}
});
/* runs */
function renderRuns(){
 const rows=[...RUNS].reverse().map(r=>'<tr><td><b>'+esc(r.runId)+'</b></td><td>'+esc(r.scenarioId)+'</td><td class="muted">'+esc(r.target&&(r.target.app||r.target.url)||'')+'</td><td>'+badge(r.state)+'</td><td>'+esc(r.phase||'')+'</td><td>'+(r.verdict?badge(r.verdict):'—')+'</td><td class="muted">'+esc(r.createdAt||'')+'</td><td><button data-d="'+esc(r.runId)+'">detail</button>'+(r.state==='RUNNING'||r.state==='PENDING'?' <button class="danger" data-c="'+esc(r.runId)+'">cancel</button>':'')+'</td></tr>');
 document.getElementById('runs-list').innerHTML=tbl(['Run','Scenario','Target','State','Phase','Verdict','Started',''],rows);
 document.querySelectorAll('#runs-list [data-d]').forEach(b=>b.addEventListener('click',async()=>{
  const r=(await api('/api/v1/runs/'+b.dataset.d)).body;CUR=r;
  document.getElementById('run-detail').style.display='block';
  document.getElementById('run-detail-body').innerHTML='<div class="muted">'+esc(JSON.stringify(r.target))+'</div>'
   +'<div class="tl">'+(r.timeline||[]).map(t=>'<div><span class="muted">'+esc(t.at)+'</span> <b>'+esc(t.phase)+'</b> '+esc(t.detail||'')+'</div>').join('')+'</div>'
   +'<pre>'+esc(JSON.stringify(r.metrics,null,1))+'</pre>';
 }));
 document.querySelectorAll('#runs-list [data-c]').forEach(b=>b.addEventListener('click',async()=>{
  await api('/api/v1/runs/'+b.dataset.c+'/cancel','POST',{});loadRuns();
 }));
}
async function loadRuns(){const r=await api('/api/v1/runs');if(r.ok)RUNS=r.body.runs||[];renderRuns();}
async function loadTargets(){
 const ns=document.getElementById('t-ns').value.trim()||'default';
 const r=await api('/api/v1/targets?namespace='+encodeURIComponent(ns));
 document.getElementById('t-list').innerHTML=r.ok?tbl(['Deployment','Replicas','Ready','Image'],(r.body.deployments||[]).map(d=>'<tr><td><b>'+esc(d.name)+'</b></td><td>'+esc(d.replicas)+'</td><td>'+esc(d.ready)+'</td><td class="muted">'+esc(d.image)+'</td></tr>')):'<div class="err">'+esc(JSON.stringify(r.body))+'</div>';
}
document.getElementById('runs-refresh').addEventListener('click',loadRuns);
document.getElementById('t-go').addEventListener('click',loadTargets);
/* dashboard */
async function loadDash(){
 const r=await api('/api/v1/runs');const runs=r.ok?(r.body.runs||[]):[];
 const pass=runs.filter(x=>x.verdict==='PASS').length,fail=runs.filter(x=>x.verdict==='FAIL'||x.verdict==='ERROR').length,live=runs.filter(x=>x.state==='RUNNING'||x.state==='PENDING').length;
 document.getElementById('kpis').innerHTML=[
  [runs.length,'total runs'],[live,'in flight'],[pass,'passed'],[fail,'failed/errored'],[SCEN.length,'scenarios']
 ].map(([v,l])=>'<div class="kpi"><b class="'+((l==='failed/errored'&&v)?'err':'')+'">'+v+'</b><span>'+esc(l)+'</span></div>').join('');
 document.getElementById('dash-runs').innerHTML=tbl(['Run','Scenario','State','Verdict','Started'],
  [...runs].reverse().slice(0,10).map(x=>'<tr><td>'+esc(x.runId)+'</td><td>'+esc(x.scenarioId)+'</td><td>'+badge(x.state)+'</td><td>'+(x.verdict?badge(x.verdict):'—')+'</td><td class="muted">'+esc(x.createdAt||'')+'</td></tr>'));
}
(async()=>{const r=await api('/api/v1/scenarios');if(r.ok)SCEN=r.body.scenarios||[];renderScen();loadDash();setInterval(loadDash,15000);})();
</script></body></html>"""


if __name__ == "__main__":
    _load_runs()
    app.run(host="0.0.0.0", port=8080, debug=False)
else:
    _load_runs()
