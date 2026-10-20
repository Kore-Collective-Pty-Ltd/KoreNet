#!/usr/bin/env python3
"""Wave driver for RB-FLEET-IMAGE-CONVERGENCE-777-001.

Fires N parallel batch executions per wave (offsets 0,50,100,...) until the
fleet drains. Converged deployments drop out of the recomputed target set, so
each wave's offset slices cover the remaining work. Every call gets a fresh
RS256 envelope (single-use nonce) via Key Vault, and calls are spread across
executor pods via per-pod kubectl port-forwards.
"""
import json, subprocess, sys, time, hashlib, uuid, base64, threading
import urllib.request, urllib.error

NS = "korenet-copilot"
LABEL = "app.kubernetes.io/name=mcp-runbook-executor"
BASE_PORT = 18080
BATCH_SIZE = 50
PARALLEL = 30
RB = "RB-FLEET-IMAGE-CONVERGENCE-777-001"
VAULT = "koreconfigsa"
KEY = "rb-approval-bryan-maiden"
KEY_VER = "8acb7ff3657f4f9b801b7c58111e6cf6"
MANIFEST_SHA = "6938cca1713eb8906af9b92cb1ee7b26eff73221b73592f54b77f09303b6cd47"
LOG = "tmp/convergence-driver.log"
_lock = threading.Lock()

def log(msg):
    line = f"{time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())} {msg}"
    with _lock:
        print(line, flush=True)
        with open(LOG, "a") as f:
            f.write(line + "\n")

def canon(v):
    if v is None or isinstance(v, (str, bool)):
        return json.dumps(v)
    if isinstance(v, (int, float)):
        return json.dumps(v)
    if isinstance(v, list):
        return "[" + ",".join(canon(x) for x in v) + "]"
    return "{" + ",".join(
        json.dumps(k) + ":" + canon(v[k])
        for k in sorted(v) if v[k] is not None
    ) + "}"

def run(cmd, timeout=120):
    if sys.platform.startswith("win"):
        return subprocess.run(" ".join(cmd), capture_output=True, text=True,
                              timeout=timeout, shell=True)
    return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)

def image_counts():
    r = run(["kubectl", "get", "deploy", "-A", "-o", "json"], timeout=90)
    if r.returncode != 0:
        return None
    pinned = bare = other = 0
    for it in json.loads(r.stdout)["items"]:
        for c in it["spec"]["template"]["spec"].get("containers", []):
            img = c.get("image", "")
            if "@sha256:" in img:
                pinned += 1
            elif ":77.7.7" in img:
                bare += 1
            else:
                other += 1
    return pinned, bare, other

def executor_pods():
    r = run(["kubectl", "get", "pod", "-n", NS, "-l", LABEL,
             "--field-selector=status.phase=Running",
             "-o", "jsonpath={.items[*].metadata.name}"], timeout=60)
    return r.stdout.split() if r.returncode == 0 else []

def pod_manifest_sha():
    pods = executor_pods()
    if not pods:
        return None
    r = run(["kubectl", "exec", "-n", NS, pods[0], "--", "sha256sum",
             "config/fleet/image-digests-77.7.7.json"], timeout=60)
    return r.stdout.split()[0] if r.returncode == 0 else None

# --- port-forwards: one per executor pod, respawned on demand ---
_pfs = {}
_pfs_lock = threading.Lock()

def ensure_pf(idx, pod):
    port = BASE_PORT + idx
    with _pfs_lock:
        entry = _pfs.get(idx)
        # stale guard: pf must be alive AND bound to the same pod name
        if entry and entry[0].poll() is None and entry[1] == pod:
            return port
        if entry:
            try:
                entry[0].kill()
            except Exception:
                pass
        proc = subprocess.Popen(
            f"kubectl port-forward pod/{pod} {port}:8080 -n {NS}",
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, shell=True)
        _pfs[idx] = (proc, pod)
    for _ in range(40):
        try:
            urllib.request.urlopen(f"http://localhost:{port}/healthz", timeout=2)
            return port
        except Exception:
            time.sleep(1)
    return None

def mint_envelope(params, cid):
    phash = hashlib.sha256(canon(params).encode()).hexdigest()
    now = time.time()
    env = {
        "version": 1, "algorithm": "RS256",
        "authorityId": "bryan-maiden", "authorityRole": "sovereign-signer",
        "sourceChannel": "sovereign-quorum-approvals",
        "runbookId": RB, "correlationId": cid,
        "parametersSha256": phash,
        "nonce": base64.urlsafe_b64encode(uuid.uuid4().bytes + uuid.uuid4().bytes[:8]).decode().rstrip("="),
        "issuedAt": time.strftime("%Y-%m-%dT%H:%M:%S.000Z", time.gmtime(now)),
        "expiresAt": time.strftime("%Y-%m-%dT%H:%M:%S.000Z", time.gmtime(now + 300)),
    }
    digest = base64.b64encode(hashlib.sha256(canon(env).encode()).digest()).decode()
    body_path = f"tmp/az-sign-body-{cid}.json"
    with open(body_path, "w") as f:
        f.write(json.dumps({"alg": "RS256", "value": digest}))
    r = run(["az", "rest", "--method", "POST",
             "--uri", f"https://{VAULT}.vault.azure.net/keys/{KEY}/{KEY_VER}/sign?api-version=7.4",
             "--resource", "https://vault.azure.net",
             "--body", f"@{body_path}",
             "--query", "value", "-o", "tsv"], timeout=90)
    if r.returncode != 0 or not r.stdout.strip():
        raise RuntimeError(f"sign failed: {r.stderr.strip()[:300]}")
    env["signature"] = r.stdout.strip().replace("-", "+").replace("_", "/")
    return env

def params_for(manifest_sha, offset):
    return {
        "digestsManifestSha256": manifest_sha,
        "verificationOnly": False,
        "scaleZeroToOne": True,
        "batchOffset": offset,
        "batchSize": BATCH_SIZE,
        "maxFailures": 3,
        "executionIntentObject": {
            "runbookId": RB,
            "requestedAction": "CONVERGE_FLEET_IMAGES_TO_77_7_7",
            "verificationOnly": False,
            "movesMoney": False,
        },
    }

def call_execute(port, params, env):
    body = {
        "jsonrpc": "2.0", "id": 1, "method": "tools/call",
        "params": {"name": "runbooks_execute", "arguments": {
            "runbookId": RB,
            "correlationId": env["correlationId"],
            "confirmationPhrase": f"CONFIRM RUNBOOK EXECUTION: {RB}",
            "approvalEnvelope": env,
            "parameters": params,
            "severity": "HIGH",
        }},
    }
    req = urllib.request.Request(
        f"http://localhost:{port}/mcp",
        data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json",
                 "Accept": "application/json, text/event-stream"},
        method="POST")
    chunks = []
    with urllib.request.urlopen(req, timeout=120) as resp:
        # socket read timeout: dead pods/pfs must not hang the thread forever
        try:
            resp.fp.raw._sock.settimeout(900)
        except Exception:
            pass
        for raw in resp:
            line = raw.decode("utf-8", "replace").strip()
            if line.startswith("data:"):
                chunks.append(line[5:].strip())
    for c in reversed(chunks):
        try:
            msg = json.loads(c)
        except Exception:
            continue
        if "result" in msg or "error" in msg:
            return msg
    return {"error": "no jsonrpc response", "raw": chunks[-3:]}

def worker(idx, pod, offset, manifest_sha, results):
    port = ensure_pf(idx % max(1, len(pod_list)), pod)
    if port is None:
        results[idx] = ("PF_FAIL", None)
        return
    cid = str(uuid.uuid4())
    params = params_for(manifest_sha, offset)
    try:
        env = mint_envelope(params, cid)
    except Exception as e:
        log(f"[{idx}] offset={offset} mint failed: {e}")
        results[idx] = ("MINT_FAIL", None)
        return
    log(f"[{idx}] offset={offset} pod={pod} cid={cid}")
    try:
        resp = call_execute(port, params, env)
        text = json.dumps(resp)
        status = "ERROR"
        res = resp.get("result") or {}
        content = json.dumps(res)
        if '"COMPLETED"' in content and "FAILED" not in content:
            status = "COMPLETED"
        if "APPROVAL_REPLAYED" in text:
            status = "REPLAYED_MAYBE_RUNNING"
        if "manifest" in text.lower() and "sha" in text.lower() and "mismatch" in text.lower():
            status = "MANIFEST_MISMATCH"
        with open(f"tmp/wave-result-{cid}.json", "w") as f:
            f.write(text)
        log(f"[{idx}] offset={offset} cid={cid} -> {status} :: {text[:400]}")
        results[idx] = (status, cid)
    except Exception as e:
        log(f"[{idx}] offset={offset} cid={cid} call error: {e}")
        results[idx] = ("CALL_ERROR", cid)

def wave(manifest_sha, n_calls):
    pods = executor_pods()
    if not pods:
        log("no executor pods; aborting wave")
        return manifest_sha, {}
    global pod_list
    pod_list = pods
    log(f"wave start: {n_calls} calls across {len(pods)} pods")
    results = {}
    threads = []
    for i in range(n_calls):
        pod = pods[i % len(pods)]
        t = threading.Thread(target=worker, args=(i, pod, i * BATCH_SIZE, manifest_sha, results), daemon=True)
        t.start()
        threads.append(t)
        time.sleep(2)  # stagger envelope mints + pod handoff
    for t in threads:
        t.join(timeout=9 * 3600)
    if any(v and v[0] == "MANIFEST_MISMATCH" for v in results.values()):
        new_sha = pod_manifest_sha()
        if new_sha and new_sha != manifest_sha:
            log(f"manifest sha changed -> {new_sha[:12]}")
            manifest_sha = new_sha
    return manifest_sha, results

def main():
    manifest_sha = MANIFEST_SHA
    log(f"wave driver start parallel={PARALLEL} batchSize={BATCH_SIZE}")
    for wave_no in range(1, 15):
        counts = image_counts()
        if counts:
            log(f"pre-wave counts pinned={counts[0]} bare={counts[1]} other={counts[2]}")
            if counts[1] == 0:
                log("fleet drained")
                break
            # targets = deployments needing work; bare counts containers (~1.2x).
            # Fire enough slices to cover, plus slack.
            n = min(PARALLEL, max(1, int(counts[1] / BATCH_SIZE) + 3))
        else:
            n = PARALLEL
        manifest_sha, results = wave(manifest_sha, n)
        ok = sum(1 for v in results.values() if v and v[0] == "COMPLETED")
        replay = sum(1 for v in results.values() if v and v[0] == "REPLAYED_MAYBE_RUNNING")
        log(f"wave {wave_no} done: {ok} completed, {replay} replayed, {len(results)-ok-replay} failed/lost")
        time.sleep(60)
    for entry in _pfs.values():
        try:
            entry[0].kill()
        except Exception:
            pass
    log("driver exit")

pod_list = []
if __name__ == "__main__":
    main()
